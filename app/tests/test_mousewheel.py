# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

@pytest.fixture
def mousewheel_app(control_host):
    from icontroller_core.application.input_actions import InputActions

    controller = Mock()
    provider = Mock(return_value=controller)
    app = control_host.make_app(input_actions=InputActions(provider, Mock(), os_name="Linux"))

    def post(data):
        return asyncio.run(control_host.request(app, "mousewheel", "POST", data))

    return SimpleNamespace(post=post, controller=controller, provider=provider, config=control_host.config)


def test_fractional_sensitivity_sends_rounded_python_int(
    mousewheel_app, monkeypatch
):
    monkeypatch.setattr(
        mousewheel_app.config.Control, "MWheel_SENSITIVITY", 0.5
    )
    monkeypatch.setattr(mousewheel_app.config.Control, "MWheel_CONSTANT", 0)

    status_code, payload = mousewheel_app.post(b"3")

    assert status_code == 200
    assert payload == {"status": "success", "steps": 122}
    mousewheel_app.provider.assert_called_once_with()
    mousewheel_app.controller.scroll.assert_called_once_with(122)
    steps = mousewheel_app.controller.scroll.call_args.args[0]
    assert type(steps) is int


def test_invalid_request_does_not_scroll(mousewheel_app):
    status_code, payload = mousewheel_app.post(b"not-an-integer")

    assert status_code == 400
    assert payload == {"status": "error", "message": "Invalid data format"}
    mousewheel_app.provider.assert_not_called()
    mousewheel_app.controller.scroll.assert_not_called()


def test_invalid_utf8_keeps_server_error_rather_than_invalid_integer(mousewheel_app, control_host):
    code, _ = mousewheel_app.post(b"\xff")
    assert code == 500
    mousewheel_app.provider.assert_not_called()
    mousewheel_app.controller.scroll.assert_not_called()
    control_host.console.assert_not_called()
