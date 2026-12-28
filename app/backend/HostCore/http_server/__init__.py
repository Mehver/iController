# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import Quart, send_from_directory
from HostCore.http_server.access import protect
from HostCore.http_server.route.dpad import dpad
from HostCore.http_server.route.keyboard import keyboard_buttons
from HostCore.http_server.route.keyboard import keyboard_typewriting
from HostCore.http_server.route.keyboard import keyboard_pastetext
from HostCore.http_server.route.system import get_system_info
from HostCore.http_server.route.mousebutton import mousebutton
from HostCore.http_server.route.mousewheel import mousewheel
from HostCore.http_server.route.touchpad import touchpad
from HostCore.http_server.route.touchpad import touchpad_reposition
from HostCore.http_server.route.volume import volume_get
from HostCore.http_server.route.volume import volume_set
from HostCore.http_server.route.brightness import brightness_get
from HostCore.http_server.route.brightness import brightness_set
from HostCore.http_server.hook.ip_checker import ip_checker
from HostCore.http_server.hook.ip_log import ip_log
from HostCore.infra.files.config import Config
from HostCore.environment import get_environment_context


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


def HttpServer(static_folder) -> Quart:
    """
    Http server for iController.

    :param static_folder: The folder for static files pyinstaller by React
    :return: Quart server object.
    """
    app = Quart(__name__, static_folder=static_folder, static_url_path='')
    policy = Config.HttpServer.active
    _print_startup_status(policy)
    app.before_request(ip_checker)
    protect(app)
    app.before_request(ip_log)

    @app.route('/')
    async def index():
        return await send_from_directory(app.static_folder, 'index.html')
    app.route('/api/dpad', methods=['POST'])(dpad)
    app.route('/api/keyboard/buttons', methods=['POST'])(keyboard_buttons)
    app.route('/api/keyboard/typewriting', methods=['POST'])(keyboard_typewriting)
    app.route('/api/keyboard/pastetext', methods=['POST'])(keyboard_pastetext)
    app.route('/api/system/info', methods=['GET'])(get_system_info)
    app.route('/api/mousebutton', methods=['POST'])(mousebutton)
    app.route('/api/mousewheel', methods=['POST'])(mousewheel)
    app.route('/api/touchpad', methods=['POST'])(touchpad)
    app.route('/api/touchpad/reposition', methods=['POST'])(touchpad_reposition)
    app.route('/api/volume/get', methods=['GET'])(volume_get)
    app.route('/api/volume/set', methods=['POST'])(volume_set)
    app.route('/api/brightness/get', methods=['GET'])(brightness_get)
    app.route('/api/brightness/set', methods=['POST'])(brightness_set)

    return app
