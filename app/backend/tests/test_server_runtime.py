# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Pure-Python tests for HostServerRuntime without Qt or real Hypercorn serving."""

import ast
import asyncio
from dataclasses import FrozenInstanceError
from pathlib import Path
import socket
import sys
import types
import unittest
from unittest.mock import Mock, patch


BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from HostCore.application.server_state import ServerState
from HostCore.server_runtime import HostServerRuntime


def stub(**values):
    return types.SimpleNamespace(**values)


def runtime_deps(serve, HttpServer=None):
    return {
        'hypercorn.config': stub(Config=type('Config', (), {})),
        'hypercorn.asyncio': stub(serve=serve),
        'HostCore.http_server': stub(HttpServer=HttpServer or (lambda path: stub())),
        'HostCore.utils.pyinstaller_context': stub(PyInstallerContext=lambda: stub(frontend_resource_path=lambda: '.')),
    }


def runtime_harness(serve, HttpServer=None):
    observed, logs = [], []
    runtime = HostServerRuntime(log=logs.append, state_changed=observed.append)
    return runtime, runtime_deps(serve, HttpServer), observed, logs


def free_port():
    probe = socket.socket()
    probe.bind(('127.0.0.1', 0))
    port = probe.getsockname()[1]
    probe.close()
    return port


class RuntimeIsolationTests(unittest.TestCase):
    def test_runtime_module_top_level_imports_are_lightweight(self):
        tree = ast.parse((BACKEND / 'HostCore/server_runtime.py').read_text(encoding='utf-8'))
        imports = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module)
        self.assertTrue(imports <= {'asyncio', 'socket', 'threading', 'HostCore.application.server_state',
                                    'HostCore.application.validation'}, imports)

    def test_default_callbacks_are_noops_and_state_starts_stopped(self):
        runtime = HostServerRuntime()
        self.assertEqual(runtime.state(), ServerState())
        self.assertEqual(runtime.registration_target(), (None, ''))


class RuntimeLifecycleTests(unittest.TestCase):
    def test_queued_start_can_be_cancelled_before_native_setup(self):
        serve = Mock()
        runtime, deps, observed, logs = runtime_harness(serve)
        request = runtime.prepare_start()
        runtime.stop()
        with patch.dict(sys.modules, deps):
            runtime.start('127.0.0.1', 3030, request)
        serve.assert_not_called()
        self.assertEqual([state.phase for state in observed], ['starting', 'stopped'])
        self.assertEqual(runtime.state().phase, 'stopped')
        self.assertEqual(runtime.state().request_id, request)
        self.assertEqual(logs, ['[ok] server stopped; event loop closed.\n'])

    def test_bind_failure_never_publishes_running_and_state_is_immutable(self):
        async def fail(*args, **kwargs):
            raise OSError('address in use')
        runtime, deps, observed, logs = runtime_harness(fail)
        with patch.dict(sys.modules, deps):
            runtime.start('127.0.0.1', 3030)
        self.assertFalse(any(state.running for state in observed))
        self.assertEqual([state.phase for state in observed], ['starting', 'stopped'])
        self.assertIn('address in use', observed[-1].error)
        self.assertIsNone(runtime._loop)
        starting = observed[0]
        self.assertEqual((starting.url, starting.bind, starting.running, starting.phase,
                          starting.error, starting.request_id),
                         ('http://127.0.0.1:3030', '127.0.0.1:3030', False, 'starting', '', 1))
        with self.assertRaises(FrozenInstanceError):
            starting.running = True
        self.assertEqual(logs, [
            '[ok] web server is starting on [127.0.0.1:3030] ...\n',
            '[error] failed to start server on [127.0.0.1:3030]: address in use\n',
            '[ok] server stopped; event loop closed.\n',
        ])

    def test_actual_listener_is_ready_before_running_and_loop_closes_before_stopped(self):
        port = free_port()
        holder = {}
        async def serve(app, config, shutdown_trigger):
            server = await asyncio.start_server(lambda r, w: w.close(), '127.0.0.1', port)
            holder['server'] = server
            await asyncio.sleep(0)
            holder['runtime'].stop()
            await shutdown_trigger()
        observed, logs = [], []
        def state_changed(state):
            if state.running:
                self.assertTrue(holder['server'].is_serving())
                self.assertEqual(state.url, f'http://127.0.0.1:{port}')
                self.assertNotIn('#', state.url)
            if state.phase == 'stopped':
                self.assertIsNone(runtime._loop)
            observed.append(state)
        runtime = HostServerRuntime(log=logs.append, state_changed=state_changed)
        holder['runtime'] = runtime
        with patch.dict(sys.modules, runtime_deps(serve)):
            runtime.start('127.0.0.1', port)
        self.assertEqual([state.phase for state in observed], ['starting', 'running', 'stopped'])
        self.assertIn(f'[ok] listener ready on [127.0.0.1:{port}]\n', logs)
        self.assertIn('[info] stopping server...\n', logs)
        self.assertIn('[ok] server stopped; event loop closed.\n', logs)

    def test_failure_immediately_after_bind_is_not_announced_as_startup_success(self):
        port = free_port()
        async def serve(*args, **kwargs):
            await asyncio.start_server(lambda r, w: w.close(), '127.0.0.1', port)
            raise RuntimeError('startup failed immediately after socket creation')
        runtime, deps, observed, _ = runtime_harness(serve)
        with patch.dict(sys.modules, deps):
            runtime.start('127.0.0.1', port)
        self.assertFalse(any(state.running for state in observed))
        self.assertIn('startup failed', observed[-1].error)
        self.assertEqual(runtime.state().phase, 'stopped')

    def test_actual_occupied_port_never_reports_running(self):
        occupied = socket.socket()
        occupied.bind(('127.0.0.1', 0))
        occupied.listen(1)
        port = occupied.getsockname()[1]
        async def serve(*args, **kwargs):
            await asyncio.start_server(lambda r, w: w.close(), '127.0.0.1', port)
        runtime, deps, observed, _ = runtime_harness(serve)
        try:
            with patch.dict(sys.modules, deps):
                runtime.start('127.0.0.1', port)
        finally:
            occupied.close()
        self.assertFalse(any(state.running for state in observed))
        self.assertTrue(observed[-1].error)

    def test_same_port_wrong_address_never_publishes_running(self):
        port = free_port()
        async def serve(*args, **kwargs):
            await asyncio.start_server(lambda r, w: w.close(), '127.0.0.1', port)
        runtime, deps, observed, _ = runtime_harness(serve)
        with patch.dict(sys.modules, deps):
            runtime.start('0.0.0.0', port)
        self.assertFalse(any(state.running for state in observed))
        self.assertIn('does not match', observed[-1].error)

    def test_lifespan_background_listener_is_not_the_hypercorn_serve_owner(self):
        port = free_port()
        holder = {}
        async def serve(*args, **kwargs):
            created, release = asyncio.Event(), asyncio.Event()
            async def lifespan_listener():
                await asyncio.start_server(lambda r, w: w.close(), '127.0.0.1', port)
                created.set()
                await release.wait()
            task = asyncio.create_task(lifespan_listener())
            await created.wait()
            await asyncio.sleep(0)
            holder['runtime'].stop()
            release.set()
            await task
        runtime, deps, observed, _ = runtime_harness(serve)
        holder['runtime'] = runtime
        with patch.dict(sys.modules, deps):
            runtime.start('127.0.0.1', port)
        self.assertFalse(any(state.running for state in observed))
        self.assertEqual([state.phase for state in observed], ['starting', 'stopped'])

    def test_listener_address_helpers_check_family_address_port_and_port_range(self):
        socket_stub = lambda host, port, family=socket.AF_INET: stub(family=family, getsockname=lambda: (host, port))
        server = lambda *socks: stub(is_serving=lambda: True, sockets=socks)
        self.assertTrue(HostServerRuntime._listener_matches(server(socket_stub('0.0.0.0', 3030)), {'0.0.0.0'}, 3030))
        self.assertFalse(HostServerRuntime._listener_matches(server(socket_stub('127.0.0.1', 3030)), {'0.0.0.0'}, 3030))
        self.assertFalse(HostServerRuntime._listener_matches(server(socket_stub('127.0.0.2', 3030)), {'127.0.0.1'}, 3030))
        self.assertFalse(HostServerRuntime._listener_matches(server(socket_stub('127.0.0.1', 4040)), {'127.0.0.1'}, 3030))
        self.assertFalse(HostServerRuntime._listener_matches(server(socket_stub('::1', 3030, socket.AF_INET6)), {'127.0.0.1'}, 3030))
        self.assertIn('127.0.0.1', HostServerRuntime._listener_addresses('localhost', 3030))
        self.assertEqual(HostServerRuntime._listener_addresses('0.0.0.0', 3030), frozenset({'0.0.0.0'}))
        for port in (0, 65535, '3030'):
            with self.assertRaises(ValueError):
                HostServerRuntime._listener_addresses('127.0.0.1', port)

    def test_close_failure_publishes_failed_and_blocks_later_starts(self):
        async def serve(*args, **kwargs):
            raise OSError('startup failed')
        runtime, deps, observed, logs = runtime_harness(serve)
        loop = asyncio.new_event_loop()
        close = loop.close
        loop.close = Mock(side_effect=RuntimeError('close rejected'))
        try:
            with patch.dict(sys.modules, deps), patch('asyncio.new_event_loop', return_value=loop):
                runtime.start('127.0.0.1', 3030)
            self.assertEqual(runtime.state().phase, 'failed')
            self.assertIn('application restart required', runtime.state().error)
            self.assertEqual(observed[-1].phase, 'failed')
            self.assertTrue(any('event loop close failed' in text for text in logs))
            self.assertNotIn('[ok] server stopped; event loop closed.\n', logs)
            observed_count = len(observed)
            runtime.start('127.0.0.1', 3030)
            self.assertEqual(len(observed), observed_count)
            self.assertEqual(logs[-1], '[info] server worker is busy or requires application restart.\n')
        finally:
            close()

    def test_registration_target_is_active_only_while_running_and_cleared_on_stop(self):
        port = free_port()
        registration = stub(reset=Mock())
        app = stub(registration=registration)
        holder, seen = {}, []
        async def serve(app_arg, config, shutdown_trigger):
            seen.append(app_arg)
            server = await asyncio.start_server(lambda r, w: w.close(), '127.0.0.1', port)
            holder['server'] = server
            await asyncio.sleep(0)
            holder['target'] = holder['runtime'].registration_target()
            holder['runtime'].stop()
            self.assertEqual(holder['runtime'].registration_target(), (None, ''))
            await shutdown_trigger()
        runtime, deps, observed, _ = runtime_harness(serve, HttpServer=lambda path: app)
        holder['runtime'] = runtime
        with patch.dict(sys.modules, deps):
            runtime.start('127.0.0.1', port)
        self.assertEqual(seen, [app])
        self.assertEqual(holder['target'], (registration, f'127.0.0.1:{port}'))
        registration.reset.assert_called()
        self.assertIsNone(runtime.registration)
        self.assertEqual(runtime.registration_target(), (None, ''))
        self.assertEqual([state.phase for state in observed], ['starting', 'running', 'stopped'])

    def test_stop_requests_shutdown_through_loop_callback_and_tolerates_closed_loop(self):
        logs = []
        runtime = HostServerRuntime(log=logs.append)
        event = stub(set=Mock())
        loop = stub(call_soon_threadsafe=Mock())
        runtime._loop, runtime._shutdown_event = loop, event
        runtime.stop()
        loop.call_soon_threadsafe.assert_called_once_with(event.set)
        closed = stub(call_soon_threadsafe=Mock(side_effect=RuntimeError('loop closed')))
        runtime._loop, runtime._shutdown_event = closed, event
        runtime.stop()
        self.assertEqual(logs, ['[info] stopping server...\n', '[info] stopping server...\n'])


if __name__ == '__main__':
    unittest.main()
