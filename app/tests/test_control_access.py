# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from __future__ import annotations

import asyncio
import ast
import importlib
from pathlib import Path
import socket
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from ._paths import CORE, CORE_UI


@pytest.fixture
def host(tmp_path, monkeypatch):
    desktop, clipboard = Mock(), Mock()
    monkeypatch.chdir(tmp_path)
    with patch.dict(sys.modules, pyautogui=desktop, pyperclip=clipboard):
        server = importlib.import_module('icontroller_core.http_server')
        from icontroller_core.infra.files.config import Config
        from icontroller_core.infra.files.log_manager import LogManager
        keyboard = importlib.import_module('icontroller_core.http_server.route.keyboard')
        from icontroller_core.input_controller.desktop import DesktopInputController
        (tmp_path / 'index.html').write_text('Controller UI', encoding='utf-8')
        with patch.multiple(Config.HttpServer, IP_CHECK_MODE='blacklist', IP_BLACKLIST=[],
                            IP_WHITELIST=['127.0.0.1', 'localhost'], active=Config.HttpServer.active), \
                patch.object(LogManager, 'log_console'), patch.object(LogManager, 'log_connection'), \
                patch.object(keyboard, 'get_input_controller', lambda: DesktopInputController()):
            Config.save()
            yield server.HttpServer(str(tmp_path)), desktop, clipboard


AUTHORITY = '192.168.1.23:3030'
ORIGIN = 'http://' + AUTHORITY
PHONE = '192.168.1.24'


@pytest.mark.parametrize('mode', ['blacklist', 'whitelist'])
def test_registration(host, mode):
    from icontroller_core.devices import mark_device
    from icontroller_core.infra.files.config import Config
    app, *_ = host
    http = Config.HttpServer
    http.IP_CHECK_MODE = mode
    mark_device(Config, PHONE, True)
    session = app.registration
    save = Mock(side_effect=lambda peer: mark_device(Config, peer, False))

    async def post(token, origin=ORIGIN):
        return (await send(app, '/api/register', 'POST', token.encode(), [
            ('Origin', origin), ('Content-Type', 'text/plain;charset=UTF-8'),
            ('Content-Length', '43'), ('X-Forwarded-For', '192.0.2.1')])).status_code

    async def exercise():
        for path in ('/', '/api/system/info', '/register/', '/api/register'):
            assert (await send(app, path)).status_code == 403
        for path in ('/register', '/register.js'):
            assert (await send(app, path)).status_code == 200
        assert PHONE in http.active.ip_blacklist
        session.reset(True, AUTHORITY)
        token, _ = session.tick(save)
        assert await post(token, 'https://example.org') == 403
        assert await post('!' * 43) == 403
        requests = asyncio.gather(post(token), post(token))
        while not requests.done():
            await asyncio.sleep(.005)
            session.tick(save)
        assert sorted(await requests) == [204, 403]
        save.assert_called_once_with(PHONE)
        assert await post(token) == 403
        assert session.tick(save)[0] != token
        assert PHONE not in http.active.ip_blacklist and PHONE in http.active.ip_whitelist
        assert http.active.ip_check_mode == mode
        assert (await send(app, '/')).status_code == 200
    asyncio.run(exercise())


def test_registration_grace_period_http(host, monkeypatch):
    from icontroller_core.devices import mark_device
    from icontroller_core.infra.files.config import Config
    app, *_ = host
    now = 100
    monkeypatch.setattr('icontroller_core.registration.monotonic', lambda: now)
    session = app.registration
    save = Mock(side_effect=lambda peer: mark_device(Config, peer, False))

    async def post(token):
        return (await send(app, '/api/register', 'POST', token.encode(), [
            ('Origin', ORIGIN), ('Content-Type', 'text/plain;charset=UTF-8'),
            ('Content-Length', '43'), ('X-Forwarded-For', '192.0.2.1')])).status_code

    async def submit(token):
        task = asyncio.create_task(post(token))
        while not task.done():
            await asyncio.sleep(.005)
            session.tick(save)
        return await task

    async def exercise():
        nonlocal now
        session.reset(True, AUTHORITY)
        old, _ = session.tick(save)
        now += 60 + 1
        assert await submit(old) == 204
        fresh = session.token
        assert fresh != old
        save.assert_called_once_with(PHONE)
        assert await post(old) == 403

        save.reset_mock()
        session.reset(True, AUTHORITY)
        expired, _ = session.tick(save)
        now += 60 + 3
        assert await post(expired) == 403
        fresh, _ = session.tick(save)
        assert fresh != expired
        assert await submit(fresh) == 204
        save.assert_called_once_with(PHONE)
        assert await post(expired) == 403

    asyncio.run(exercise())


async def send(app, path, method='GET', body=None, headers=(), *, ip=PHONE):
    headers = list(headers)
    if not any(key.lower() == 'host' for key, _ in headers):
        headers.append(('Host', AUTHORITY))
    return await app.test_client().open(path, method=method, data=body, headers=headers,
                                        scope_base={'server': ('192.168.1.23', 3030), 'client': (ip, 50123)})


@pytest.mark.parametrize('mode', ['blacklist', 'whitelist'])
def test_ipv6_device_literal_matches_http(host, mode):
    from icontroller_core.devices import matches, mark_device
    from icontroller_core.infra.files.config import Config
    app, *_ = host
    expanded = '2001:0db8:0000:0000:0000:0000:0000:0001'
    peer = '2001:db8::1'
    http = Config.HttpServer
    http.IP_CHECK_MODE = mode
    http.IP_BLACKLIST = [expanded]
    http.IP_WHITELIST = [expanded]
    Config.save()
    black = mode == 'blacklist'
    assert not matches(peer, set(http.active.ip_blacklist))
    assert not matches(peer, set(http.active.ip_whitelist))
    assert asyncio.run(send(app, '/', ip=peer)).status_code == (200 if black else 403)
    mark_device(Config, peer, black)
    assert matches(peer, set(http.active.ip_blacklist)) == black
    assert matches(peer, set(http.active.ip_whitelist)) != black
    assert asyncio.run(send(app, '/', ip=peer)).status_code == (403 if black else 200)


def test_device_denials_and_live_marks(host):
    from icontroller_core.devices import history, mark_device
    from icontroller_core.infra.files.config import Config
    app, *_ = host
    peer = '192.0.2.14'
    forged = '192.0.2.15'
    before = history.snapshot()
    http = Config.HttpServer
    mark_device(Config, peer, True)
    assert http.active.ip_check_mode == 'blacklist'
    assert asyncio.run(send(app, '/', headers=[('X-Forwarded-For', forged)], ip=peer)).status_code == 403
    first = history.snapshot()
    assert first[peer][0] == before.get(peer, (0,))[0] + 1
    assert first.get(forged) == before.get(forged)
    mark_device(Config, peer, False)
    assert peer not in http.active.ip_blacklist and peer in http.active.ip_whitelist
    assert asyncio.run(send(app, '/', ip=peer)).status_code == 200
    assert asyncio.run(send(app, '/api/system/info', headers=[('Origin', 'null')], ip=peer)).status_code == 403
    count, last = history.snapshot()[peer]
    assert count == first[peer][0] + 2 and last >= first[peer][1]
    previous = http.active
    with patch.object(Config, '_write', side_effect=OSError), pytest.raises(OSError):
        mark_device(Config, peer, True)
    assert http.active == Config.http_policy() == previous


def test_all_control_routes_direct_same_origin(host):
    app, _, _ = host

    async def exercise():
        rules = [rule for rule in app.url_map.iter_rules() if rule.rule.startswith('/api/')]
        assert len(rules) >= 13
        for rule in rules:
            handler = AsyncMock(return_value={'ok': True})
            app.view_functions[rule.endpoint] = handler
            method = 'POST' if 'POST' in rule.methods else 'GET'
            assert (await send(app, rule.rule, method, headers=[('Origin', 'null')])).status_code == 403
            handler.assert_not_awaited()
            content_type = {'/api/touchpad': 'application/octet-stream',
                            '/api/touchpad/reposition': None}.get(rule.rule, 'text/plain')
            headers = [('Content-Type', content_type)] if method == 'POST' and content_type else []
            headers += [('Origin', ORIGIN), ('Referer', ORIGIN + '/'), ('Sec-Fetch-Site', 'same-origin')]
            assert (await send(app, rule.rule, method, headers=headers)).status_code == 200
            handler.assert_awaited_once()

    asyncio.run(exercise())


def test_keyboard_guard_and_desktop_calls(host):
    app, desktop, clipboard = host

    async def exercise():
        path = '/api/keyboard/pastetext'
        text = [('Content-Type', 'text/plain; charset=UTF-8')]
        origin = [('Origin', ORIGIN)]
        for extra in ([], [('Origin', 'http://other.invalid')], [('Origin', 'null')],
                      origin + [('Referer', 'http://other.invalid/')],
                      [('Host', 'other.invalid:3030'), ('Origin', 'http://other.invalid:3030')],
                      origin + [('Sec-Fetch-Site', 'cross-site')]):
            res = await send(app, path, 'POST', b'test text', text + extra)
            assert res.status_code == 403
            assert 'Access-Control-Allow-Origin' not in res.headers
            assert res.headers['Cache-Control'] == 'no-store'
        assert (await send(app, path, 'POST', b'a', origin)).status_code == 415
        assert (await send(app, path, 'OPTIONS')).status_code == 403
        assert desktop.mock_calls == clipboard.mock_calls == []
        with patch('icontroller_core.http_server.route.keyboard.platform.system', return_value='Windows'):
            res = await send(app, path, 'POST', b'test text', text + origin)
        assert res.status_code == 200
        clipboard.copy.assert_called_once_with('test text')
        desktop.hotkey.assert_called_once_with('ctrl', 'v')
        app.view_functions['keyboard_pastetext'] = AsyncMock(return_value={'ok': True})
        assert (await send(app, path, 'POST', b'a', text + [('Sec-Fetch-Site', 'same-origin')])).status_code == 200

    asyncio.run(exercise())


def test_ui_and_plain_url(host):
    from icontroller_core.http_server.access import control_url
    app, _, _ = host
    assert control_url('0.0.0.0:3030', '192.168.1.23') == ORIGIN + '/'
    assert control_url('0.0.0.0:3030') is None
    assert control_url('0.0.0.0:3030', '') is None
    assert control_url('127.0.0.1:3030') == 'http://127.0.0.1:3030/'
    assert control_url(AUTHORITY) == ORIGIN + '/'
    res = asyncio.run(send(app, '/'))
    assert res.status_code == 200
    assert res.headers['Cache-Control'] == 'no-store'
    assert res.headers['Referrer-Policy'] == 'same-origin'
    assert "frame-ancestors 'none'" in res.headers['Content-Security-Policy']
    assert asyncio.run(send(app, '/', headers=[('Host', 'other.invalid:3030')])).status_code == 403


def test_cli_address_prompt_and_plain_qr(host, capsys):
    source = (CORE / 'icontroller_cli/__init__.py').read_text(encoding='utf-8')
    calls = [ast.unparse(node.func) for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Call)]
    assert 'get_address' in calls and 'print_config_warnings' not in calls
    segno = Mock()
    with patch.dict(sys.modules, segno=segno):
        sys.modules.pop('icontroller_cli.cli_qrcode', None)
        from icontroller_cli.cli_qrcode import url_to_qrcode_print
        url_to_qrcode_print(None)
        segno.make.assert_not_called()
        out = capsys.readouterr().out
        assert 'actual LAN IPv4' in out and '127.0.0.1' not in out
        url = ORIGIN + '/'
        url_to_qrcode_print(url)
        segno.make.assert_called_once_with(url)
        out = capsys.readouterr().out
        assert url in out and 'Control URL:' in out


def test_startup_status_warns_for_blacklist_and_experimental_brightness(host, capsys):
    from icontroller_core.http_server import HttpServer
    from icontroller_core.infra.files.config import Config
    helper = Config.http_policy({'IP_CHECK_MODE': 'blacklist', 'IP_BLACKLIST': ['10.0.0.1', '192.168.1.20'],
                                 'IP_WHITELIST': ['127.0.0.1']})
    divider = '=' * 60 + '\n'
    previous_mode = Config.Brightness.MODE
    try:
        with patch.object(Config.HttpServer, 'active', helper):
            Config.Brightness.MODE = 0
            HttpServer(host[0].static_folder)
            assert capsys.readouterr().out == (
                divider
                + '⚠ Blacklist mode is unsafe: any device not listed can control this host.\n'
                + 'IP blacklist: [10.0.0.1], [192.168.1.20]\n'
                + 'Brightness mode 0: Hardware first, overlay fallback.\n'
                + divider
            )
            Config.Brightness.MODE = 2
            HttpServer(host[0].static_folder)
            assert capsys.readouterr().out == (
                divider
                + '⚠ Blacklist mode is unsafe: any device not listed can control this host.\n'
                + 'IP blacklist: [10.0.0.1], [192.168.1.20]\n'
                + 'Brightness mode 2: Gamma (experimental)\n'
                + '⚠ Experimental; abnormal exits may tint colors and require manual calibration.\n'
                + divider
            )

        whitelist = Config.http_policy({'IP_CHECK_MODE': 'whitelist', 'IP_BLACKLIST': [],
                                        'IP_WHITELIST': ['127.0.0.1', 'localhost']})
        with patch.object(Config.HttpServer, 'active', whitelist):
            HttpServer(host[0].static_folder)
            assert capsys.readouterr().out == (
                divider
                + 'Whitelist mode: only IPs in the list can connect; other devices are rejected.\n'
                + 'IP whitelist: [127.0.0.1], [localhost]\n'
                + 'Brightness mode 2: Gamma (experimental)\n'
                + '⚠ Experimental; abnormal exits may tint colors and require manual calibration.\n'
                + divider
            )
    finally:
        Config.Brightness.MODE = previous_mode


def test_startup_status_cli_only_warns_for_brightness_mode_one(host, capsys, monkeypatch):
    import icontroller_core.http_server as http_server_module
    from icontroller_core.http_server import HttpServer
    from icontroller_core.infra.files.config import Config
    whitelist = Config.http_policy({'IP_CHECK_MODE': 'whitelist', 'IP_BLACKLIST': [],
                                    'IP_WHITELIST': ['127.0.0.1', 'localhost']})
    divider = '=' * 60 + '\n'
    previous_mode = Config.Brightness.MODE
    try:
        Config.Brightness.MODE = 1
        with patch.object(Config.HttpServer, 'active', whitelist):
            monkeypatch.setattr(http_server_module, 'get_environment_context',
                                lambda: SimpleNamespace(host='cli'))
            HttpServer(host[0].static_folder)
            out = capsys.readouterr().out
            assert out == (
                divider
                + 'Whitelist mode: only IPs in the list can connect; other devices are rejected.\n'
                + 'IP whitelist: [127.0.0.1], [localhost]\n'
                + 'Brightness mode 1: Overlay (dim only).\n'
                + '⚠ Brightness mode 1 is unavailable in CLI: overlay brightness requires the desktop GUI; '
                  'use mode 0 or 2, or run the GUI build.\n'
                + divider
            )

            monkeypatch.setattr(http_server_module, 'get_environment_context',
                                lambda: SimpleNamespace(host='qt_gui'))
            HttpServer(host[0].static_folder)
            out = capsys.readouterr().out
            assert 'Brightness mode 1: Overlay (dim only).' in out
            assert 'unavailable in CLI' not in out
    finally:
        Config.Brightness.MODE = previous_mode


def test_live_save_reload_and_failures(host, capsys):
    from icontroller_core.infra.files.config import Config
    app, _, _ = host
    http = Config.HttpServer
    path = Path('config.toml')
    old = path.read_text()
    assert 'TOKEN_ENABLED' not in old

    def status():
        return asyncio.run(send(app, '/api/system/info')).status_code

    assert status() == 200
    http.IP_BLACKLIST = [PHONE]
    Config.save()
    assert status() == 403
    assert PHONE + ' (blacklisted)' in capsys.readouterr().out
    http.IP_CHECK_MODE = 'whitelist'
    http.IP_WHITELIST = [PHONE]
    with patch.object(Config, '_write', side_effect=OSError('disk full')), pytest.raises(OSError):
        Config.save()
    assert status() == 403
    Config.save()
    assert status() == 200
    assert http.active.ip_blacklist == http.active.ip_whitelist == (PHONE,)
    for invalid in ('IP_CHECK_MODE="bad"', 'IP_BLACKLIST="localhost"', 'IP_WHITELIST=["invalid"]'):
        path.write_text('[HttpServer]\n' + invalid)
        with pytest.raises(ValueError):
            Config.init()
        assert status() == 200
    path.write_text('[HttpServer]\nIP_CHECK_MODE="blacklist"')
    Config.init()
    assert status() == 403
    path.write_text(old)
    Config.init()
    assert status() == 200


def test_legacy_empty_blacklist_remains_explicit(tmp_path, monkeypatch):
    from icontroller_core.infra.files.config import Config
    monkeypatch.chdir(tmp_path)
    Path('config.yaml').write_text('HttpServer:\n  HOST: 0.0.0.0\n  IP_CHECK_MODE: blacklist\n  IP_BLACKLIST: []\n')
    http = Config.HttpServer
    with patch.multiple(http, HOST=http.HOST, IP_CHECK_MODE=http.IP_CHECK_MODE,
                        IP_BLACKLIST=http.IP_BLACKLIST, IP_WHITELIST=http.IP_WHITELIST, active=http.active):
        Config.init()
        assert Path('config.yaml.deprecated').exists()
        assert Path('config.toml').exists()
        Config.init()
        assert http.HOST == '0.0.0.0'
        assert http.active == ('blacklist', (), ('127.0.0.1', 'localhost'))


def test_default_whitelist_exact_loopback_and_ip_first(host, capsys):
    from icontroller_core.http_server import HttpServer
    from icontroller_core.infra.files.config import Config
    Config.HttpServer.IP_CHECK_MODE = 'whitelist'
    Config.save()
    app = HttpServer(host[0].static_folder)
    assert capsys.readouterr().out == (
        '=' * 60 + '\n'
        + 'Whitelist mode: only IPs in the list can connect; other devices are rejected.\n'
        + 'IP whitelist: [127.0.0.1], [localhost]\n'
        + 'Brightness mode 0: Hardware first, overlay fallback.\n'
        + '=' * 60 + '\n'
    )
    for ip, status in [('127.0.0.1', 200), ('127.0.0.2', 403), ('::1', 200), (PHONE, 403)]:
        response = asyncio.run(send(app, '/api/system/info', headers=[('X-Forwarded-For', '127.0.0.1')], ip=ip))
        assert response.status_code == status
    assert asyncio.run(send(app, '/')).status_code == 403
    out = capsys.readouterr().out
    assert '127.0.0.2 (not whitelisted)' in out and PHONE + ' (not whitelisted)' in out


def test_gui_clears_old_qr_and_explains_missing_lan_ip(host):
    path = CORE_UI / 'icontroller_desktop/main_page.py'
    tree = ast.parse(path.read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'MainPage')
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'on_state_changed')
    method.decorator_list = []
    ns = {'tr': lambda zh, en: en}
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(path), 'exec'), ns)
    page = SimpleNamespace(power_button=Mock(), status_label=Mock(), qr_view=Mock(),
                           qr_url_label=Mock(), _local_ip=None, _validate_all=Mock(),
                           _state=SimpleNamespace(running=False), append_log=Mock())
    running = SimpleNamespace(phase='running', running=True, bind='0.0.0.0:3030', request_id=1)
    ns['on_state_changed'](page, running)
    page.qr_view.clear.assert_called_once()
    page.qr_view.set_url.assert_not_called()
    assert page._link is None
    assert 'actual LAN IPv4' in page.qr_url_label.setText.call_args.args[0]
    page._local_ip = '192.168.1.23'
    ns['on_state_changed'](page, running)
    page.qr_view.set_url.assert_called_once_with(ORIGIN + '/')
    assert page._link == ORIGIN + '/'
    ns['on_state_changed'](page, SimpleNamespace(phase='stopped', running=False))
    assert page.qr_url_label.setText.call_args.args == ('',)
    assert page._link is None


def test_quick_link_copy_uses_current_url_only(monkeypatch):
    path = CORE_UI / 'icontroller_desktop/main_page.py'
    tree = ast.parse(path.read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'MainPage')
    cls.bases = []
    cls.body = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in ('_link', '_copy_link')]
    ns = {'tr': lambda zh, en: en}
    exec(compile(ast.Module(body=[cls], type_ignores=[]), str(path), 'exec'), ns)
    qt = Mock()
    for module in ('QtCore', 'QtGui', 'QtWidgets'):
        monkeypatch.setitem(sys.modules, 'PySide6.' + module, qt)
    page = ns['MainPage']()
    page._state = SimpleNamespace(running=True)
    page._busy = False
    page.qr_view, page.qr_url_label = Mock(), Mock()
    page._link = ORIGIN + '/'
    for widget in (page.qr_view, page.qr_url_label):
        action, hint = widget.set_action.call_args.args
        assert hint == 'Click to copy'
        action()
        qt.QApplication.clipboard().setText.assert_called_with(ORIGIN + '/')
    assert qt.QToolTip.showText.call_count == 2
    page._link = None
    action()
    assert qt.QApplication.clipboard().setText.call_count == 2


def test_hypercorn_wildcard_preserves_accepted_address(host):
    from hypercorn.asyncio import serve
    from hypercorn.config import Config

    async def exercise():
        stop = asyncio.Event()
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        config = Config()
        config.bind = [f'0.0.0.0:{port}']
        task = asyncio.create_task(serve(host[0], config, shutdown_trigger=stop.wait))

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
                writer.write((f'GET /api/system/info HTTP/1.1\r\nHost: {hostname}:{port}\r\n'
                              'Connection: close\r\n\r\n').encode())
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
