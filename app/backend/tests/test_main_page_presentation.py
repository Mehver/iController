# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import subprocess
import sys
from pathlib import Path


def test_presentation_without_site_packages():
    backend = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, '-E', '-B', '-S', '-c', '''
from HostPresentation.main_page import resolve_host, MODE_CUSTOM
assert resolve_host(MODE_CUSTOM, '', None, ' 192.168.1.23 ') == '192.168.1.23'
'''], cwd=backend, check=True)


def test_host_sources_and_errors():
    from HostPresentation.main_page import resolve_host, host_hint

    assert resolve_host('config', ' 0.0.0.0 ', None, '') == '0.0.0.0'
    assert resolve_host('config', 'invalid', None, '') is None
    assert resolve_host('detected', '', None, '') is None
    assert resolve_host('broadcast', '', None, '') == '0.0.0.0'
    assert resolve_host('custom', '', None, '224.0.0.1') is None
    assert host_hint('detected', None)[1] == 'Failed to detect the local LAN IP.'
    assert host_hint('custom', '192.168.1.23')[0] == '将绑定：192.168.1.23'


def test_listener_and_power_decisions():
    from HostCore.application.server_state import ServerState
    from HostPresentation.main_page import parameters_dirty, power_action, power_enabled

    running = ServerState(running=True, phase='running', bind='0.0.0.0:3030')
    assert not parameters_dirty(running, None)
    assert not parameters_dirty(running, ('0.0.0.0', 3030))
    assert parameters_dirty(running, ('0.0.0.0', 4040))
    assert power_enabled(running, busy=False, kind='', auto_cancel=False, valid=False)
    assert not power_enabled(ServerState(phase='failed'), busy=False, kind='', auto_cancel=False, valid=True)
    assert power_action(False, True, 'starting', False) == 'stop'
    assert power_action(True, True, 'stopping', True) == 'stop'
    assert power_action(True, True, 'stopping', False) is None
