# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
import ast
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from HostCore.devices import DeviceHistory, matches, mark_device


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
    path = Path(__file__).parents[1] / 'HostDesktopGUI/devices_page.py'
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
    settings.blacklist_edit.toPlainText.return_value = ''
    settings.host_edit.setText('unsaved')
    scope['mark'](page, '10.0.0.2', False)
    config.save.assert_called_once_with()
    settings.whitelist_edit.setPlainText.assert_called_once_with('10.0.0.2')
    settings.host_edit.setText.assert_called_once_with('unsaved')
    settings.save.assert_not_called()
    page.refresh.assert_called_once()
