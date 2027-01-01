# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import asyncio
import importlib
import threading
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

pytest.importorskip("quart")


@pytest.fixture
def server_deps(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    # Other tests temporarily import the server inside patch.dict(sys.modules).
    # Use the canonical module, not a potentially stale package attribute.
    http_server = importlib.import_module("icontroller_core.http_server")
    from icontroller_core.infra.files.config import Config
    from icontroller_core.infra.files.log_manager import LogManager

    monkeypatch.setattr(Config.HttpServer, "active", SimpleNamespace(
        ip_check_mode="blacklist", ip_blacklist=[],
    ))
    console = Mock()
    monkeypatch.setattr(LogManager, "log_console", console)
    monkeypatch.setattr(LogManager, "log_connection", Mock())
    return http_server, tmp_path, console


async def send(client, operation, method="GET", body=None, *,
               origin="http://127.0.0.1:3030", content_type="text/plain;charset=UTF-8"):
    headers = {"Host": "127.0.0.1:3030"}
    if method == "POST":
        headers.update({"Origin": origin, "Content-Type": content_type})
    response = await client.open(
        f"/api/volume/{operation}", method=method, data=body, headers=headers,
        scope_base={"server": ("127.0.0.1", 3030), "client": ("127.0.0.1", 50123)},
    )
    return response.status_code, await response.get_json()


async def execute_inline(operation, *args):
    return operation(*args)


def test_default_volume_provider_and_operations_share_worker_thread(monkeypatch, server_deps):
    server, static, console = server_deps
    factory_started, heartbeat = threading.Event(), threading.Event()
    factory_observations, worker_calls = [], []
    controller = Mock()

    def blocking_factory():
        worker_calls.append(("provider", threading.get_ident()))
        factory_started.set()
        factory_observations.append(heartbeat.wait(timeout=0.5))
        return controller

    def get_value():
        worker_calls.append(("get", threading.get_ident()))
        return 42.5

    def set_value(value):
        worker_calls.append(("set", threading.get_ident()))

    controller.get_current_volume.side_effect = get_value
    controller.set_volume.side_effect = set_value
    monkeypatch.setattr(server, "get_volume_controller", blocking_factory)
    client = server.HttpServer(str(static)).test_client()
    assert worker_calls == []

    async def exercise():
        event_loop_thread = threading.get_ident()
        read = asyncio.create_task(send(client, "get"))
        while not factory_started.is_set() and not read.done():
            await asyncio.sleep(0)
        heartbeat.set()
        assert await read == (200, {"status": "success", "volume": 42.5})
        assert await send(client, "set", "POST", b"42") == (
            200, {"status": "success", "message": "Volume has been set successfully."},
        )
        return event_loop_thread

    event_loop_thread = asyncio.run(exercise())
    assert factory_observations == [True, True]
    assert [name for name, _ in worker_calls] == ["provider", "get", "provider", "set"]
    assert worker_calls[0][1] == worker_calls[1][1] != event_loop_thread
    assert worker_calls[2][1] == worker_calls[3][1] != event_loop_thread
    controller.get_current_volume.assert_called_once_with()
    controller.set_volume.assert_called_once_with(42)
    assert console.call_args_list == [call("Volume obtain: 42."), call("Volume set to: 42.")]


def test_injected_volume_state_and_http_guards(monkeypatch, server_deps):
    from icontroller_core.application.volume_actions import VolumeActions

    server, static, console = server_deps
    event_loop_thread = threading.get_ident()

    class FakeController:
        value = 17

        def get_current_volume(self):
            assert threading.get_ident() == event_loop_thread
            return self.value

        def set_volume(self, value):
            assert threading.get_ident() == event_loop_thread
            self.value = value

    def provide():
        assert threading.get_ident() == event_loop_thread
        return controller

    controller = FakeController()
    provider = Mock(side_effect=provide)
    default_provider = Mock(side_effect=AssertionError("injected app must not use the host provider"))
    monkeypatch.setattr(server, "get_volume_controller", default_provider)
    execute = Mock(side_effect=execute_inline)
    app = server.HttpServer(str(static), volume_actions=VolumeActions(provider, execute))
    client = app.test_client()
    provider.assert_not_called()

    async def exercise():
        assert await send(client, "set", "POST", b"8", origin="http://example.org") == (
            403, {"error": "Cross-origin access is not supported"},
        )
        assert await send(client, "set", "POST", b"8", content_type="application/json") == (
            415, {"error": "Unsupported control payload type"},
        )
        for body in (b"not-an-integer", b"\xff"):
            assert await send(client, "set", "POST", body) == (
                200, {"status": "error", "message": "Invalid volume value."},
            )
        execute.assert_not_called()
        provider.assert_not_called()
        assert console.call_count == 4
        assert console.call_args_list[2] == call("Invalid volume value received: Failed to get volume..")
        assert "utf-8" in console.call_args.args[0]

        assert await send(client, "get") == (200, {"status": "success", "volume": 17})
        assert await send(client, "set", "POST", " +１２３\n".encode("utf-8")) == (
            200, {"status": "success", "message": "Volume has been set successfully."},
        )
        assert await send(client, "get") == (200, {"status": "success", "volume": 123})

    asyncio.run(exercise())
    assert provider.call_count == execute.call_count == 3
    default_provider.assert_not_called()


@pytest.mark.parametrize("os_name", ["Linux", "UnknownOS"])
def test_unsupported_volume_routes_are_no_ops_after_validation(server_deps, os_name):
    from icontroller_core.application.volume_actions import VolumeActions
    from icontroller_core.environment import EnvContext
    from icontroller_core.environment.bootstrap import build_environment_router
    from icontroller_core.volume_controller import get_volume_controller

    server, static, console = server_deps
    router = build_environment_router(EnvContext(os_name, "cli", "source"))
    actions = VolumeActions(lambda: get_volume_controller(router=router), execute_inline)
    client = server.HttpServer(str(static), volume_actions=actions).test_client()

    async def exercise():
        assert await send(client, "get") == (
            200, {"status": "success", "volume": 0, "message": "Volume control ignored."},
        )
        assert console.call_count == 1
        assert os_name in console.call_args.args[0]
        assert await send(client, "set", "POST", b"42") == (
            200, {"status": "success", "message": "Volume control ignored."},
        )
        assert console.call_count == 2
        assert await send(client, "set", "POST", b"not-an-integer") == (
            200, {"status": "error", "message": "Invalid volume value."},
        )
        assert console.call_count == 4

    asyncio.run(exercise())


@pytest.mark.parametrize("where", ["provider", "controller"])
def test_volume_failure_is_not_reported_as_ignored_or_invalid(server_deps, where):
    from icontroller_core.application.volume_actions import VolumeActions

    server, static, console = server_deps
    error = RuntimeError("COM endpoint unavailable")
    controller = Mock()
    controller.get_current_volume.side_effect = controller.set_volume.side_effect = error
    provider = Mock(return_value=controller)
    if where == "provider":
        provider.side_effect = error
    actions = VolumeActions(provider, execute_inline)
    client = server.HttpServer(str(static), volume_actions=actions).test_client()

    async def exercise():
        assert await send(client, "get") == (
            200, {"status": "error", "message": "An error (COM endpoint unavailable) occurred while reading volume."},
        )
        assert await send(client, "set", "POST", b"42") == (
            200, {"status": "error", "message": "An error (COM endpoint unavailable) occurred while setting volume."},
        )

    asyncio.run(exercise())
    assert provider.call_count == 2
    assert console.call_args_list == [
        call("Error: COM endpoint unavailable."), call("Volume control error: COM endpoint unavailable."),
    ]
