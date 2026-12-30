# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

"""Server panel decisions. Hosts supply configuration, detected IP and service state."""

from icontroller_core.application.server_state import ServerState
from icontroller_core.application.validation import is_valid_bind_host, is_valid_ipv4

MODE_CONFIG = 'config'
MODE_DETECTED = 'detected'
MODE_BROADCAST = 'broadcast'
MODE_CUSTOM = 'custom'


def resolve_host(mode: str, configured: str, detected: str | None, custom: str) -> str | None:
    if mode == MODE_CONFIG:
        host = configured.strip()
        return host if is_valid_bind_host(host) else None
    if mode == MODE_DETECTED:
        return detected
    if mode == MODE_BROADCAST:
        return '0.0.0.0'
    host = custom.strip()
    return host if is_valid_ipv4(host) else None


def host_hint(mode: str, host: str | None) -> tuple[str, str]:
    if host is not None:
        return f'将绑定：{host}', f'Will bind：{host}'
    if mode == MODE_CUSTOM:
        return '请输入合法的 IPv4 地址（非组播）。', 'Enter a valid IPv4 address (non-multicast).'
    if mode == MODE_DETECTED:
        return '未能检测到本机局域网 IP。', 'Failed to detect the local LAN IP.'
    return '配置文件中的 HOST 不是合法的 IPv4 地址。', 'HOST in the config file is not a valid IPv4 address.'


def parameters_dirty(state: ServerState, params: tuple[str, int] | None) -> bool:
    return state.running and params is not None and f'{params[0]}:{params[1]}' != state.bind


def power_enabled(state: ServerState, *, busy: bool, kind: str, auto_cancel: bool, valid: bool) -> bool:
    if state.phase == 'failed':
        return False
    if busy:
        return kind == 'starting' or auto_cancel
    return state.running or valid


def power_action(running: bool, busy: bool, kind: str, auto_cancel: bool) -> str | None:
    """A queued click after cancellation must not trigger another stop."""
    if busy:
        if kind == 'starting' or (kind == 'stopping' and auto_cancel):
            return 'stop'
        return None
    return 'stop' if running else 'start'
