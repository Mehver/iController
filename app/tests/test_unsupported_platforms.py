# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import asyncio
from unittest.mock import Mock

import pytest

@pytest.mark.parametrize("os_name", ["Linux", "UnknownOS"])
def test_unsupported_utils_and_volume_factory_log_and_return_safe_values(monkeypatch, os_name):
    from icontroller_core.utils import check_ip, check_port
    from icontroller_core import volume_controller
    from icontroller_core.environment import EnvContext
    from icontroller_core.environment.bootstrap import build_environment_router

    for module, expected in ((check_ip, None), (check_port, False)):
        log_console = Mock()
        monkeypatch.setattr(module, "get_platform", lambda: os_name)
        monkeypatch.setattr(module.LogManager, "log_console", log_console)
        result = module.check_ip() if module is check_ip else module.check_port(3030)
        assert result is expected
        assert os_name in log_console.call_args.args[0]

    log_console = Mock()
    monkeypatch.setattr(volume_controller.LogManager, "log_console", log_console)
    router = build_environment_router(EnvContext(os_name, 'cli', 'source'))
    assert volume_controller.get_volume_controller(router=router) is None
    assert os_name in log_console.call_args.args[0]


@pytest.mark.parametrize("os_name", ["Linux", "UnknownOS"])
def test_unsupported_keyboard_paste_is_a_no_op(control_host, os_name):
    from icontroller_core.application.input_actions import InputActions

    controller = Mock()
    get_input_controller = Mock(return_value=controller)
    submit = Mock()
    app = control_host.make_app(input_actions=InputActions(get_input_controller, submit, os_name=os_name))

    status, payload = asyncio.run(control_host.request(app, "keyboard/pastetext", "POST", b"hello"))

    assert status == 200
    assert payload["status"] == "success"
    assert os_name in control_host.console.call_args.args[0]
    get_input_controller.assert_not_called()
    controller.copy_to_clipboard.assert_not_called()
    controller.hotkey.assert_not_called()
    controller.write_text.assert_not_called()
    submit.assert_not_called()
