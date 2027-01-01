# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import asyncio
import importlib
import sys
import types
from unittest.mock import Mock, call

import pytest




@pytest.fixture
def brightness_module(monkeypatch):
    fake_sbc = types.ModuleType("screen_brightness_control")
    fake_sbc.get_brightness = Mock()
    fake_sbc.set_brightness = Mock(return_value=[50])
    fake_monitorcontrol = types.ModuleType("monitorcontrol")
    fake_monitorcontrol.get_monitors = Mock(return_value=[])
    monkeypatch.setitem(sys.modules, "screen_brightness_control", fake_sbc)
    monkeypatch.setitem(sys.modules, "monitorcontrol", fake_monitorcontrol)
    sys.modules.pop("icontroller_core.brightness_controller.windows", None)
    module = committed = None
    try:
        module = importlib.import_module("icontroller_core.brightness_controller.windows")
        module.WindowsGammaBrightness = Mock()
        module.WindowsGammaBrightness.restore.return_value = ()
        committed = module.Config.Brightness._committed
        module.Config.Brightness.MODE = 0
        yield module, fake_sbc, fake_monitorcontrol
    finally:
        if module is not None and committed is not None:
            module.Config.Brightness._committed = committed
        sys.modules.pop("icontroller_core.brightness_controller.windows", None)


def test_windows_brightness_get_returns_first_controllable_display(brightness_module):
    module, fake_sbc, _ = brightness_module
    fake_sbc.get_brightness.return_value = [None, 42.8, 70]

    assert module.WindowsBrightnessController().get_current_brightness() == 42


def test_windows_brightness_get_explicit_gamma_mode(brightness_module):
    module, fake_sbc, _ = brightness_module
    fake_sbc.get_brightness.return_value = [None, None]
    module.WindowsGammaBrightness.get_brightness.return_value = 73
    module.Config.Brightness.MODE = 2

    assert module.WindowsBrightnessController().get_current_brightness() == 73
    module.WindowsGammaBrightness.get_brightness.assert_called_once_with()
    fake_sbc.get_brightness.assert_not_called()


def test_windows_brightness_set_updates_all_displays(brightness_module):
    module, fake_sbc, _ = brightness_module

    module.WindowsBrightnessController().set_brightness(55)

    fake_sbc.set_brightness.assert_called_once_with(55, no_return=False)
    module.WindowsGammaBrightness.set_brightness.assert_not_called()


class FakeMonitor:
    def __init__(self, luminance=None, error=None):
        self.luminance = luminance
        self.error = error
        self.get_luminance = Mock(side_effect=self._get_luminance)
        self.set_luminance = Mock(side_effect=self._set_luminance)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def _get_luminance(self):
        if self.error:
            raise self.error
        return self.luminance

    def _set_luminance(self, value):
        if self.error:
            raise self.error
        self.luminance = value


def test_windows_brightness_get_falls_back_to_monitorcontrol(brightness_module):
    module, fake_sbc, fake_monitorcontrol = brightness_module
    first = FakeMonitor(error=RuntimeError("first unavailable"))
    second = FakeMonitor(luminance=63)
    fake_sbc.get_brightness.side_effect = IndexError("display device index")
    fake_monitorcontrol.get_monitors.return_value = [first, second]

    assert module.WindowsBrightnessController().get_current_brightness() == 63
    first.get_luminance.assert_called_once_with()
    second.get_luminance.assert_called_once_with()


def test_windows_brightness_set_fallback_updates_each_available_monitor(brightness_module):
    module, fake_sbc, fake_monitorcontrol = brightness_module
    failed = FakeMonitor(error=RuntimeError("unsupported"))
    updated = FakeMonitor(luminance=10)
    fake_sbc.set_brightness.side_effect = IndexError("display device index")
    fake_monitorcontrol.get_monitors.return_value = [failed, updated]

    module.WindowsBrightnessController().set_brightness(55)

    failed.set_luminance.assert_called_once_with(55)
    updated.set_luminance.assert_called_once_with(55)
    assert updated.luminance == 55


def test_windows_brightness_set_explicit_gamma_mode(brightness_module):
    module, fake_sbc, fake_monitorcontrol = brightness_module
    fake_sbc.set_brightness.side_effect = IndexError("display device index")
    fake_monitorcontrol.get_monitors.return_value = [
        FakeMonitor(error=RuntimeError("unsupported"))
    ]
    module.Config.Brightness.MODE = 2

    module.WindowsBrightnessController().set_brightness(55)

    module.WindowsGammaBrightness.set_brightness.assert_called_once_with(55)
    assert module.WindowsBrightnessController._active_mode == 2
    fake_sbc.set_brightness.assert_not_called()


def test_windows_brightness_explicit_gamma_skips_hardware_on_all_sets(
    brightness_module,
):
    module, fake_sbc, fake_monitorcontrol = brightness_module
    fake_sbc.set_brightness.side_effect = IndexError("display device index")
    monitor = FakeMonitor(error=RuntimeError("unsupported"))
    fake_monitorcontrol.get_monitors.return_value = [monitor]
    controller = module.WindowsBrightnessController()
    module.Config.Brightness.MODE = 2

    controller.set_brightness(55)
    controller.set_brightness(45)

    fake_sbc.set_brightness.assert_not_called()
    fake_monitorcontrol.get_monitors.assert_not_called()
    monitor.set_luminance.assert_not_called()
    assert module.WindowsGammaBrightness.set_brightness.call_args_list == [
        call(55),
        call(45),
    ]


def test_windows_brightness_raises_unsupported_when_all_backends_fail(brightness_module):
    module, fake_sbc, fake_monitorcontrol = brightness_module
    fake_sbc.set_brightness.side_effect = RuntimeError("large SBC failure")
    fake_monitorcontrol.get_monitors.side_effect = RuntimeError("large DDC failure")
    module.WindowsGammaBrightness.set_brightness.side_effect = RuntimeError("GDI failure")

    with pytest.raises(
        module.BrightnessUnsupportedError,
        match="This device does not support brightness control",
    ):
        module.WindowsBrightnessController().set_brightness(55)
    assert module.WindowsBrightnessController._active_mode == 0
    module.WindowsGammaBrightness.set_brightness.assert_not_called()


def test_windows_brightness_get_raises_unsupported_when_all_backends_fail(
    brightness_module,
):
    module, fake_sbc, fake_monitorcontrol = brightness_module
    fake_sbc.get_brightness.side_effect = RuntimeError("large SBC failure")
    fake_monitorcontrol.get_monitors.side_effect = RuntimeError("large DDC failure")
    module.WindowsGammaBrightness.get_brightness.side_effect = RuntimeError("GDI failure")

    with pytest.raises(module.BrightnessUnsupportedError):
        module.WindowsBrightnessController().get_current_brightness()
    module.WindowsGammaBrightness.get_brightness.assert_not_called()


def test_windows_brightness_hardware_priority_skips_software(brightness_module):
    module, fake_sbc, fake_monitorcontrol = brightness_module
    fake_sbc.get_brightness.side_effect = RuntimeError("SBC unavailable")
    monitor = FakeMonitor(luminance=61)
    fake_monitorcontrol.get_monitors.return_value = [monitor]

    assert module.WindowsBrightnessController().get_current_brightness() == 61
    module.WindowsGammaBrightness.get_brightness.assert_not_called()


def test_windows_brightness_gamma_errors_are_logged_without_hardware_fallback(
    brightness_module, monkeypatch
):
    module, fake_sbc, fake_monitorcontrol = brightness_module
    fake_sbc.get_brightness.side_effect = RuntimeError("unavailable")
    fake_monitorcontrol.get_monitors.return_value = []
    module.Config.Brightness.MODE = 2
    module.WindowsGammaBrightness.get_brightness.side_effect = RuntimeError('Gamma unavailable')
    log_console = Mock()
    monkeypatch.setattr(module.LogManager, "log_console", log_console)

    controller = module.WindowsBrightnessController()
    for _ in range(2):
        with pytest.raises(module.BrightnessUnsupportedError):
            controller.get_current_brightness()

    fake_sbc.get_brightness.assert_not_called()
    fake_monitorcontrol.get_monitors.assert_not_called()
    assert module.WindowsGammaBrightness.get_brightness.call_count == 2
    assert log_console.call_count == 2
    assert all('Gamma unavailable' in entry.args[0] for entry in log_console.call_args_list)


@pytest.mark.parametrize("os_name", ["Linux", "UnknownOS"])
def test_unsupported_brightness_factory_logs_and_returns_none(monkeypatch, os_name):
    from icontroller_core import brightness_controller
    from icontroller_core.environment import EnvContext
    from icontroller_core.environment.bootstrap import build_environment_router

    log_console = Mock()
    monkeypatch.setattr(brightness_controller.LogManager, "log_console", log_console)
    router = build_environment_router(EnvContext(os_name, 'cli', 'source'))

    assert brightness_controller.get_brightness_controller(router=router) is None
    assert os_name in log_console.call_args.args[0]


@pytest.fixture
def brightness_route(control_host):
    from icontroller_core.application.brightness_actions import BrightnessActions

    def build(provider, execute=None):
        app = control_host.make_app(brightness_actions=BrightnessActions(
            provider, asyncio.to_thread if execute is None else execute,
        ))
        return lambda name, method="GET", data=None: asyncio.run(control_host.request(
            app, f"brightness/{name}", method, data,
        ))

    return build


def test_brightness_routes_success_and_invalid_range(brightness_route, control_host):
    import threading

    controller = Mock()
    controller.get_current_brightness.return_value = 65
    loop_thread = threading.get_ident()
    provider = Mock(return_value=controller)

    async def inline(operation, *args):
        assert threading.get_ident() == loop_thread
        return operation(*args)

    execute = Mock(side_effect=inline)
    request = brightness_route(provider, execute)
    provider.assert_not_called()
    status, payload = request("get")
    assert status == 200
    assert payload == {"status": "success", "brightness": 65}

    status, payload = request("set", "POST", b" +42 ")
    assert status == 200
    assert payload == {"status": "success", "message": "Brightness has been set successfully."}
    controller.set_brightness.assert_called_once_with(42)

    for invalid in (b"101", b"-1", b"\xff"):
        assert request("set", "POST", invalid) == (
            200, {"status": "error", "message": "Invalid brightness value."},
        )
    controller.set_brightness.assert_called_once()
    assert provider.call_count == execute.call_count == 2
    assert [entry.args[0] for entry in control_host.console.call_args_list[:2]] == [
        "Brightness obtain: 65.", "Brightness set to: 42.",
    ]


def test_unsupported_brightness_routes_are_no_ops(brightness_route):
    request = brightness_route(lambda: None)

    status, payload = request("get")
    assert status == 200
    assert payload == {
        "status": "success",
        "brightness": 0,
        "message": "Brightness control ignored.",
    }

    status, payload = request("set", "POST", b"42")
    assert status == 200
    assert payload == {"status": "success", "message": "Brightness control ignored."}


@pytest.mark.parametrize(
    ("operation", "method", "data"),
    (("get", "GET", None), ("set", "POST", b"42")),
)
def test_brightness_routes_report_unsupported_cleanly(
    brightness_route, control_host, operation, method, data
):
    from icontroller_core.brightness_controller.base import BrightnessUnsupportedError

    controller = Mock()
    controller.get_current_brightness.side_effect = BrightnessUnsupportedError()
    controller.set_brightness.side_effect = BrightnessUnsupportedError()
    request = brightness_route(lambda: controller)
    status, payload = request(operation, method, data)

    assert status == 200
    assert payload == {
        "status": "error",
        "message": "Brightness control is not supported on this device.",
    }
    control_host.console.assert_called_once_with(
        "Brightness control is not supported on this device."
    )


def test_brightness_provider_failure_is_not_ignored(brightness_route, control_host):
    provider = Mock(side_effect=RuntimeError("brightness provider failed"))
    request = brightness_route(provider)
    for operation, method, data, verb in (("get", "GET", None, "reading"), ("set", "POST", b"50", "setting")):
        assert request(operation, method, data) == (
            200, {"status": "error", "message": f"An error (brightness provider failed) occurred while {verb} brightness."},
        )
    assert provider.call_count == 2
    assert [entry.args[0] for entry in control_host.console.call_args_list] == ["Brightness control error: brightness provider failed."] * 2
