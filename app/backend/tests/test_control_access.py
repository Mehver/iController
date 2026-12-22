# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import asyncio
import ast
import importlib
from pathlib import Path
import socket
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import urlsplit

import pytest


@pytest.fixture
def host(tmp_path):
    desktop, clipboard = Mock(), Mock()
    # Isolate desktop imports; do not require DISPLAY or touch real input devices.
    with patch.dict(sys.modules, pyautogui=desktop, pyperclip=clipboard):
        server = importlib.import_module('HostCore.http_server')
        from HostCore.infra.files.config import Config
        from HostCore.infra.files.log_manager import LogManager
        keyboard = importlib.import_module('HostCore.http_server.route.keyboard')
        (tmp_path / 'index.html').write_text('Controller UI', encoding='utf-8')
        with patch.multiple(Config.HttpServer, IP_CHECK_MODE='blacklist', IP_BLACKLIST=[]), \
                patch.object(LogManager, 'log_console'), patch.object(LogManager, 'log_connection'), \
                patch.object(keyboard, 'pyautogui', desktop), patch.object(keyboard, 'pyperclip', clipboard):
            yield server.HttpServer(str(tmp_path)), desktop, clipboard


AUTHORITY = '192.168.1.23:3030'
ORIGIN = 'http://' + AUTHORITY


async def send(app, path, method='GET', body=None, headers=(), *, auth=False):
    headers = list(headers)
    if not any(key.lower() == 'host' for key, _ in headers):
        headers.append(('Host', AUTHORITY))
    if auth:
        headers.append(('Authorization', f"Bearer {app.extensions['pairing_token']}"))
    return await app.test_client().open(path, method=method, data=body, headers=headers,
                                        scope_base={'server': ('192.168.1.23', 3030),
                                                    'client': ('192.168.1.24', 50123)})


def test_all_control_routes_require_auth_before_dispatch(host):
    app, _, _ = host

    async def exercise():
        rules = [rule for rule in app.url_map.iter_rules() if rule.rule.startswith('/api/')]
        assert len(rules) >= 13
        for rule in rules:
            handler = AsyncMock(return_value={'ok': True})
            app.view_functions[rule.endpoint] = handler
            method = 'POST' if 'POST' in rule.methods else 'GET'
            assert (await send(app, rule.rule, method)).status_code == 401
            handler.assert_not_awaited()
            content_type = {'/api/touchpad': 'application/octet-stream',
                            '/api/touchpad/reposition': None}.get(rule.rule, 'text/plain')
            headers = [('Content-Type', content_type)] if method == 'POST' and content_type else []
            headers += [('Origin', ORIGIN), ('Referer', ORIGIN + '/'), ('Sec-Fetch-Site', 'same-origin')]
            assert (await send(app, rule.rule, method, headers=headers, auth=True)).status_code == 200
            handler.assert_awaited_once()

    asyncio.run(exercise())


def test_keyboard_guard_and_paired_desktop_calls(host):
    app, desktop, clipboard = host
    token = app.extensions['pairing_token']

    async def exercise():
        path = '/api/keyboard/pastetext'
        text = [('Content-Type', 'text/plain; charset=UTF-8')]
        for extra, auth, expected in (
            ([], False, 401),
            ([('Authorization', 'Bearer malformed')], False, 401),
            ([('Authorization', 'Bearer ' + 'A' * 43)], False, 401),
            ([('Authorization', 'Bearer ' + token)], True, 401),
            ([('Origin', 'http://other.invalid')], True, 403),
            ([('Origin', 'null')], True, 403),
            ([('Referer', 'http://other.invalid/')], True, 403),
            ([('Host', 'other.invalid:3030'), ('Origin', 'http://other.invalid:3030')], True, 403),
            ([('Sec-Fetch-Site', 'cross-site')], True, 403),
        ):
            res = await send(app, path, 'POST', b'test text', text + extra, auth=auth)
            assert res.status_code == expected
            assert 'Access-Control-Allow-Origin' not in res.headers
            assert res.headers['Cache-Control'] == 'no-store'
        assert (await send(app, path, 'POST', b'test text', auth=True)).status_code == 415
        assert (await send(app, path, 'OPTIONS')).status_code == 403
        assert (await send(app, '/api/system/info?token=' + token)).status_code == 401
        assert desktop.mock_calls == clipboard.mock_calls == []

        with patch('HostCore.http_server.route.keyboard.platform.system', return_value='Windows'):
            res = await send(app, path, 'POST', b'test text', text, auth=True)
        assert res.status_code == 200
        clipboard.copy.assert_called_once_with('test text')
        desktop.hotkey.assert_called_once_with('ctrl', 'v')

    asyncio.run(exercise())


def test_public_ui_pairing_rotation_and_ip_filter(host):
    from HostCore.http_server import HttpServer
    from HostCore.http_server.access import pairing_url
    from HostCore.infra.files.config import Config

    app, _, _ = host
    token = app.extensions['pairing_token']
    assert Config.HttpServer.HOST == '127.0.0.1'
    url = urlsplit(pairing_url('0.0.0.0:3030', token, '192.168.1.23'))
    assert (url.netloc, url.query, url.fragment) == (AUTHORITY, '', 'pair=' + token)
    assert pairing_url('0.0.0.0:3030', token) is None
    assert pairing_url('0.0.0.0:3030', token, '') is None
    assert urlsplit(pairing_url('127.0.0.1:3030', token)).hostname == '127.0.0.1'
    assert urlsplit(pairing_url('192.168.1.23:3030', token)).hostname == '192.168.1.23'

    async def exercise():
        res = await send(app, '/')
        assert res.status_code == 200
        assert token not in await res.get_data(as_text=True)
        assert res.headers['Cache-Control'] == 'no-store'
        assert res.headers['Referrer-Policy'] == 'same-origin'
        assert "frame-ancestors 'none'" in res.headers['Content-Security-Policy']
        assert (await send(app, '/', headers=[('Host', 'other.invalid:3030')])).status_code == 403
        new = HttpServer(app.static_folder)
        assert new.extensions['pairing_token'] != token
        path = '/api/system/info'
        assert (await send(new, path, headers=[('Authorization', 'Bearer ' + token)])).status_code == 401
        assert (await send(new, path, auth=True)).status_code == 200
        with patch.multiple(Config.HttpServer, IP_CHECK_MODE='whitelist', IP_WHITELIST=['127.0.0.1']):
            assert (await send(new, path, auth=True)).status_code == 403

    asyncio.run(exercise())


def test_cli_no_qr_when_lan_detection_fails(capsys):
    from HostDesktopCLI.cli_qrcode import url_to_qrcode_print

    with patch('HostDesktopCLI.cli_qrcode.segno.make') as make:
        url_to_qrcode_print(None)
        make.assert_not_called()
    message = capsys.readouterr().out
    assert 'actual LAN IPv4' in message
    assert '127.0.0.1' not in message


def test_gui_clears_old_qr_and_explains_missing_lan_ip(host):
    path = Path(__file__).resolve().parents[1] / 'HostDesktopGUI/main_page.py'
    tree = ast.parse(path.read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'MainPage')
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'on_state_changed')
    method.decorator_list = []
    ns = {'tr': lambda zh, en: en}
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(path), 'exec'), ns)
    page = SimpleNamespace(power_button=Mock(), status_label=Mock(), qr_view=Mock(),
                           qr_url_label=Mock(), _local_ip=None, _validate_all=Mock())
    running = SimpleNamespace(phase='running', running=True, bind='0.0.0.0:3030', pairing_token='secret')
    ns['on_state_changed'](page, running)
    page.qr_view.clear.assert_called_once()
    page.qr_view.set_url.assert_not_called()
    message = page.qr_url_label.setText.call_args.args[0]
    assert 'actual LAN IPv4' in message and 'secret' not in message

    page._local_ip = '192.168.1.23'
    ns['on_state_changed'](page, running)
    page.qr_view.set_url.assert_called_once_with('http://192.168.1.23:3030/#pair=secret')
    stopped = SimpleNamespace(phase='stopped', running=False)
    ns['on_state_changed'](page, stopped)
    assert page.qr_url_label.setText.call_args.args == ('',)


def test_hypercorn_wildcard_preserves_accepted_address(host):
    from hypercorn.asyncio import serve
    from hypercorn.config import Config

    app, _, _ = host

    async def exercise():
        stop = asyncio.Event()
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        config = Config()
        config.bind = [f'0.0.0.0:{port}']
        task = asyncio.create_task(serve(app, config, shutdown_trigger=stop.wait))

        async def get(hostname):
            for _ in range(100):
                if task.done():
                    task.result()
                try:
                    reader, writer = await asyncio.open_connection('127.0.0.1', port)
                    break
                except ConnectionRefusedError:
                    await asyncio.sleep(0.01)
            else:
                pytest.fail('Listener never became ready')
            try:
                token = app.extensions['pairing_token']
                writer.write((f'GET /api/system/info HTTP/1.1\r\nHost: {hostname}:{port}\r\n'
                              f'Authorization: Bearer {token}\r\nConnection: close\r\n\r\n').encode())
                await writer.drain()
                return int((await asyncio.wait_for(reader.readline(), 2)).split()[1])
            finally:
                writer.close()
                await writer.wait_closed()

        try:
            assert await get('127.0.0.1') == 200
            assert await get('localhost') == 200
            assert await get('127.0.0.2') == 403
        finally:
            stop.set()
            await asyncio.wait_for(task, 5)

    asyncio.run(exercise())
