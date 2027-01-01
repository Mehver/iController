# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
import ast
import asyncio
import io
import pytest
import runpy
from concurrent.futures import ThreadPoolExecutor
import sys
from threading import Event
import types
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

from icontroller_core.devices import DeviceHistory, matches, mark_device
from icontroller_core.registration import GRACE_SECONDS, Registration
from ._paths import CORE_UI


def test_registration_queue_timeout_prevents_late_save(monkeypatch):
    monkeypatch.setattr('icontroller_core.registration.QUEUE_TIMEOUT', 0)
    session = Registration()
    session.reset(True)
    save = Mock()
    token, _ = session.tick(save)
    assert not asyncio.run(session.submit(token.encode(), '::1'))
    assert session.tick(save)[0] == token
    save.assert_not_called()


@pytest.mark.parametrize('success', [True, False])
def test_registration_timeout_waits_for_started_save(monkeypatch, success):
    monkeypatch.setattr('icontroller_core.registration.QUEUE_TIMEOUT', 0)
    session = Registration()
    session.reset(True)
    started, release = Event(), Event()

    def save(peer):
        started.set()
        assert release.wait(3)
        if not success:
            raise OSError

    async def exercise():
        token, _ = session.tick(save)
        task = asyncio.create_task(session.submit(token.encode(), '::1'))
        await asyncio.sleep(0)
        # Start on another thread before the event loop runs the due timeout.
        with ThreadPoolExecutor(1) as pool:
            gui = pool.submit(session.tick, save)
            try:
                assert started.wait(2)
                await asyncio.sleep(.02)
                assert not task.done()
            finally:
                release.set()
            assert await task is success
            if success:
                assert gui.result()[0] != token
            else:
                with pytest.raises(OSError):
                    gui.result()
    asyncio.run(exercise())


def test_registration_revocation_and_failure(monkeypatch):
    now = 10
    monkeypatch.setattr('icontroller_core.registration.monotonic', lambda: now)
    session = Registration()
    save = Mock(side_effect=OSError)
    session.reset(True)
    token, seconds = session.tick(save)
    assert seconds == 60
    now += 60 + GRACE_SECONDS
    assert not asyncio.run(session.submit(token.encode(), '::1'))
    fresh, seconds = session.tick(save)
    assert fresh != token and seconds == 60
    session.reset(True)
    assert not asyncio.run(session.submit(fresh.encode(), '::1'))

    async def exercise():
        token, _ = session.tick(save)
        task = asyncio.create_task(session.submit(token.encode(), '::1'))
        await asyncio.sleep(0)
        with pytest.raises(OSError):
            session.tick(save)
        assert not await task
        task = asyncio.create_task(session.submit(token.encode(), '::1'))
        await asyncio.sleep(0)
        session.reset()
        assert not await task
        assert not await session.submit(token.encode(), '::1')
        save.assert_called_once_with('::1')
    asyncio.run(exercise())


def test_concurrent_requests_and_snapshot_isolation():
    history = DeviceHistory()
    history.record(None)
    history.record('::1')
    first = history.snapshot()
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(history.record, ['::1', '192.0.2.1'] * 1000))
    rows = history.snapshot()
    assert first['::1'][0] == 1
    assert rows['::1'][1] >= first['::1'][1]
    assert {ip: row[0] for ip, row in rows.items()} == {'::1': 1001, '192.0.2.1': 1000}


def test_loopback_mark_leaves_other_address_and_mode_alone():
    http = SimpleNamespace(IP_CHECK_MODE='whitelist', IP_BLACKLIST=['::1'],
                           IP_WHITELIST=['localhost', '::1', '::1'])
    config = SimpleNamespace(HttpServer=http, save=Mock())
    mark_device(config, '::1', True)
    assert http.IP_BLACKLIST == ['::1']
    assert http.IP_WHITELIST == ['127.0.0.1']
    assert http.IP_CHECK_MODE == 'whitelist'
    config.save.assert_called_once_with()


def test_unlist_removes_both_matches_and_preserves_other_entries():
    http = SimpleNamespace(IP_CHECK_MODE='whitelist', IP_BLACKLIST=['localhost', '::1', '192.0.2.1'],
                           IP_WHITELIST=['::1', '::1', '192.0.2.2'])
    config = SimpleNamespace(HttpServer=http, save=Mock(side_effect=OSError))
    before = http.IP_BLACKLIST, http.IP_WHITELIST
    with pytest.raises(OSError):
        mark_device(config, '::1', None)
    assert http.IP_BLACKLIST is before[0] and http.IP_WHITELIST is before[1]
    config.save.side_effect = None
    mark_device(config, '::1', None)
    assert http.IP_BLACKLIST == ['127.0.0.1', '192.0.2.1']
    assert http.IP_WHITELIST == ['192.0.2.2']
    assert http.IP_CHECK_MODE == 'whitelist'
    assert config.save.call_count == 2


def test_literal_ipv6_source_and_localhost_exception():
    expanded = '0:0:0:0:0:0:0:1'
    history = DeviceHistory()
    history.record(expanded)
    assert list(history.snapshot()) == [expanded]
    assert not matches(expanded, {'::1'})
    assert matches(expanded, {'localhost'})
    assert not matches('127.0.0.2', {'localhost'})
    http = SimpleNamespace(IP_BLACKLIST=['localhost'], IP_WHITELIST=[])
    mark_device(SimpleNamespace(HttpServer=http, save=Mock()), expanded, False)
    assert http.IP_WHITELIST == [expanded]
    assert http.IP_BLACKLIST == ['127.0.0.1']


def test_device_action_preserves_drafts_and_blocks_list_conflicts():
    path = CORE_UI / 'icontroller_desktop/devices_page.py'
    tree = ast.parse(path.read_text(encoding='utf-8'))
    method = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == 'mark')
    http = SimpleNamespace(IP_CHECK_MODE='whitelist', IP_BLACKLIST=[], IP_WHITELIST=[])
    config = SimpleNamespace(HttpServer=http, save=Mock())
    dialogs = Mock()
    scope = dict(Config=config, QMessageBox=dialogs, tr=lambda zh, en: en, mark_device=mark_device)
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(path), 'exec'), scope)
    page = Mock()
    settings = page.settings.return_value
    settings.blacklist_edit.toPlainText.return_value = 'draft'
    settings.whitelist_edit.toPlainText.return_value = ''
    scope['mark'](page, '10.0.0.2', False)
    dialogs.warning.assert_called_once()
    config.save.assert_not_called()
    settings.blacklist_edit.setPlainText.assert_not_called()
    page.refresh.assert_called_once()  # Restore the saved selection after a rejected action.
    page.refresh.reset_mock()
    settings.blacklist_edit.toPlainText.return_value = ''
    settings.host_edit.setText('unsaved')
    scope['mark'](page, '10.0.0.2', False)
    config.save.assert_called_once_with()
    settings.whitelist_edit.setPlainText.assert_called_once_with('10.0.0.2')
    settings.host_edit.setText.assert_called_once_with('unsaved')
    settings.save.assert_not_called()
    page.refresh.assert_called_once()


def test_device_list_combo_follows_saved_policy(monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM', 'offscreen')
    pytest.importorskip('PySide6')
    pytest.importorskip('segno')
    from PySide6.QtWidgets import QApplication
    from icontroller_desktop import devices_page as ui

    app = QApplication.instance() or QApplication([])
    peer = '192.0.2.10'
    http = SimpleNamespace(IP_BLACKLIST=[peer], IP_WHITELIST=[peer])

    def apply_lists():
        http.active = SimpleNamespace(ip_check_mode='whitelist', ip_blacklist=tuple(http.IP_BLACKLIST),
                                      ip_whitelist=tuple(http.IP_WHITELIST))

    apply_lists()
    save = Mock(side_effect=apply_lists)
    monkeypatch.setattr(ui, 'Config', SimpleNamespace(HttpServer=http, save=save))
    monkeypatch.setattr(ui, 'history', SimpleNamespace(snapshot=lambda: {peer: (3, 0)}))
    monkeypatch.setattr(ui, 'tr', lambda zh, en: zh)
    monkeypatch.setattr(ui, 'QMessageBox', Mock())
    page = ui.DevicesPage(lambda: None)
    try:
        row = page.rows[peer]
        combo = row.combo
        assert page.table.columnCount() == 4
        assert page.table.headerItem().text(3) == '权限标记'
        assert page.table.itemWidget(row, 3).layout().itemAt(0).widget() is combo
        assert [combo.itemText(i) for i in range(combo.count())] == ['黑名单', '不记录', '白名单']
        assert combo.currentIndex() == -1 and combo.placeholderText() == '黑名单 / 白名单'
        for index, expected in ((1, ([], [])), (0, ([peer], [])), (2, ([], [peer]))):
            combo.setCurrentIndex(index)
            combo.activated.emit(index)
            assert (http.IP_BLACKLIST, http.IP_WHITELIST) == expected
            assert combo.currentIndex() == index and row.text(1) == '3'
        page.refresh()
        combo.activated.emit(2)
        assert save.call_count == 3
        save.side_effect = OSError('write failed')
        combo.setCurrentIndex(1)
        combo.activated.emit(1)
        assert combo.currentIndex() == 2 and combo.currentText() == '白名单'
        ui.QMessageBox.critical.assert_called_once()
        monkeypatch.setattr(ui, 'tr', lambda zh, en: en)
        page.retranslate()
        assert [page.table.headerItem().text(i) for i in range(4)] == [
            'IP', 'Requests', 'Last Request', 'Access Label',
        ]
        assert combo.currentText() == 'Whitelist' and combo.placeholderText() == 'Blacklist / Whitelist'
    finally:
        page.close()
        page.deleteLater()
        app.processEvents()


def test_registration_grace_period_allows_old_code_then_replaces(monkeypatch):
    now = 10
    monkeypatch.setattr('icontroller_core.registration.monotonic', lambda: now)
    session = Registration()
    session.reset(True)
    save = Mock()
    old, seconds = session.tick(save)
    assert seconds == 60
    now += 60 + GRACE_SECONDS - 0.5
    assert session.tick(save) == (old, 0)

    async def exercise():
        task = asyncio.create_task(session.submit(old.encode(), '::1'))
        await asyncio.sleep(0)
        assert not task.done()
        fresh, seconds = session.tick(save)
        assert await task is True
        assert fresh != old and seconds == 60
        save.assert_called_once_with('::1')
        assert session.tick(save)[0] == fresh
        assert not await session.submit(old.encode(), '::1')
    asyncio.run(exercise())


def test_registration_grace_boundary_rejects_old_and_accepts_new(monkeypatch):
    now = 10
    monkeypatch.setattr('icontroller_core.registration.monotonic', lambda: now)
    session = Registration()
    session.reset(True)
    save = Mock()
    old, _ = session.tick(save)
    now += 60 + GRACE_SECONDS
    assert not asyncio.run(session.submit(old.encode(), '::1'))
    fresh, seconds = session.tick(save)
    assert fresh != old and seconds == 60

    async def exercise():
        task = asyncio.create_task(session.submit(fresh.encode(), '::1'))
        await asyncio.sleep(0)
        next_token, seconds = session.tick(save)
        assert await task is True
        assert next_token != fresh and seconds == 60
        save.assert_called_once_with('::1')
    asyncio.run(exercise())


def test_registration_manual_reset_revokes_immediately(monkeypatch):
    now = 10
    monkeypatch.setattr('icontroller_core.registration.monotonic', lambda: now)
    session = Registration()
    session.reset(True, '192.168.1.23:3030')
    save = Mock()
    old, _ = session.tick(save)
    now += 60  # Still inside the grace window.
    session.reset(True, '192.168.1.23:3030')  # Refresh immediately rotates the code.
    assert not asyncio.run(session.submit(old.encode(), '::1', '192.168.1.23:3030'))
    fresh, _ = session.tick(save)
    assert fresh != old
    now += 60
    session.reset()  # Pause immediately clears even a grace-period code.
    assert not asyncio.run(session.submit(fresh.encode(), '::1'))
    assert session.tick(save)[0] is None


def _devices_namespace(language='en'):
    path = CORE_UI / 'icontroller_desktop/devices_page.py'
    tree = ast.parse(path.read_text(encoding='utf-8'))
    wanted_functions = {'_quick_label_height', '_quick_status_text',
                        '_quick_status_variants', '_quick_warning_variants'}
    wanted_methods = {'_controls', 'pause_registration', '_toggle', '_renew', '_authority',
                      '_tick', '_fit_quick', '_update_registration', 'suspend_registration', '_display_countdown',
                      'apply_theme'}
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and
                                                target.id.startswith('QUICK_') for target in node.targets):
            nodes.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in wanted_functions:
            nodes.append(node)
        elif isinstance(node, ast.ClassDef) and node.name == 'DevicesPage':
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name in wanted_methods:
                    item.decorator_list = []
                    nodes.append(item)
    namespace = {
        'tr': lambda zh, en: zh if language == 'zh' else en,
        'monotonic': Mock(return_value=100.0),
        'QMessageBox': Mock(),
        'urlsplit': urlsplit,
        'QRect': lambda *args: args,
        'Qt': SimpleNamespace(AlignCenter=1, TextWordWrap=2),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace


class _FakeLabel:
    def __init__(self):
        self.text = ''
        self.enabled = True
        self.fixed_height = self.fixed_width = None

    def setText(self, text):
        self.text = text

    def setEnabled(self, enabled):
        self.enabled = bool(enabled)


class _FakePixmap:
    def __init__(self, null=True):
        self.null = null

    def isNull(self):
        return self.null


class _FakeQR:
    def __init__(self):
        self._pixmap = _FakePixmap()
        self._paused = True
        self.urls = []
        self.clears = []

    def set_action(self, action):
        self.action = action

    def clear(self, paused=True, away=False):
        self.away = away
        self._paused = bool(paused)
        self._pixmap = _FakePixmap()
        self.clears.append(bool(paused))

    def set_url(self, url):
        self.urls.append(url)
        self._pixmap = _FakePixmap(False)


class _FakeSession:
    def __init__(self, responses=()):
        self.responses = list(responses)
        self.reset_calls = []
        self.tick_calls = 0

    def reset(self, *args):
        self.reset_calls.append(args)

    def tick(self, save):
        self.tick_calls += 1
        token, seconds = self.responses.pop(0)
        self.deadline = 100.0 + seconds
        return token, seconds


def _page(namespace, language='en', target=None):
    page = SimpleNamespace(
        target=target or (lambda: (None, '')),
        isVisible=lambda: True,
        host_active=lambda: True,
        _resume=None, _available=False, display_timer=Mock(),
        toggle=_FakeLabel(), renew=_FakeLabel(), countdown=_FakeLabel(), qr=_FakeQR(),
        session=None, base=None, shown=None,
    )
    page.mark = Mock()
    for name in ('_controls', 'pause_registration', '_toggle', '_renew', '_authority', '_tick',
                 '_update_registration', 'suspend_registration', '_display_countdown'):
        setattr(page, name, types.MethodType(namespace[name], page))
    page._controls()
    return page


def _luminance(color):
    def linear(byte):
        v = byte / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    return sum(weight * linear(byte) for weight, byte in
               zip((.2126, .7152, .0722), bytes.fromhex(color[1:])))


def test_theme_seed_preserves_tone_ranges_semantics_and_qr_contrast():
    config = runpy.run_path(str(CORE_UI / 'icontroller_desktop/gui_config.py'))
    default = config['build_palettes'](config['THEME_COLOR'])
    assert default['light']['accent'] == '#0891b2'
    assert default['dark']['accent'] == '#22d3ee'
    assert default['light']['window'] == '#e9edf2'
    assert default['dark']['window'] == '#1c1c1e'
    assert default['light']['qr_fg'] == '#0d1117'
    assert default['dark']['qr_fg'] == '#0c0f12'
    for seed in ('#bf40c2', '#2a9240'):
        for mode, p in config['build_palettes'](seed).items():
            original = default[mode]
            assert p.keys() == original.keys()
            for key in ('error', 'error_bg', 'warning'):
                assert p[key] == original[key]
            for key in ('accent', 'running_hover', 'window', 'qr_fg', 'text'):
                assert p[key] != original[key]
                old, new = (bytes.fromhex(colors[key][1:]) for colors in (original, p))
                assert (min(old), max(old)) == (min(new), max(new))
            for colors in (original, p):
                fg, bg = map(_luminance, (colors['qr_fg'], colors['qr_bg']))
                assert 0 < fg < min(_luminance(colors['window']), _luminance(colors['text']))
                assert (bg + .05) / (fg + .05) > 15
                paper = bytes.fromhex(colors['qr_bg'][1:])
                assert max(paper) - min(paper) <= 4


def test_registration_buttons_share_neutral_enabled_only_interactions():
    config = runpy.run_path(str(CORE_UI / 'icontroller_desktop/gui_config.py'))
    for mode in ('light', 'dark'):
        config['set_theme'](mode)
        p = config['palette']()
        css = config['build_stylesheet']()
        assert 'QPushButton:hover {' not in css
        assert 'QLabel#quickStatus, QPushButton#registrationAction' in css
        fg = _luminance(p['registration_fg'])
        distances = []
        for state, key in (('', 'bg'), (':enabled:hover', 'hover'), (':enabled:pressed', 'pressed'),
                           (':disabled', 'disabled')):
            rule = css.split('QPushButton#registrationAction' + state + ' {')[-1].split('}')[0]
            color = p['registration_' + key]
            assert color in rule and len(set(bytes.fromhex(color[1:]))) == 1
            if key != 'disabled':
                bg = _luminance(color)
                assert (max(fg, bg) + .05) / (min(fg, bg) + .05) >= 4.5
                distances.append(abs(bg - fg))
        assert distances[0] > distances[1] > distances[2]


def test_existing_qr_recolors_without_reencoding_or_retaining_url():
    gui = CORE_UI / 'icontroller_desktop'
    config = runpy.run_path(str(gui / 'gui_config.py'))
    tree = ast.parse((gui / 'widgets.py').read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'QRCodeView')
    cls.bases = []
    ns = dict(io=io, segno=Mock(), QPixmap=Mock(), palette=config['palette'], Qt=Mock(), tr=lambda zh, en: en)
    exec(compile(ast.Module(body=[cls], type_ignores=[]), 'qr_view', 'exec'), ns)
    view = object.__new__(ns['QRCodeView'])
    view._label = Mock()
    view._label.contentsRect.return_value.size.return_value = (245, 245)
    ns['QPixmap'].return_value.isNull.return_value = False
    url = 'https://example.invalid/'
    view.set_url(url)
    assert url not in vars(view).values()
    symbol = view._symbol
    for theme in ('dark', 'light'):
        config['set_theme'](theme)
        colors = config['palette']()
        view.apply_theme()
        assert symbol.save.call_args.kwargs == dict(kind='png', scale=8, border=4,
                                                    dark=colors['qr_fg'], light=colors['qr_bg'])
        assert view._pixmap.scaled.call_args.args[0] == (245, 245)
        assert view._symbol is symbol
    assert symbol.save.call_count == 3
    ns['segno'].make.assert_called_once_with(url)
    view.clear()
    assert view._symbol is None


def test_device_theme_roundtrip_refreshes_surfaces_and_layout():
    gui = CORE_UI / 'icontroller_desktop'
    config = runpy.run_path(str(gui / 'gui_config.py'))
    ns = _devices_namespace()
    ns.update(palette=config['palette'], QColor=str,
              QPalette=SimpleNamespace(Base='base', Window='window', AlternateBase='alternate'))
    page = Mock()
    for theme in ('light', 'dark', 'light'):
        config['set_theme'](theme)
        colors = config['palette']()
        css = config['build_stylesheet']()
        qr = css.split('QLabel#qrSurface {')[1].split('}')[0]
        assert f"border: 1px solid {colors['qr_border']}" in qr
        assert colors['qr_fg'] in qr and colors['qr_bg'] in qr
        if theme == 'light':
            assert colors['qr_border'] == colors['border']
            assert colors['qr_bg'] == '#ffffff'
            assert colors['window'] != colors['card'] == '#ffffff'
        else:
            assert colors['qr_border'] == colors['qr_fg']
            assert colors['qr_bg'] != '#ffffff'
        page._metrics = page._quick_fit = (13, 10)
        ns['apply_theme'](page)
        for view, key in ((page.table, 'log_bg'), (page.table.header(), 'window')):
            for surface in (view, view.viewport()):
                pal = surface.palette()
                for role in ('base', 'window', 'alternate'):
                    pal.setColor.assert_any_call(role, colors[key])
                surface.setPalette.assert_called_once_with(pal)
        page.qr.apply_theme.assert_called_once_with()
        assert page._metrics is page._quick_fit is None
        page._resize.start.assert_called_once_with(0)
        page.reset_mock()


def test_devices_page_unavailable_guidance_and_disabled_operations():
    for language, expected in (('zh', '倒计时: 60.00s'), ('en', 'Countdown: 60.00s')):
        namespace = _devices_namespace(language)
        page = _page(namespace, language)
        page._toggle()
        assert page.session is None
        assert page.toggle.enabled is False
        assert page.renew.enabled is False
        assert page.qr.action is None
        assert page.qr.clears == [False]
        assert page.countdown.text == expected
        page._tick(start=True)  # Even a forced start cannot bypass missing service.
        assert page.session is None and page.toggle.enabled is False
        assert page.countdown.text == expected
        assert page.qr.clears == [False]  # Repeated ticks stay lightweight.
        page.display_timer.start.assert_not_called()
        namespace['QMessageBox'].warning.assert_not_called()


def test_devices_page_grace_keeps_qr_then_swaps_without_clearing():
    namespace = _devices_namespace('zh')
    base = 'http://192.168.1.23:3030/'
    session = _FakeSession([('old-token', 0), ('old-token', 0), ('new-token', 60)])
    page = _page(namespace, 'zh', target=lambda: (session, '192.168.1.23:3030'))
    with patch.dict(sys.modules, _fake_main_page_modules()):
        page._toggle()
        assert page.qr.urls == [base + 'register#old-token']
        assert page.countdown.text == '更新中...'
        assert page.qr.clears == []
        page._tick()
        assert page.qr.urls == [base + 'register#old-token']
        assert page.countdown.text == '更新中...'
        page._tick()
        assert page.qr.urls == [base + 'register#old-token', base + 'register#new-token']
        assert page.countdown.text == '倒计时: 60.00s'
        assert page.qr.clears == []
        assert page.session is session and page.shown == 'new-token'
    assert session.reset_calls == [(True, '192.168.1.23:3030')]


def test_running_service_requires_start_before_refresh_and_after_stop():
    session = Registration()
    page = _page(_devices_namespace('zh'), target=lambda: (session, '192.168.1.23:3030'))
    with patch.dict(sys.modules, _fake_main_page_modules()):
        page._tick()
        assert page.toggle.enabled and not page.renew.enabled
        page._renew()
        assert session.token is None and not page.qr.urls
        page._toggle()
        assert page.toggle.text == '停止' and page.renew.enabled
        assert session.token is not None
        page._toggle()
        assert session.token is None and page._resume is None
        page._tick()
        assert page.toggle.text == '开始' and page.toggle.enabled and not page.renew.enabled
        assert page.countdown.text == '倒计时: 60.00s'


def test_devices_page_stop_and_refresh_revoke_immediately():
    namespace = _devices_namespace('en')
    base = 'http://192.168.1.23:3030/'
    session = _FakeSession([('fresh-token', 59)])
    page = _page(namespace, 'en', target=lambda: (session, '192.168.1.23:3030'))
    page.session, page.base, page.shown = session, base, 'old-token'
    page.qr.set_url(base + 'register#old-token')
    with patch.dict(sys.modules, _fake_main_page_modules()):
        page._renew()
        assert session.reset_calls[0] == (True, '192.168.1.23:3030')
        assert page.qr.urls[-1] == base + 'register#fresh-token'
        assert page.countdown.text == 'Countdown: 59.00s'
        assert page.toggle.text == 'STOP' and page.renew.text == 'REFRESH'
        page._toggle()  # Manual stop revokes immediately.
        assert session.reset_calls[-1] == ()
        assert page.session is None and page.shown is None
        assert page.qr.clears[-1] is True
        assert page.countdown.text == 'Countdown: 60.00s'
        page.display_timer.stop.assert_called_once_with()
        assert page.toggle.text == 'START' and page.renew.enabled is False


def test_display_frames_use_deadline_without_polling_or_regenerating_qr():
    ns = _devices_namespace()
    session = _FakeSession([('original', 60), ('new', 60)])
    target = Mock(return_value=(session, '192.168.1.23:3030'))
    page = _page(ns, target=target)
    with patch.dict(sys.modules, _fake_main_page_modules()):
        page._toggle()
        page.display_timer.start.assert_called_once_with()
        for now, expected in ((100.033, '59.97s'), (150.15, '09.85s'), (159.99, '00.01s')):
            ns['monotonic'].return_value = now
            page._display_countdown()
            assert page.countdown.text == 'Countdown: ' + expected
        ns['monotonic'].return_value = 160.0
        page._display_countdown()
        assert page.countdown.text == 'Updating…'
        page.display_timer.stop.assert_called_once_with()
        target.assert_called_once_with()
        assert session.tick_calls == len(page.qr.urls) == len(session.reset_calls) == 1
        assert page.shown == 'original'
        page.target = lambda: (None, '')
        page._tick()
        assert page.display_timer.stop.call_count == 2
        assert page.countdown.text == 'Countdown: 60.00s'


def test_registration_focus_restore_requires_same_live_target():
    for change in ('none', 'address', 'service', 'stop', 'manual'):
        session = _FakeSession([('first', 60), ('second', 60), ('third', 60)])
        page = _page(_devices_namespace(), target=lambda: (session, '192.168.1.23:3030'))
        active = True
        page.host_active = lambda: active
        with patch.dict(sys.modules, _fake_main_page_modules()):
            page._tick()
            page.qr.action()
            assert page.shown == 'first'
            page.qr.action()
            assert page.shown == 'second'
            if change == 'manual':
                page._toggle()
            active = False
            page.suspend_registration()
            page.display_timer.stop.assert_called_once_with()
            page._tick()
            assert page.qr.action is None and page.qr._pixmap.isNull()
            assert session.reset_calls[-1] == () and page.shown is None
            assert page.qr.away == (change != 'manual')
            if change == 'address':
                page.target = lambda: (session, '192.168.1.23:3031')
            elif change == 'service':
                page.target = lambda: (_FakeSession(), '192.168.1.23:3030')
            elif change == 'stop':
                page.target = lambda: (None, '')
            active = True
            page.isVisible = lambda: False
            page._tick()
            assert page.session is None
            page.isVisible = lambda: True
            page._tick()
            assert page.shown == ('third' if change == 'none' else None)
            assert page._resume is None


def test_quick_copy_and_layout_helpers_preserve_stable_space():
    zh, en = _devices_namespace('zh'), _devices_namespace('en')
    assert '请先启动服务' in zh['QUICK_QR_UNAVAILABLE'][0]
    assert 'Start service' in en['QUICK_QR_UNAVAILABLE'][1]
    for variants in (zh['QUICK_WARNING'], zh['QUICK_QR_UNAVAILABLE']):
        assert len(variants) == 2 and all(text.strip() for text in variants)
        assert all(text.count('\n') == 1 for text in variants)
    assert zh['_quick_status_text']() == '倒计时: 60.00s'
    assert zh['_quick_status_text'](42) == '倒计时: 42.00s'
    assert zh['_quick_status_text'](9.85) == '倒计时: 09.85s'
    assert zh['_quick_status_text'](0) == '更新中...'
    assert en['_quick_status_text'](0) == 'Updating…'
    assert zh['_quick_status_variants']() == ('倒计时: 60.00s', 'Countdown: 60.00s', *zh['QUICK_UPDATING'])
    assert zh['_quick_label_height']([12, 30, 18]) == 32
    assert zh['_quick_label_height']([]) == 2

    class Metrics:
        def __init__(self):
            self.height_calls = 0

        def boundingRect(self, rect, flags, text):
            self.height_calls += 1
            height = len(text) + 3 * text.count('\n')
            return SimpleNamespace(height=lambda: height)

    class FitLabel:
        setStyleSheet = Mock()
        def __init__(self):
            self.metrics = Metrics()
            self.fixed_height = None

        def ensurePolished(self):
            pass

        def fontMetrics(self):
            return self.metrics

        def setFixedHeight(self, height):
            self.fixed_height = height

    page = SimpleNamespace(
        quick=SimpleNamespace(width=lambda: 319, height=lambda: 646),
        _metrics=(13, 11), _quick_fit=None,
        quick_panel=Mock(), qr=Mock(),
        countdown=FitLabel(), warning=FitLabel(),
        toggle=Mock(), renew=Mock(),
    )
    zh['_fit_quick'](page)
    status_metrics = page.countdown.metrics
    warning_metrics = page.warning.metrics
    status_heights = [len(text) + 3 * text.count('\n') for text in zh['_quick_status_variants']()]
    warning_heights = [len(text) + 3 * text.count('\n') for text in zh['QUICK_WARNING']]
    assert page.countdown.fixed_height >= max(status_heights) + 6
    assert page.warning.fixed_height == max(warning_heights) + 6
    assert status_metrics.height_calls == len(zh['_quick_status_variants']())
    assert warning_metrics.height_calls == len(zh['QUICK_WARNING'])
    page.qr.setFixedSize.assert_called_once_with(247, 247)
    page.quick_panel.setContentsMargins.assert_called_once_with(12, 36 - 9, 12, 12)
    for button in (page.toggle, page.renew):
        button.setFixedSize.assert_called_once_with(247, page.countdown.fixed_height)
        assert 'font-weight: bold' in button.setStyleSheet.call_args.args[0]
    zh['_fit_quick'](page)
    assert warning_metrics.height_calls == 2
    page.quick.height = lambda: 520
    zh['_fit_quick'](page)
    side = page.qr.setFixedSize.call_args.args[0]
    assert 128 < side < 247
    assert page.quick_panel.setContentsMargins.call_args.args[1] + 9 == (319 - side) // 2
    page.quick.height = lambda: 400
    zh['_fit_quick'](page)
    side = page.qr.setFixedSize.call_args.args[0]
    assert side == 128
    top = page.quick_panel.setContentsMargins.call_args.args[1] + 9
    gap = page.quick_panel.setSpacing.call_args.args[0]
    assert top + side + 3 * page.countdown.fixed_height + 4 * gap + page.warning.fixed_height <= 400 - 27
    for button in (page.toggle, page.renew):
        button.setFixedSize.assert_called_with(side, page.countdown.fixed_height)


def _fake_main_page_modules():
    package = types.ModuleType('icontroller_desktop')
    package.__path__ = []
    module = types.ModuleType('icontroller_desktop.main_page')
    module.detect_local_ip = lambda: '192.168.1.23'
    package.main_page = module
    return {'icontroller_desktop': package, 'icontroller_desktop.main_page': module,
            'pyautogui': Mock(), 'pyperclip': Mock()}
