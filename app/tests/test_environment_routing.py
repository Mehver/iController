# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Real routing/resource/bootstrap tests; no third-party runtime dependencies."""

import ast
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import Mock, patch


from ._paths import APP, BUILD_DESKTOP, CORE, CORE_UI, source_path

from icontroller_core.environment.context import EnvContext, detect_environment
from icontroller_core.environment.bootstrap import build_environment_router
from icontroller_core.environment.resources import ResourceResolver, ResourceUnavailableError
from icontroller_core.environment.router import (
    EnvironmentRouter, FallbackProvider, FeatureInitializationError, FeatureNotSupported,
    RegistrationError, UnsupportedFeature,
)
from icontroller_core.utils.pyinstaller_context import PyInstallerContext


def context(os_name='Windows', host='cli', packaging='source'):
    return EnvContext(os_name, host, packaging)


def unsupported(*, context):
    return UnsupportedFeature('test', context)


class RouterTests(unittest.TestCase):
    def test_fallback_is_mandatory_and_unknown_feature_is_an_error(self):
        router = EnvironmentRouter(context())
        with self.assertRaises(RegistrationError):
            router.register('volume')
        for fallback in (None, 42):
            with self.subTest(fallback=fallback), self.assertRaises(RegistrationError):
                router.register('volume', fallback=fallback)
        with self.assertRaises(RegistrationError):
            router.bind('volume', unsupported, os_name='Windows')
        router.freeze()
        with self.assertRaises(RegistrationError):
            router.resolve('volume')

    def test_unknown_environment_returns_explicit_safe_fallback(self):
        router = EnvironmentRouter(context('UnknownOS'))
        native = Mock()
        router.register('test', fallback=unsupported)
        router.bind('test', native, os_name='Windows')
        result = router.freeze().resolve('test')
        self.assertIsInstance(result, FallbackProvider)
        self.assertEqual(result.status, 'unsupported')
        self.assertIn('UnknownOS', result.reason)
        with self.assertRaisesRegex(FeatureNotSupported, 'UnknownOS'):
            result.require_supported()
        native.assert_not_called()

    def test_selectors_all_match_and_highest_priority_wins(self):
        router = EnvironmentRouter(context(host='qt_gui', packaging='pyinstaller'))
        fallback = Mock(side_effect=unsupported)
        os_factory, gui_factory, bundled = [Mock(return_value=object()) for _ in range(3)]
        router.register('test', fallback=fallback)
        router.bind('test', os_factory, os_name='Windows', priority=10)
        router.bind('test', gui_factory, os_name='Windows', host='qt_gui', priority=20)
        router.bind('test', bundled, os_name='Windows', host='qt_gui',
                    packaging='pyinstaller', priority=30)
        router.freeze().resolve('test')
        bundled.assert_called_once_with(context=router.context)
        for factory in (fallback, os_factory, gui_factory):
            factory.assert_not_called()

    def test_nonmatching_host_and_packaging_use_fallback(self):
        router = EnvironmentRouter(context())
        native = Mock()
        router.register('test', fallback=unsupported)
        router.bind('test', native, os_name='Windows', host='qt_gui')
        router.bind('test', native, packaging='pyinstaller')
        self.assertIsInstance(router.freeze().resolve('test'), UnsupportedFeature)
        native.assert_not_called()

    def test_duplicate_feature_and_selector_are_rejected(self):
        router = EnvironmentRouter(context())
        router.register('test', fallback=unsupported)
        with self.assertRaises(RegistrationError):
            router.register('test', fallback=unsupported)
        router.bind('test', unsupported, os_name='Windows')
        with self.assertRaises(RegistrationError):
            router.bind('test', unsupported, os_name='Windows', priority=99)

    def test_ambiguity_is_rejected_at_freeze_without_running_factories(self):
        router = EnvironmentRouter(context())
        factory = Mock(side_effect=unsupported)
        router.register('test', fallback=factory)
        router.bind('test', factory, os_name='Windows', priority=10)
        router.bind('test', factory, host='cli', priority=10)
        with self.assertRaisesRegex(RegistrationError, 'Ambiguous'):
            router.freeze()
        factory.assert_not_called()

    def test_invalid_binding_configuration_is_rejected(self):
        for arguments in ({}, {'host': 'gui'}, {'packaging': 'wheel'},
                          {'os_name': ''}, {'os_name': 'Windows', 'priority': True}):
            with self.subTest(arguments=arguments):
                router = EnvironmentRouter(context()).register('test', fallback=unsupported)
                with self.assertRaises(RegistrationError):
                    router.bind('test', unsupported, **arguments)

    def test_factory_is_lazy_fresh_and_runs_on_resolving_thread(self):
        class Provider(FallbackProvider):
            pass
        import threading
        threads = []
        def factory(*, context):
            threads.append(threading.get_ident())
            return Provider()
        factory = Mock(side_effect=factory)
        router = EnvironmentRouter(context()).register('test', fallback=factory)
        router.freeze()
        factory.assert_not_called()
        with ThreadPoolExecutor(max_workers=1) as pool:
            providers = list(pool.map(lambda _: router.resolve('test'), range(3)))
        self.assertEqual(len({id(provider) for provider in providers}), 3)
        self.assertEqual(len(set(threads)), 1)
        self.assertNotEqual(threads[0], threading.get_ident())

    def test_ordinary_fallback_result_is_rejected_only_at_resolve(self):
        ordinary = object()
        factory = Mock(return_value=ordinary)
        router = EnvironmentRouter(context('UnknownOS')).register('test', fallback=factory)
        router.bind('test', Mock(), os_name='Windows')
        factory.assert_not_called()
        router.freeze()
        factory.assert_not_called()
        with self.assertRaises(FeatureInitializationError) as caught:
            router.resolve('test')
        factory.assert_called_once_with(context=router.context)
        self.assertIsInstance(caught.exception.__cause__, TypeError)
        self.assertIn('FallbackProvider', caught.exception.reason)

    def test_explicit_simulated_fallback_is_allowed(self):
        class SimulatedVolume(FallbackProvider):
            status = 'simulated'

            def get(self):
                return 42

        factory = Mock(side_effect=lambda **kwargs: SimulatedVolume())
        router = EnvironmentRouter(context()).register('volume', fallback=factory).freeze()
        factory.assert_not_called()
        provider = router.resolve('volume')
        self.assertEqual(provider.status, 'simulated')
        self.assertEqual(provider.get(), 42)

    def test_matching_binding_is_not_subject_to_fallback_result_contract(self):
        ordinary = object()
        factory = Mock(return_value=ordinary)
        # Deliberately reuse the callable: selection kind, not factory identity,
        # determines whether the fallback result contract applies.
        router = EnvironmentRouter(context()).register('test', fallback=factory)
        router.bind('test', factory, host='cli')
        self.assertIs(router.freeze().resolve('test'), ordinary)

    def test_fallback_factory_failure_preserves_cause_without_cascade(self):
        cause = OSError('fallback initialization failed')
        fallback = Mock(side_effect=cause)
        unmatched = Mock()
        router = EnvironmentRouter(context('UnknownOS')).register('test', fallback=fallback)
        router.bind('test', unmatched, os_name='Windows')
        router.freeze()
        fallback.assert_not_called()
        for _ in range(2):
            with self.assertRaises(FeatureInitializationError) as caught:
                router.resolve('test')
            self.assertIs(caught.exception.__cause__, cause)
            self.assertIs(caught.exception.cause, cause)
            self.assertEqual(caught.exception.reason, str(cause))
        self.assertEqual(fallback.call_count, 2)
        unmatched.assert_not_called()

    def test_factory_failure_preserves_cause_and_never_cascades(self):
        fallback, lower = Mock(side_effect=unsupported), Mock()
        failure = OSError('device temporarily unavailable')
        selected = Mock(side_effect=failure)
        router = EnvironmentRouter(context()).register('test', fallback=fallback)
        router.bind('test', lower, os_name='Windows', priority=10)
        router.bind('test', selected, host='cli', priority=20)
        router.freeze()
        for _ in range(2):
            with self.assertRaises(FeatureInitializationError) as caught:
                router.resolve('test')
            self.assertEqual(caught.exception.feature, 'test')
            self.assertEqual(caught.exception.reason, str(failure))
            self.assertIs(caught.exception.cause, failure)
            self.assertIs(caught.exception.__cause__, failure)
        self.assertEqual(selected.call_count, 2)  # Failure is not cached as unsupported.
        fallback.assert_not_called()
        lower.assert_not_called()

    def test_operation_failure_propagates_without_router_fallback(self):
        fallback = Mock(side_effect=unsupported)
        provider = Mock()
        failure = RuntimeError('operation failed')
        provider.set.side_effect = failure
        router = EnvironmentRouter(context()).register('test', fallback=fallback)
        router.bind('test', lambda **kwargs: provider, host='cli')
        with self.assertRaises(RuntimeError) as caught:
            router.freeze().resolve('test').set(42)
        self.assertIs(caught.exception, failure)
        fallback.assert_not_called()

    def test_none_is_not_an_implicit_unsupported_provider(self):
        router = EnvironmentRouter(context()).register('test', fallback=lambda **kwargs: None).freeze()
        with self.assertRaises(FeatureInitializationError) as caught:
            router.resolve('test')
        self.assertIsInstance(caught.exception.__cause__, TypeError)

    def test_freeze_is_required_idempotent_and_prevents_mutation(self):
        router = EnvironmentRouter(context()).register('test', fallback=unsupported)
        with self.assertRaises(RegistrationError):
            router.resolve('test')
        self.assertIs(router.freeze().freeze(), router)
        with self.assertRaises(RegistrationError):
            router.register('other', fallback=unsupported)
        with self.assertRaises(RegistrationError):
            router.bind('test', unsupported, host='cli')


class ContextAndResourcesTests(unittest.TestCase):
    def test_context_is_frozen_and_validated(self):
        facts = context()
        with self.assertRaises(FrozenInstanceError):
            facts.host = 'qt_gui'
        for arguments in (('', 'cli', 'source'), ('Windows', 'gui', 'source'),
                          ('Windows', 'cli', 'wheel')):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                EnvContext(*arguments)

    def test_source_uses_explicit_host_and_ignores_frozen_marker(self):
        with patch.object(sys, 'frozen', False, create=True), \
                patch.object(sys, '_icontroller_host', 'qt_gui', create=True), \
                patch('icontroller_core.environment.context.platform.system', return_value='Darwin'):
            self.assertEqual(detect_environment(), context('Darwin'))
            self.assertEqual(detect_environment(host='qt_gui'), context('Darwin', 'qt_gui'))

    def test_frozen_marker_and_unmarked_policy(self):
        with patch.object(sys, 'frozen', True, create=True), \
                patch('icontroller_core.environment.context.platform.system', return_value='Windows'):
            for mode in ('cli', 'qt_gui'):
                with patch.object(sys, '_icontroller_host', mode, create=True):
                    self.assertEqual(detect_environment(), context(host=mode, packaging='pyinstaller'))
            with patch.object(sys, '_icontroller_host', 'invalid', create=True):
                with self.assertRaises(ValueError):
                    detect_environment()
                self.assertEqual(detect_environment(host='cli').host, 'cli')
            with patch.dict(sys.__dict__):
                sys.__dict__.pop('_icontroller_host', None)
                self.assertEqual(detect_environment().host, 'cli')

    def test_source_path_is_module_relative_not_cwd(self):
        expected = APP / 'frontend' / 'build'
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                resolver = build_environment_router(context('UnknownOS')).resolve('resources')
                self.assertEqual(resolver.frontend_root(validate=False), expected)
            finally:
                os.chdir(previous)

    def test_frozen_path_validation_and_facade(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frontend = root / 'app' / 'frontend' / 'build'
            frontend.mkdir(parents=True)
            facts = context(host='qt_gui', packaging='pyinstaller')
            resolver = ResourceResolver(context=facts, bundle_root=root)
            with self.assertRaisesRegex(ResourceUnavailableError, 'index.html'):
                resolver.frontend_root()
            (frontend / 'index.html').write_text('<html></html>', encoding='utf-8')
            previous = Path.cwd()
            try:
                os.chdir(root.parent)
                with patch.object(sys, '_MEIPASS', str(root), create=True):
                    facade = PyInstallerContext(router=build_environment_router(facts))
                    self.assertTrue(facade.check_build())
                    self.assertTrue(facade.is_gui())
                    self.assertEqual(facade.mode, 'gui')
                    self.assertFalse(facade.is_cli())
                    self.assertEqual(facade.frontend_resource_path(), str(frontend))
            finally:
                os.chdir(previous)

    def test_invalid_bundle_root_fails_clearly_not_as_unsupported(self):
        facts = context(packaging='pyinstaller')
        with self.assertRaises(ResourceUnavailableError):
            ResourceResolver(context=facts, bundle_root='relative')
        with patch.dict(sys.__dict__):
            sys.__dict__.pop('_MEIPASS', None)
            with self.assertRaises(FeatureInitializationError) as caught:
                build_environment_router(facts).resolve('resources')
        self.assertIsInstance(caught.exception.__cause__, ResourceUnavailableError)

    def test_preview_resource_facade_is_explicitly_unsupported(self):
        router = build_environment_router(context(host='preview'))
        with self.assertRaises(FeatureNotSupported):
            PyInstallerContext(router=router).frontend_resource_path()


class IsolatedIntegrationTests(unittest.TestCase):
    def child(self, source):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        env.pop('PYTHONPATH', None)
        source = f'import sys\nsys.path.insert(0, {str(CORE)!r})\n' + textwrap.dedent(source)
        result = subprocess.run([sys.executable, '-B', '-c', source], env=env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_import_guard_and_unknown_preview_fallbacks(self):
        self.child('''
            import builtins
            import platform
            original = builtins.__import__
            original_system = platform.system
            def no_detection(): raise AssertionError('Import-time OS detection')
            platform.system = no_detection
            blocked = ('PySide6', 'pycaw', 'comtypes', 'pyautogui', 'pyperclip',
                       'screen_brightness_control', 'monitorcontrol', 'icontroller_core.infra.files',
                       'icontroller_core.volume_controller', 'icontroller_core.brightness_controller')
            def guarded(name, *args, **kwargs):
                if any(name == prefix or name.startswith(prefix + '.') for prefix in blocked):
                    raise AssertionError('Forbidden import: ' + name)
                return original(name, *args, **kwargs)
            builtins.__import__ = guarded
            from icontroller_core.environment import EnvContext, FeatureNotSupported
            from icontroller_core.environment.bootstrap import build_environment_router
            from icontroller_core.input_controller.desktop import DesktopInputController
            from icontroller_core.utils.pyinstaller_context import PyInstallerContext
            platform.system = original_system
            PyInstallerContext().check_build()
            # Even supported environments must not import native modules at registration.
            for os_name in ('Windows', 'Darwin'):
                for host in ('cli', 'qt_gui'):
                    build_environment_router(EnvContext(os_name, host, 'source'))
            for os_name, host in (('UnknownOS', 'cli'), ('Linux', 'qt_gui'),
                                  ('Windows', 'preview'), ('Darwin', 'preview')):
                router = build_environment_router(EnvContext(os_name, host, 'source'))
                for feature, method in (('volume', 'get_current_volume'),
                                        ('brightness', 'get_current_brightness')):
                    provider = router.resolve(feature)
                    assert provider.status == 'unsupported' and provider.reason
                    try:
                        getattr(provider, method)()
                    except FeatureNotSupported:
                        pass
                    else:
                        raise AssertionError('Unsupported getter succeeded')
                    setter = 'set_volume' if feature == 'volume' else 'set_brightness'
                    try:
                        getattr(provider, setter)(42)
                    except FeatureNotSupported:
                        pass
                    else:
                        raise AssertionError('Unsupported setter succeeded')
                resources = router.resolve('resources')
                if host == 'preview':
                    assert resources.status == 'unsupported'
                else:
                    resources.frontend_root(validate=False)
            for os_name in ('Windows', 'Darwin', 'Linux'):
                for host in ('cli', 'qt_gui'):
                    router = build_environment_router(EnvContext(os_name, host, 'source'))
                    assert isinstance(router.resolve('input'), DesktopInputController)
                provider = build_environment_router(EnvContext(os_name, 'preview', 'source')).resolve('input')
                assert provider.status == 'unsupported' and provider.reason
                for method, args in (('get_screen_size', ()), ('move_relative', (1, 2)),
                                     ('move_to', (1, 2)), ('click', ('left',)), ('scroll', (1,)),
                                     ('press', ('up',)), ('write_text', ('x',)),
                                     ('hotkey', ('ctrl', 'v')), ('copy_to_clipboard', ('x',))):
                    try:
                        getattr(provider, method)(*args)
                    except FeatureNotSupported:
                        pass
                    else:
                        raise AssertionError('Unsupported input method succeeded: ' + method)
        ''')

    def test_actual_bindings_use_explicit_native_imports_and_fresh_instances(self):
        self.child('''
            import types
            from unittest.mock import Mock
            logger = types.ModuleType('icontroller_core.infra.files.log_manager')
            logger.LogManager = types.SimpleNamespace(log_console=Mock())
            sys.modules[logger.__name__] = logger
            class WindowsVolume: pass
            class MacVolume: pass
            class WindowsBrightness: pass
            for name, symbol, implementation in (
                ('icontroller_core.volume_controller.windows', 'WindowsVolumeController', WindowsVolume),
                ('icontroller_core.volume_controller.mac', 'MacVolumeController', MacVolume),
                ('icontroller_core.brightness_controller.windows', 'WindowsBrightnessController', WindowsBrightness)):
                module = types.ModuleType(name)
                setattr(module, symbol, implementation)
                sys.modules[name] = module
            from icontroller_core.environment import EnvContext, UnsupportedFeature
            from icontroller_core.environment.bootstrap import build_environment_router
            from icontroller_core.volume_controller import get_volume_controller
            from icontroller_core.brightness_controller import get_brightness_controller
            for host in ('cli', 'qt_gui'):
                router = build_environment_router(EnvContext('Windows', host, 'source'))
                assert isinstance(router.resolve('volume'), WindowsVolume)
                assert router.resolve('volume') is not router.resolve('volume')
                assert isinstance(router.resolve('brightness'), WindowsBrightness)
                assert isinstance(get_volume_controller(router=router), WindowsVolume)
                assert isinstance(get_brightness_controller(router=router), WindowsBrightness)
                mac = build_environment_router(EnvContext('Darwin', host, 'source'))
                assert isinstance(mac.resolve('volume'), MacVolume)
                assert isinstance(mac.resolve('brightness'), UnsupportedFeature)
                assert isinstance(get_volume_controller(router=mac), MacVolume)
                assert get_brightness_controller(router=mac) is None
        ''')

    def test_legacy_factories_translate_only_unsupported_not_initialization_failure(self):
        self.child('''
            import types
            from unittest.mock import Mock
            logger = types.ModuleType('icontroller_core.infra.files.log_manager')
            logger.LogManager = types.SimpleNamespace(log_console=Mock())
            sys.modules[logger.__name__] = logger
            from icontroller_core.environment import EnvContext, FeatureInitializationError
            from icontroller_core.environment.router import EnvironmentRouter
            from icontroller_core.environment.bootstrap import build_environment_router
            from icontroller_core.volume_controller import get_volume_controller
            from icontroller_core.brightness_controller import get_brightness_controller
            facts = EnvContext('Windows', 'preview', 'source')
            router = build_environment_router(facts)
            assert get_volume_controller(router=router) is None
            assert get_brightness_controller(router=router) is None
            assert logger.LogManager.log_console.call_count == 2
            cause = OSError('initialization failed')
            def fail(**kwargs): raise cause
            failing = EnvironmentRouter(facts)
            for feature in ('volume', 'brightness'):
                failing.register(feature, fallback=fail)
            failing.freeze()
            for factory in (get_volume_controller, get_brightness_controller):
                try:
                    factory(router=failing)
                except FeatureInitializationError as error:
                    assert error.__cause__ is cause
                else:
                    raise AssertionError('Initialization error hidden as unsupported')
            assert logger.LogManager.log_console.call_count == 2
        ''')

    def test_process_configuration_is_idempotent_and_cannot_change(self):
        self.child('''
            from unittest.mock import patch
            from icontroller_core.environment import (configure_environment, get_environment_router,
                                                      RegistrationError)
            from icontroller_core.utils.pyinstaller_context import PyInstallerContext
            with patch.object(sys, 'frozen', False, create=True):
                # Merely querying the facade must not lock in CLI before source selection.
                assert not PyInstallerContext().check_build()
                router = configure_environment(host='qt_gui')
                assert router.context.host == 'qt_gui'
                assert configure_environment(host='qt_gui') is router
                assert get_environment_router() is router
                assert PyInstallerContext().is_gui()
                try:
                    configure_environment(host='cli')
                except RegistrationError:
                    pass
                else:
                    raise AssertionError('Live context changed')
        ''')

    def test_unconfigured_legacy_access_defaults_cli_without_loading_native_code(self):
        self.child('''
            from unittest.mock import patch
            from icontroller_core.environment import get_environment_router, configure_environment, RegistrationError
            with patch.object(sys, 'frozen', False, create=True):
                router = get_environment_router()
                assert router.context.host == 'cli'
                assert configure_environment(host='cli') is router
                try:
                    configure_environment(host='qt_gui')
                except RegistrationError:
                    pass
                else:
                    raise AssertionError('Default router replaced')
        ''')

    def test_cli_import_does_not_load_gui_or_http_native_dependencies(self):
        self.child('''
            import builtins
            original = builtins.__import__
            def guarded(name, *args, **kwargs):
                if name.startswith(('PySide6', 'icontroller_desktop', 'icontroller_core.http_server',
                                    'icontroller_core.control_warmup', 'pyautogui')):
                    raise AssertionError('Eager CLI import: ' + name)
                return original(name, *args, **kwargs)
            builtins.__import__ = guarded
            import icontroller_cli
        ''')


class EntrypointAndSpecTests(unittest.TestCase):
    def function(self, relative, name):
        tree = ast.parse(source_path(relative).read_text(encoding='utf-8'))
        return next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name)

    def test_entrypoints_configure_explicit_host_before_work(self):
        for path, name, host in (
            ('icontroller_cli/__init__.py', 'HostDesktopCLI', 'cli'),
            ('icontroller_desktop/__init__.py', 'HostDesktopGUI', 'qt_gui'),
            ('iController.py', 'run_cli', 'cli'), ('iController.py', 'run_gui', 'qt_gui')):
            with self.subTest(path=path, name=name):
                body = self.function(path, name).body
                if isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                    body = body[1:]  # Optional docstring only.
                call = body[0].value
                self.assertIsInstance(call, ast.Call)
                self.assertEqual(call.func.id, 'configure_environment')
                self.assertEqual([(item.arg, ast.literal_eval(item.value)) for item in call.keywords],
                                 [('host', host)])

    def test_spec_paths_resolve_from_specpath_and_hooks_set_markers(self):
        spec_dir = BUILD_DESKTOP / 'spec'
        for spec_name, hook_name, host in (
            ('iControllerCLI.spec', 'host_cli.py', 'cli'),
            ('iControllerGUI.spec', 'host_gui.py', 'qt_gui')):
            with self.subTest(spec=spec_name):
                analysis = Mock()
                analysis.return_value = Mock(pure=[], scripts=[], binaries=[], datas=[])
                exe, collect = Mock(), Mock()
                spec = spec_dir / spec_name
                exec(compile(spec.read_text(encoding='utf-8'), str(spec), 'exec'), {
                    'SPECPATH': str(spec_dir), 'Analysis': analysis,
                    'PYZ': Mock(), 'EXE': exe, 'COLLECT': collect,
                })
                self.assertEqual(analysis.call_args.args, ([str(CORE / 'iController.py')],))
                options = analysis.call_args.kwargs
                expected_paths = [str(CORE)]
                expected_datas = [
                    (str(APP / 'frontend' / 'build'), 'app/frontend/build/'),
                    (str(CORE / 'icontroller_core'), 'icontroller_core/'),
                    (str(CORE / 'icontroller_cli'), 'icontroller_cli/'),
                ]
                if host == 'qt_gui':
                    expected_paths.append(str(CORE_UI))
                    expected_datas.append((str(CORE_UI / 'icontroller_desktop'), 'icontroller_desktop/'))
                    self.assertEqual(options['hiddenimports'], [
                        'PySide6.QtCore', 'PySide6.QtGui', 'PySide6.QtWidgets', 'PySide6.QtNetwork',
                    ])
                self.assertEqual(options['pathex'], expected_paths)
                self.assertEqual(options['datas'], expected_datas)
                self.assertEqual(exe.call_args.kwargs['icon'], [str(APP.parent / 'docs/icon/256a.ico')])
                self.assertEqual(exe.call_args.kwargs['console'], host == 'cli')
                self.assertEqual(collect.called, host == 'qt_gui')
                hook_path = BUILD_DESKTOP / 'hooks' / hook_name
                self.assertEqual(options['runtime_hooks'], [str(hook_path)])
                marker_sys = type('Marker', (), {})()
                hook = hook_path.read_text(encoding='utf-8')
                with patch.dict(sys.modules, {'sys': marker_sys}):
                    exec(compile(hook, hook_name, 'exec'), {})
                self.assertEqual(marker_sys._icontroller_host, host)
                if host == 'cli':
                    self.assertIn('PySide6', options['excludes'])
                    self.assertIn('icontroller_desktop', options['excludes'])


if __name__ == '__main__':
    unittest.main()
