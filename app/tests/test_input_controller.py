# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Pure-Python tests for desktop input provider, routing fallback and route mapping."""

import ast
import asyncio
import os
import struct
import subprocess
import sys
import types
import unittest
from unittest.mock import Mock, patch


from ._paths import CORE

from icontroller_core import input_controller as input_controller_module
from icontroller_core.environment import EnvContext, FeatureInitializationError, FeatureNotSupported
from icontroller_core.environment.bootstrap import UnsupportedInput, build_environment_router
from icontroller_core.environment.router import EnvironmentRouter
from icontroller_core.input_controller.base import BaseInputController
from icontroller_core.input_controller.desktop import DesktopInputController


def stub(**values):
    return types.SimpleNamespace(**values)


def load_module(name, relative, deps):
    module = types.ModuleType(name)
    with patch.dict(sys.modules, dict(deps, **{name: module})):
        source = (CORE / relative).read_text(encoding='utf-8')
        exec(compile(source, relative, 'exec'), module.__dict__)
    return module


class InputProviderLazinessTests(unittest.TestCase):
    def test_provider_modules_have_no_eager_native_imports(self):
        expected = {
            'icontroller_core/input_controller/base.py': set(),
            'icontroller_core/input_controller/desktop.py': {'icontroller_core.input_controller.base'},
            'icontroller_core/input_controller/__init__.py': {'icontroller_core.input_controller.base'},
        }
        for relative, allowed in expected.items():
            tree = ast.parse((CORE / relative).read_text(encoding='utf-8'))
            imports = set()
            for node in tree.body:
                if isinstance(node, ast.Import):
                    imports.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.add(node.module)
            self.assertEqual(imports, allowed, relative)

    def test_provider_import_and_routing_do_not_eagerly_import_native_or_file_modules(self):
        source = f'''
import builtins
import sys
sys.path.insert(0, {str(CORE)!r})
original = builtins.__import__
blocked = ('pyautogui', 'pyperclip', 'icontroller_core.infra.files')
def guarded(name, *args, **kwargs):
    if any(name == prefix or name.startswith(prefix + '.') for prefix in blocked):
        raise AssertionError('Forbidden eager import: ' + name)
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
from icontroller_core.input_controller import get_input_controller
from icontroller_core.input_controller.desktop import DesktopInputController
assert DesktopInputController() is not None
from icontroller_core.environment import EnvContext
from icontroller_core.environment.bootstrap import build_environment_router
for host in ('cli', 'qt_gui'):
    for os_name in ('Windows', 'Darwin', 'Linux'):
        router = build_environment_router(EnvContext(os_name, host, 'source'))
        assert isinstance(router.resolve('input'), DesktopInputController)
preview = build_environment_router(EnvContext('Linux', 'preview', 'source'))
assert preview.resolve('input').status == 'unsupported'
assert not any(name.startswith('icontroller_core.infra.files') for name in sys.modules)
'''
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        env.pop('PYTHONPATH', None)
        result = subprocess.run([sys.executable, '-B', '-c', source], env=env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class DesktopProviderTests(unittest.TestCase):
    def test_base_interface_methods_are_abstract(self):
        base = BaseInputController()
        calls = (
            ('get_screen_size', ()),
            ('move_relative', (1, 2)),
            ('move_to', (1, 2)),
            ('click', ('left',)),
            ('scroll', (1,)),
            ('press', ('up',)),
            ('write_text', ('x',)),
            ('hotkey', ('ctrl', 'v')),
            ('copy_to_clipboard', ('x',)),
        )
        for name, args in calls:
            with self.subTest(method=name), self.assertRaises(NotImplementedError):
                getattr(base, name)(*args)

    def test_every_primitive_maps_to_expected_pyautogui_and_pyperclip_call(self):
        pyautogui = types.ModuleType('pyautogui')
        pyautogui.FAILSAFE = True
        for name in ('size', 'moveRel', 'moveTo', 'click', 'scroll', 'press', 'write', 'hotkey'):
            setattr(pyautogui, name, Mock())
        pyautogui.size.return_value = (1920, 1080)
        pyperclip = types.ModuleType('pyperclip')
        pyperclip.copy = Mock()
        controller = DesktopInputController()
        with patch.dict(sys.modules, {'pyautogui': pyautogui, 'pyperclip': pyperclip}):
            self.assertEqual(controller.get_screen_size(), (1920, 1080))
            pyautogui.size.assert_called_once_with()

            controller.move_relative(3, 4)
            self.assertFalse(pyautogui.FAILSAFE)
            pyautogui.moveRel.assert_called_once_with(3, 4, duration=0, _pause=False)

            controller.move_to(5, 6, duration=0.25)
            pyautogui.moveTo.assert_called_once_with(5, 6, duration=0.25)

            controller.click('right')
            pyautogui.click.assert_called_once_with(button='right')

            controller.scroll(122)
            pyautogui.scroll.assert_called_once_with(122, _pause=False)

            controller.press('enter')
            pyautogui.press.assert_called_once_with('enter')

            controller.write_text('hello', interval=0.05)
            pyautogui.write.assert_called_once_with('hello', interval=0.05)

            controller.hotkey('ctrl', 'v')
            pyautogui.hotkey.assert_called_once_with('ctrl', 'v')

            controller.copy_to_clipboard('hello')
            pyperclip.copy.assert_called_once_with('hello')


class FakeDesktopInput:
    pass


class InputRoutingTests(unittest.TestCase):
    def test_cli_and_qt_gui_bind_desktop_provider_on_every_os_with_fresh_instances(self):
        desktop_module = types.ModuleType('icontroller_core.input_controller.desktop')
        desktop_module.DesktopInputController = FakeDesktopInput
        with patch.dict(sys.modules, {'icontroller_core.input_controller.desktop': desktop_module}):
            for os_name in ('Windows', 'Darwin', 'Linux'):
                for host in ('cli', 'qt_gui'):
                    router = build_environment_router(EnvContext(os_name, host, 'source'))
                    first = router.resolve('input')
                    second = router.resolve('input')
                    self.assertIsInstance(first, FakeDesktopInput)
                    self.assertIsInstance(second, FakeDesktopInput)
                    self.assertIsNot(first, second)

    def test_preview_input_fallback_is_explicitly_unsupported(self):
        for os_name in ('Windows', 'Darwin', 'Linux'):
            router = build_environment_router(EnvContext(os_name, 'preview', 'source'))
            provider = router.resolve('input')
            self.assertIsInstance(provider, UnsupportedInput)
            self.assertEqual(provider.status, 'unsupported')
            self.assertIn('input', provider.reason)
            for method, args in (('get_screen_size', ()), ('move_relative', (1, 2)),
                                 ('move_to', (1, 2)), ('click', ('left',)), ('scroll', (1,)),
                                 ('press', ('up',)), ('write_text', ('x',)),
                                 ('hotkey', ('ctrl', 'v')), ('copy_to_clipboard', ('x',))):
                with self.subTest(os_name=os_name, method=method), \
                        self.assertRaises(FeatureNotSupported):
                    getattr(provider, method)(*args)

    def test_get_input_controller_returns_provider_or_logs_unsupported(self):
        desktop_module = types.ModuleType('icontroller_core.input_controller.desktop')
        desktop_module.DesktopInputController = FakeDesktopInput
        with patch.dict(sys.modules, {'icontroller_core.input_controller.desktop': desktop_module}):
            router = build_environment_router(EnvContext('Linux', 'cli', 'source'))
            self.assertIsInstance(input_controller_module.get_input_controller(router=router), FakeDesktopInput)

        logger = stub(log_console=Mock())
        with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}):
            preview = build_environment_router(EnvContext('Windows', 'preview', 'source'))
            self.assertIsNone(input_controller_module.get_input_controller(router=preview))
        logger.log_console.assert_called_once()
        message = logger.log_console.call_args.args[0]
        self.assertIn('Windows', message)
        self.assertIn('preview', message)

    def test_get_input_controller_does_not_hide_initialization_failure(self):
        facts = EnvContext('Windows', 'cli', 'source')
        cause = OSError('input initialization failed')
        def fail(**kwargs):
            raise cause
        router = EnvironmentRouter(facts).register('input', fallback=fail).freeze()
        logger = stub(log_console=Mock())
        with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}):
            with self.assertRaises(FeatureInitializationError) as caught:
                input_controller_module.get_input_controller(router=router)
        self.assertIs(caught.exception.__cause__, cause)
        logger.log_console.assert_not_called()


class FakeRequest:
    def __init__(self):
        self.body = b''
        self.text = ''

    async def get_data(self, as_text=False):
        return self.text if as_text else self.body


class RouteHarness:
    def __init__(self, name):
        self.request = FakeRequest()
        self.config = stub(
            Control=stub(TPad_SENSITIVITY=1, MWheel_SENSITIVITY=1, MWheel_CONSTANT=0),
            Log=stub(KEYBOARD_TEXT_LOG=False),
        )
        self.log_manager = stub(log_console=Mock())
        self.controller = Mock()
        self.get_input_controller = Mock(return_value=self.controller)
        self.platform = stub(system=lambda: 'Linux')
        deps = {
            'quart': stub(request=self.request, jsonify=lambda payload: payload),
            'icontroller_core.infra.files.config': stub(Config=self.config),
            'icontroller_core.infra.files.log_manager': stub(LogManager=self.log_manager),
            'icontroller_core.input_controller': stub(get_input_controller=self.get_input_controller),
            'platform': self.platform,
        }
        self.module = load_module(f'{name}_route_under_test',
                                  f'icontroller_core/http_server/route/{name}.py', deps)

    def reset(self):
        self.get_input_controller.reset_mock()
        self.controller.reset_mock()
        self.log_manager.log_console.reset_mock()


class RouteIntegrationTests(unittest.TestCase):
    def preview_route(self, name):
        route = RouteHarness(name)
        preview_router = build_environment_router(EnvContext('Linux', 'preview', 'source'))
        logger = stub(log_console=Mock())
        resolver = Mock(side_effect=lambda: input_controller_module.get_input_controller(
            router=preview_router
        ))
        route.module.get_input_controller = resolver
        return route, resolver, logger

    def test_touchpad_movement_reposition_and_handler_response_use_provider(self):
        route = RouteHarness('touchpad')
        route.controller.get_screen_size.return_value = (1000, 500)
        route.module.handle_touchpad(struct.pack('<ff', 10.0, -20.0))
        route.get_input_controller.assert_called_once_with()
        route.controller.get_screen_size.assert_called_once_with()
        route.controller.move_relative.assert_called_once()
        x_move, y_move = route.controller.move_relative.call_args.args
        self.assertAlmostEqual(x_move, 6.0)
        self.assertAlmostEqual(y_move, -6.0)
        self.assertEqual(route.controller.move_relative.call_args.kwargs, {'duration': 0})
        route.log_manager.log_console.assert_called_once_with(
            f"Touchpad received coordinates: x={10.0:07.2f}%, y={-20.0:07.2f}%."
        )

        route.reset()
        route.controller.get_screen_size.return_value = (1000, 500)
        route.module.handle_touchpad(struct.pack('<ff', 0.0, 0.0))
        route.controller.move_relative.assert_not_called()
        route.log_manager.log_console.assert_not_called()

        route.reset()
        route.controller.get_screen_size.return_value = (1000, 500)
        payload = asyncio.run(route.module.touchpad_reposition())
        self.assertEqual(payload, {"status": "success", "message": "Touchpad has been repositioned."})
        self.assertEqual(route.controller.get_screen_size.call_count, 2)
        route.controller.move_to.assert_called_once_with(500.0, 250.0, duration=0.25)
        route.log_manager.log_console.assert_called_once_with(
            "Touchpad has been repositioned to the center of the screen."
        )

        route.reset()
        route.request.body = b'body'
        thread = Mock()
        with patch.object(route.module, 'threading', stub(Thread=thread)):
            payload = asyncio.run(route.module.touchpad())
        self.assertEqual(payload, {"status": "success", "message": "Touchpad request is being processed."})
        thread.assert_called_once_with(
            target=route.module.handle_touchpad, args=(b'body', route.controller)
        )
        thread.return_value.start.assert_called_once_with()

    def test_mousebutton_dpad_and_keyboard_buttons_map_to_provider(self):
        route = RouteHarness('mousebutton')
        for signal, button, action in (('Left', 'left', 'left click'),
                                       ('Middle', 'middle', 'middle click'),
                                       ('Right', 'right', 'right click')):
            route.reset()
            route.request.body = signal.encode()
            payload = asyncio.run(route.module.mousebutton())
            self.assertEqual(payload, {"status": "success", "action": action})
            route.controller.click.assert_called_once_with(button)
            route.log_manager.log_console.assert_called_once_with(f"Mouse performed {action}.")
        route.reset()
        route.request.body = b'Other'
        self.assertEqual(asyncio.run(route.module.mousebutton()), ("Invalid signal", 400))
        route.get_input_controller.assert_not_called()

        route = RouteHarness('dpad')
        for signal, key, action in (('DUp', 'up', 'press up'), ('DLeft', 'left', 'press left'),
                                    ('DDown', 'down', 'press down'), ('DRight', 'right', 'press right')):
            route.reset()
            route.request.body = signal.encode()
            payload = asyncio.run(route.module.dpad())
            self.assertEqual(payload, {"status": "success", "action": action})
            route.controller.press.assert_called_once_with(key)
            route.log_manager.log_console.assert_called_once_with(f"D-Pad performed {action}.")
        route.reset()
        route.request.body = b'Other'
        self.assertEqual(asyncio.run(route.module.dpad()), ("Invalid signal", 400))
        route.get_input_controller.assert_not_called()

        route = RouteHarness('keyboard')
        for signal, key, action in (('Backspace', 'backspace', 'press backspace'),
                                    ('Enter', 'enter', 'press enter')):
            route.reset()
            route.request.body = signal.encode()
            payload = asyncio.run(route.module.keyboard_buttons())
            self.assertEqual(payload, {"status": "success", "action": action})
            route.controller.press.assert_called_once_with(key)
            route.log_manager.log_console.assert_called_once_with(f"Keyboard performed {action}.")
        route.reset()
        route.request.body = b'Other'
        self.assertEqual(asyncio.run(route.module.keyboard_buttons()), ("Invalid signal", 400))
        route.get_input_controller.assert_not_called()

    def test_mousewheel_maps_to_provider_and_preserves_invalid_response(self):
        route = RouteHarness('mousewheel')
        route.config.Control.MWheel_SENSITIVITY = 0.5
        route.config.Control.MWheel_CONSTANT = 0
        route.request.text = '3'
        payload = asyncio.run(route.module.mousewheel())
        self.assertEqual(payload, {"status": "success", "steps": 122})
        route.controller.scroll.assert_called_once_with(122)
        self.assertIs(type(route.controller.scroll.call_args.args[0]), int)
        route.log_manager.log_console.assert_called_once_with("Mouse wheel scrolled 122 steps.")

        route.reset()
        route.request.text = 'not-an-integer'
        self.assertEqual(asyncio.run(route.module.mousewheel()),
                         ({"status": "error", "message": "Invalid data format"}, 400))
        route.get_input_controller.assert_not_called()
        route.controller.scroll.assert_not_called()

    def test_keyboard_typewriting_and_paste_platform_branches(self):
        route = RouteHarness('keyboard')
        route.request.body = b'hello'
        payload = asyncio.run(route.module.keyboard_typewriting())
        self.assertEqual(payload, {"status": "success", "message": "Text has been sent successfully."})
        route.controller.write_text.assert_called_once_with('hello', interval=0.05)
        route.log_manager.log_console.assert_called_once_with("Keyboard typewriting: [length=5].")

        route = RouteHarness('keyboard')
        route.controller.write_text.side_effect = RuntimeError('boom')
        route.request.body = b'hello'
        payload = asyncio.run(route.module.keyboard_typewriting())
        self.assertEqual(payload, ({"status": "error", "message": "An error occurred while sending text."}, 500))
        route.log_manager.log_console.assert_called_once_with(
            "Keyboard typewriting error after input [length=5]: boom."
        )

        route = RouteHarness('keyboard')
        route.platform.system = lambda: 'Windows'
        route.config.Log.KEYBOARD_TEXT_LOG = True
        route.request.body = b'hello'
        payload = asyncio.run(route.module.keyboard_pastetext())
        self.assertEqual(payload, {"status": "success", "message": "Text has been pasted successfully."})
        route.get_input_controller.assert_called_once_with()
        route.controller.copy_to_clipboard.assert_called_once_with('hello')
        route.controller.hotkey.assert_called_once_with('ctrl', 'v')
        route.log_manager.log_console.assert_called_once_with('Keyboard paste text: "hello".')

        route = RouteHarness('keyboard')
        route.platform.system = lambda: 'Windows'
        route.controller.copy_to_clipboard.side_effect = RuntimeError('clipboard denied')
        route.request.body = b'hello'
        payload = asyncio.run(route.module.keyboard_pastetext())
        self.assertEqual(payload, ({"status": "error", "message": "An error occurred while pasting text."}, 500))
        route.controller.hotkey.assert_not_called()
        route.log_manager.log_console.assert_called_once_with(
            'Keyboard paste text error after input [length=5]: clipboard denied.'
        )

        route = RouteHarness('keyboard')
        route.platform.system = lambda: 'Darwin'
        route.request.body = b'hello'
        payload = asyncio.run(route.module.keyboard_pastetext())
        self.assertEqual(payload, {"status": "success", "message": "Text has been sent successfully."})
        route.controller.write_text.assert_called_once_with('hello', interval=0.05)
        route.log_manager.log_console.assert_not_called()

        route = RouteHarness('keyboard')
        route.platform.system = lambda: 'Linux'
        route.request.body = b'hello'
        payload = asyncio.run(route.module.keyboard_pastetext())
        self.assertEqual(payload, {"status": "success", "message": "Keyboard paste text ignored."})
        route.get_input_controller.assert_not_called()
        route.controller.copy_to_clipboard.assert_not_called()
        route.controller.write_text.assert_not_called()
        route.log_manager.log_console.assert_called_once_with(
            "Keyboard paste text ignored: Linux is not currently supported."
        )

    def test_preview_touchpad_routes_return_ignored_without_thread_or_motion(self):
        route, resolver, logger = self.preview_route('touchpad')
        route.controller.get_screen_size.return_value = (1000, 500)
        route.request.body = struct.pack('<ff', 10.0, 20.0)
        thread = Mock()
        with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}), \
                patch.object(route.module, 'threading', stub(Thread=thread)):
            payload = asyncio.run(route.module.touchpad())
        self.assertEqual(payload, {"status": "success", "message": "Touchpad control ignored."})
        thread.assert_not_called()
        route.controller.get_screen_size.assert_not_called()
        route.controller.move_relative.assert_not_called()
        route.log_manager.log_console.assert_not_called()
        resolver.assert_called_once_with()
        logger.log_console.assert_called_once()
        self.assertIn('Linux/preview', logger.log_console.call_args.args[0])

        route.controller.reset_mock()
        with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}):
            route.module.handle_touchpad(struct.pack('<ff', 10.0, 20.0))
        route.controller.get_screen_size.assert_not_called()
        route.controller.move_relative.assert_not_called()

        route, resolver, logger = self.preview_route('touchpad')
        route.controller.get_screen_size.return_value = (1000, 500)
        with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}):
            payload = asyncio.run(route.module.touchpad_reposition())
        self.assertEqual(payload, {"status": "success", "message": "Touchpad control ignored."})
        route.controller.get_screen_size.assert_not_called()
        route.controller.move_to.assert_not_called()
        route.log_manager.log_console.assert_not_called()
        resolver.assert_called_once_with()

    def test_preview_pointer_routes_validate_then_return_ignored(self):
        route, resolver, logger = self.preview_route('mousebutton')
        with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}):
            route.request.body = b'Bad'
            self.assertEqual(asyncio.run(route.module.mousebutton()), ("Invalid signal", 400))
            resolver.assert_not_called()
            route.request.body = b'Left'
            payload = asyncio.run(route.module.mousebutton())
        self.assertEqual(payload, {"status": "success", "action": "ignored",
                                   "message": "Mouse control ignored."})
        route.controller.click.assert_not_called()
        route.log_manager.log_console.assert_not_called()
        resolver.assert_called_once_with()
        logger.log_console.assert_called_once()

        route, resolver, logger = self.preview_route('dpad')
        with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}):
            route.request.body = b'Bad'
            self.assertEqual(asyncio.run(route.module.dpad()), ("Invalid signal", 400))
            resolver.assert_not_called()
            route.request.body = b'DUp'
            payload = asyncio.run(route.module.dpad())
        self.assertEqual(payload, {"status": "success", "action": "ignored",
                                   "message": "D-Pad control ignored."})
        route.controller.press.assert_not_called()
        route.log_manager.log_console.assert_not_called()
        resolver.assert_called_once_with()
        logger.log_console.assert_called_once()

        route, resolver, logger = self.preview_route('mousewheel')
        with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}):
            route.request.text = 'not-an-integer'
            self.assertEqual(asyncio.run(route.module.mousewheel()),
                             ({"status": "error", "message": "Invalid data format"}, 400))
            resolver.assert_not_called()
            route.log_manager.log_console.reset_mock()
            route.request.text = '3'
            payload = asyncio.run(route.module.mousewheel())
        self.assertEqual(payload, {"status": "success", "steps": 0,
                                   "message": "Mouse wheel control ignored."})
        route.controller.scroll.assert_not_called()
        route.log_manager.log_console.assert_not_called()
        resolver.assert_called_once_with()
        logger.log_console.assert_called_once()

    def test_preview_keyboard_routes_return_ignored_and_preserve_platform_branch(self):
        route, resolver, logger = self.preview_route('keyboard')
        with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}):
            route.request.body = b'Bad'
            self.assertEqual(asyncio.run(route.module.keyboard_buttons()), ("Invalid signal", 400))
            resolver.assert_not_called()
            route.request.body = b'Enter'
            payload = asyncio.run(route.module.keyboard_buttons())
        self.assertEqual(payload, {"status": "success", "action": "ignored",
                                   "message": "Keyboard control ignored."})
        route.controller.press.assert_not_called()
        route.log_manager.log_console.assert_not_called()
        resolver.assert_called_once_with()
        logger.log_console.assert_called_once()

        route, resolver, logger = self.preview_route('keyboard')
        route.request.body = b'hello'
        with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}):
            payload = asyncio.run(route.module.keyboard_typewriting())
        self.assertEqual(payload, {"status": "success", "message": "Keyboard typewriting ignored."})
        route.controller.write_text.assert_not_called()
        route.log_manager.log_console.assert_not_called()
        resolver.assert_called_once_with()
        logger.log_console.assert_called_once()

        for os_name in ('Windows', 'Darwin'):
            route, resolver, logger = self.preview_route('keyboard')
            route.platform.system = lambda os_name=os_name: os_name
            route.request.body = b'hello'
            with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}):
                payload = asyncio.run(route.module.keyboard_pastetext())
            self.assertEqual(payload, {"status": "success", "message": "Keyboard paste text ignored."})
            route.controller.copy_to_clipboard.assert_not_called()
            route.controller.hotkey.assert_not_called()
            route.controller.write_text.assert_not_called()
            route.log_manager.log_console.assert_not_called()
            resolver.assert_called_once_with()
            logger.log_console.assert_called_once()

        route, resolver, logger = self.preview_route('keyboard')
        route.platform.system = lambda: 'Linux'
        route.request.body = b'hello'
        with patch.dict(sys.modules, {'icontroller_core.infra.files.log_manager': stub(LogManager=logger)}):
            payload = asyncio.run(route.module.keyboard_pastetext())
        self.assertEqual(payload, {"status": "success", "message": "Keyboard paste text ignored."})
        resolver.assert_not_called()
        route.controller.copy_to_clipboard.assert_not_called()
        route.controller.write_text.assert_not_called()
        route.log_manager.log_console.assert_called_once_with(
            "Keyboard paste text ignored: Linux is not currently supported."
        )
        logger.log_console.assert_not_called()


if __name__ == '__main__':
    unittest.main()
