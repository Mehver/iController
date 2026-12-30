# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Pure-Python tests for the shared application layer without Qt or real native modules."""

import ast
from dataclasses import FrozenInstanceError
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch


BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from HostCore.application import ServerState as PackageServerState
from HostCore.application import ServiceApply as PackageServiceApply
from HostCore.application.server_state import ServerState
from HostCore.application.service_apply import ServiceApply


ALLOWED_ABSOLUTE_IMPORTS = {'dataclasses'}
ALLOWED_RELATIVE_IMPORTS = {'server_state', 'service_apply'}


def stub(**values):
    return types.SimpleNamespace(**values)


def module_imports(relative):
    tree = ast.parse((BACKEND / relative).read_text(encoding='utf-8'))
    absolute, relative_imports = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            absolute.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 1:
                relative_imports.add(node.module or '')
            elif node.level > 1 or node.module:
                absolute.add('.' * node.level + (node.module or ''))
    return absolute, relative_imports


def top_level_import_sources(relative):
    tree = ast.parse((BACKEND / relative).read_text(encoding='utf-8'))
    sources = {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                sources[alias.asname or alias.name] = node.module
    return sources, tree


class SharedModuleTests(unittest.TestCase):
    def test_application_modules_only_use_dataclasses_or_package_relative_imports(self):
        for relative in ('HostCore/application/__init__.py',
                         'HostCore/application/service_apply.py',
                         'HostCore/application/server_state.py'):
            absolute, relative_imports = module_imports(relative)
            self.assertTrue(absolute <= ALLOWED_ABSOLUTE_IMPORTS, (relative, absolute))
            self.assertTrue(relative_imports <= ALLOWED_RELATIVE_IMPORTS, (relative, relative_imports))

    def test_package_reexports_are_the_canonical_module_objects(self):
        self.assertIs(PackageServiceApply, ServiceApply)
        self.assertIs(PackageServerState, ServerState)

    def test_legacy_config_apply_path_only_reexports_service_apply(self):
        module = types.ModuleType('legacy_config_apply_test')
        source = (BACKEND / 'HostDesktopGUI/config_apply.py').read_text(encoding='utf-8')
        exec(compile(source, 'HostDesktopGUI/config_apply.py', 'exec'), module.__dict__)
        self.assertIs(module.ServiceApply, ServiceApply)
        tree = ast.parse(source)
        self.assertEqual([node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)], [])

    def test_worker_uses_shared_server_state_without_duplicating_definition(self):
        sources, tree = top_level_import_sources('HostDesktopGUI/worker.py')
        self.assertEqual(sources.get('ServerState'), 'HostCore.application.server_state')
        classes = [node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
        self.assertIn('ServerWorker', classes)
        self.assertNotIn('ServerState', classes)

    def test_worker_server_state_identity_matches_shared_state_without_real_qt(self):
        qt_core = types.ModuleType('PySide6.QtCore')
        qt_core.QObject = type('QObject', (), {})
        qt_core.Signal = lambda *args: types.SimpleNamespace()
        qt_core.Slot = lambda *args, **kwargs: (lambda fn: fn)
        qt = types.ModuleType('PySide6')
        qt.QtCore = qt_core
        module = types.ModuleType('worker_state_identity_test')
        source = (BACKEND / 'HostDesktopGUI/worker.py').read_text(encoding='utf-8')
        with patch.dict(sys.modules, {'PySide6': qt, 'PySide6.QtCore': qt_core}):
            exec(compile(source, 'HostDesktopGUI/worker.py', 'exec'), module.__dict__)
        self.assertIs(module.ServerState, ServerState)

    def test_gui_uses_host_core_imports_for_shared_state_and_service_apply(self):
        window_sources, _ = top_level_import_sources('HostDesktopGUI/main_window.py')
        self.assertEqual(window_sources.get('ServerState'), 'HostCore.application.server_state')
        self.assertEqual(window_sources.get('ServiceApply'), 'HostCore.application.service_apply')
        self.assertNotIn('HostDesktopGUI.config_apply', window_sources.values())
        panel_sources, _ = top_level_import_sources('HostDesktopGUI/main_page.py')
        self.assertEqual(panel_sources.get('ServerState'), 'HostCore.application.server_state')
        self.assertNotIn('HostDesktopGUI.worker', panel_sources.values())


class ServerStateTests(unittest.TestCase):
    def test_defaults_are_stable(self):
        state = ServerState()
        self.assertEqual((state.url, state.bind, state.running, state.phase, state.error, state.request_id),
                         ('', '', False, 'stopped', '', 0))

    def test_state_is_frozen_and_preserves_field_semantics(self):
        state = ServerState(url='http://0.0.0.0:3030', bind='0.0.0.0:3030', running=True,
                            phase='running', error='', request_id=4)
        self.assertEqual((state.url, state.bind, state.running, state.phase, state.error, state.request_id),
                         ('http://0.0.0.0:3030', '0.0.0.0:3030', True, 'running', '', 4))
        with self.assertRaises(FrozenInstanceError):
            state.running = False
        with self.assertRaises(FrozenInstanceError):
            state.phase = 'stopped'


class ServiceApplyContractTests(unittest.TestCase):
    A = ('127.0.0.1', 3030)
    B = ('0.0.0.0', 4040)
    C = ('localhost', 5050)

    def setUp(self):
        self.started, self.results, self.logs, self.stops = [], [], [], []
        def start(host, port):
            self.started.append((host, port))
            return len(self.started)
        self.service = ServiceApply(start, lambda: self.stops.append(True),
                                    lambda *args: self.results.append(args), self.logs.append)

    def state(self, phase, error='', request_id=None):
        request_id = self.service.request_id if request_id is None else request_id
        self.service.on_state(stub(phase=phase, running=phase == 'running', error=error, request_id=request_id))

    def test_stopped_save_never_starts_and_has_no_logs(self):
        self.service.apply(self.A, self.B, 9)
        self.assertEqual(self.started, [])
        self.assertEqual(self.results, [(9, None)])
        self.assertEqual(self.logs, [])

    def test_stale_request_id_is_ignored(self):
        self.service.manual_start(*self.A)
        self.service.apply(self.A, self.B, 1)
        self.state('stopped', request_id=99)
        self.assertEqual(self.service.phase, 'stopping')
        self.assertEqual(self.results, [])
        self.state('stopped')
        self.assertEqual(self.started, [self.A, self.B])
        self.assertEqual(self.service.request_id, 2)

    def test_logs_and_restored_result_format_match_contract(self):
        self.service.manual_start(*self.A)
        self.assertEqual(self.started, [self.A])
        self.assertEqual(self.logs, ['[info] starting listener on 127.0.0.1:3030\n'])
        self.state('running')
        self.service.apply(self.A, self.B, 10)
        self.assertEqual(self.logs[-2:], [
            '[info] listener configuration changed to 0.0.0.0:4040; clients may disconnect; follow listener logs and QR\n',
            '[info] stopping listener...\n',
        ])
        self.assertEqual(len(self.stops), 1)
        self.state('stopped')
        self.assertEqual(self.started[-1], self.B)
        self.state('stopped', 'port occupied')
        self.assertEqual(self.logs[-2:], [
            '[warn] new listener failed; restoring the old listener once\n',
            '[info] starting listener on 127.0.0.1:3030\n',
        ])
        self.assertEqual(self.started[-1], self.A)
        self.state('running')
        detail = ('Failed to listen on 0.0.0.0:4040: port occupied; old service restored on '
                  '127.0.0.1:3030; new configuration remains saved')
        self.assertEqual(self.results[-1], (10, detail))
        self.assertEqual(self.logs[-1], f'[warn] {detail}\n')
        self.assertEqual(self.service.degraded, (self.B, detail))

    def test_failed_restore_stops_and_explicit_retry_launches_again(self):
        self.service.manual_start(*self.A)
        self.state('running')
        self.service.apply(self.A, self.B, 11)
        self.state('stopped')
        self.state('stopped', 'new bind failed')
        self.state('stopped', 'old bind failed')
        detail = ('Failed to listen on 0.0.0.0:4040: new bind failed; '
                  'old service recovery also failed: old bind failed; service stopped')
        self.assertEqual(self.results[-1], (11, detail))
        self.assertEqual(self.logs[-1], f'[error] configuration retained, but service application failed: {detail}\n')
        self.assertFalse(self.service.wanted)
        self.assertIsNone(self.service.restart)
        self.assertEqual(self.service.degraded, (self.B, detail))
        self.service.apply(self.A, self.B, 12)
        self.assertEqual(self.started[-1], self.B)
        self.assertIsNone(self.service.degraded)

    def test_failed_phase_returns_restart_dict_and_blocks_future_starts(self):
        self.service.manual_start(*self.A)
        self.state('running')
        self.service.apply(self.A, self.B, 21)
        self.state('failed', 'event loop close failed')
        result = self.results[-1]
        self.assertEqual(result[0], 21)
        self.assertEqual(result[1], {'message': 'event loop close failed', 'restart': True})
        self.assertEqual(self.logs[-1],
                         '[error] configuration retained, but service application failed: event loop close failed\n')
        self.assertEqual(self.service.degraded, (self.B, result[1]))
        self.service.apply(self.B, self.C, 22)
        self.assertEqual(self.results[-1], (22, {
            'message': 'Service worker could not close its event loop; application restart required.',
            'restart': True,
        }))
        self.assertEqual(self.started, [self.A])


if __name__ == '__main__':
    unittest.main()
