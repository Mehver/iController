# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import asyncio
import platform
import threading

from quart import Quart, request, send_from_directory
from icontroller_core.application.brightness_actions import BrightnessActions
from icontroller_core.application.input_actions import InputActions
from icontroller_core.application.volume_actions import VolumeActions
from icontroller_core.brightness_controller import get_brightness_controller
from icontroller_core.registration import Registration
from icontroller_core.http_server.access import protect
from icontroller_core.http_server.route.dpad import dpad
from icontroller_core.http_server.route.keyboard import keyboard_buttons
from icontroller_core.http_server.route.keyboard import keyboard_typewriting
from icontroller_core.http_server.route.keyboard import keyboard_pastetext
from icontroller_core.http_server.route.system import get_system_info
from icontroller_core.http_server.route.mouse_button import mouse_button
from icontroller_core.http_server.route.mouse_wheel import mouse_wheel
from icontroller_core.http_server.route.touchpad import touchpad
from icontroller_core.http_server.route.touchpad import touchpad_reposition
from icontroller_core.http_server.route.volume import volume_get
from icontroller_core.http_server.route.volume import volume_set
from icontroller_core.http_server.route.brightness import brightness_get
from icontroller_core.http_server.route.brightness import brightness_set
from icontroller_core.http_server.hook.ip_checker import ip_checker
from icontroller_core.http_server.hook.ip_log import ip_log
from icontroller_core.infra.files.config import Config
from icontroller_core.input_controller import get_input_controller
from icontroller_core.environment import get_environment_context
from icontroller_core.volume_controller import get_volume_controller


def _format_ip_list(entries):
    return ', '.join(f'[{entry}]' for entry in entries) or '[]'


def _print_startup_status(policy):
    messages = []
    if policy.ip_check_mode == 'whitelist':
        messages.append('Whitelist mode: only IPs in the list can connect; other devices are rejected.')
        messages.append(f"IP whitelist: {_format_ip_list(policy.ip_whitelist)}")
    elif policy.ip_check_mode == 'blacklist':
        messages.append('⚠ Blacklist mode is unsafe: any device not listed can control this host.')
        messages.append(f"IP blacklist: {_format_ip_list(policy.ip_blacklist)}")

    brightness_messages = {
        0: 'Brightness mode 0: Hardware first, overlay fallback.',
        1: 'Brightness mode 1: Overlay (dim only).',
        2: 'Brightness mode 2: Gamma (experimental)',
    }
    brightness = Config.Brightness.MODE
    if brightness in brightness_messages:
        messages.append(brightness_messages[brightness])
    if brightness == 1 and get_environment_context().host == 'cli':
        messages.append('⚠ Brightness mode 1 is unavailable in CLI: overlay brightness requires the desktop GUI; '
                        'use mode 0 or 2, or run the GUI build.')
    if brightness == 2:
        messages.append('⚠ Experimental; abnormal exits may tint colors and require manual calibration.')
    if messages:
        divider = '=' * 60
        print(divider)
        print('\n'.join(messages))
        print(divider)


def _submit_touchpad(operation, *args):
    threading.Thread(target=operation, args=args).start()


def HttpServer(static_folder, *, volume_actions: VolumeActions | None = None,
               brightness_actions: BrightnessActions | None = None,
               input_actions: InputActions | None = None) -> Quart:
    """
    Http server for iController.

    :param static_folder: The folder for static files pyinstaller by React
    :param volume_actions: Optional app-scoped volume actions; defaults to the host provider in a worker thread.
    :param brightness_actions: Optional app-scoped brightness actions with the same worker-thread default.
    :param input_actions: Optional app-scoped input actions; by default only touchpad movement is submitted in the background.
    :return: Quart server object.
    """
    app = Quart(__name__, static_folder=static_folder, static_url_path='')
    policy = Config.HttpServer.active
    _print_startup_status(policy)
    app.before_request(ip_checker)
    protect(app)
    app.before_request(ip_log)
    app.registration = Registration()
    app.volume_actions = (volume_actions if volume_actions is not None
                          else VolumeActions(get_volume_controller, asyncio.to_thread))
    app.brightness_actions = (brightness_actions if brightness_actions is not None
                              else BrightnessActions(get_brightness_controller, asyncio.to_thread))
    app.input_actions = (input_actions if input_actions is not None
                         else InputActions(get_input_controller, _submit_touchpad, os_name=platform.system()))

    @app.get('/register')
    async def register_page():
        return ('<!doctype html><meta charset=utf-8><meta name="viewport" content="width=device-width">'
                '<title>iController</title><body>请重新扫码 / Please scan again.'
                '<script src="/register.js"></script>', 200, {'Cache-Control': 'no-store'})

    @app.get('/register.js')
    async def register_script():
        return ('''(async () => {
          const token = location.hash.slice(1);
          history.replaceState(null, '', '/register');
          if (!/^[A-Za-z0-9_-]{43}$/.test(token) || document.prerendering) return;
          if (document.hidden) await new Promise(resolve =>
            document.addEventListener('visibilitychange', resolve, {once:true}));
          if (document.hidden) return;
          document.body.textContent = '正在注册 / Registering…';
          try {
            const response = await fetch('/api/register', {method:'POST', body:token,
              mode:'same-origin', redirect:'error'});
            if (response.status === 204) return location.replace('/');
          } catch {}
          document.body.textContent = '注册失败，请重新扫码 / Registration failed. Scan again.';
        })();''', 200, {'Content-Type': 'application/javascript; charset=utf-8', 'Cache-Control': 'no-store'})

    @app.post('/api/register')
    async def register_device():
        if request.content_length == 43 and await app.registration.submit(
                await request.get_data(), request.remote_addr, request.host.lower()):
            return '', 204
        return '', 403

    @app.route('/')
    async def index():
        return await send_from_directory(app.static_folder, 'index.html')
    app.route('/api/dpad', methods=['POST'])(dpad)
    app.route('/api/keyboard/buttons', methods=['POST'])(keyboard_buttons)
    app.route('/api/keyboard/typewriting', methods=['POST'])(keyboard_typewriting)
    app.route('/api/keyboard/pastetext', methods=['POST'])(keyboard_pastetext)
    app.route('/api/system/info', methods=['GET'])(get_system_info)
    app.route('/api/mousebutton', methods=['POST'])(mouse_button)
    app.route('/api/mousewheel', methods=['POST'])(mouse_wheel)
    app.route('/api/touchpad', methods=['POST'])(touchpad)
    app.route('/api/touchpad/reposition', methods=['POST'])(touchpad_reposition)
    app.route('/api/volume/get', methods=['GET'])(volume_get)
    app.route('/api/volume/set', methods=['POST'])(volume_set)
    app.route('/api/brightness/get', methods=['GET'])(brightness_get)
    app.route('/api/brightness/set', methods=['POST'])(brightness_set)

    return app
