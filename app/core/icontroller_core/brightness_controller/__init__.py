# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from icontroller_core.brightness_controller.base import BaseBrightnessController
from icontroller_core.infra.files.log_manager import LogManager
import threading


# 以下状态均由 _bridge_lock 保护；_brightness_closing 置 True 后不再复位。
_bridge_lock = threading.Lock()
_overlay_bridge = None
_overlay_cleared = True
_brightness_closing = False


def register_overlay_bridge(bridge):
    """GUI registration only; neither Qt imports nor native-operation locks."""
    global _overlay_bridge, _overlay_cleared
    with _bridge_lock:
        if _overlay_bridge is not None or _brightness_closing:
            raise RuntimeError('Overlay bridge is already registered or shutting down.')
        _overlay_bridge, _overlay_cleared = bridge, False


def unregister_overlay_bridge(bridge, *, cleared, closing=False):
    global _overlay_bridge, _overlay_cleared, _brightness_closing
    with _bridge_lock:
        if closing:
            _brightness_closing = True
        if _overlay_bridge is bridge:
            _overlay_bridge, _overlay_cleared = None, cleared


def overlay_state():
    """返回 (bridge, cleared, closing) 状态快照。

    bridge 为当前注册的遮罩桥接器（无则为 None）；cleared 表示当前是否已确认
    没有残留遮罩（注册 bridge 时为 False，注销时记录清理结果）；closing 表示
    亮度控制正在关闭。
    """
    with _bridge_lock:
        return _overlay_bridge, _overlay_cleared, _brightness_closing


def get_brightness_controller(*, router=None) -> BaseBrightnessController | None:
    from icontroller_core.environment import get_environment_router, UnsupportedFeature

    router = router if router is not None else get_environment_router()
    controller = router.resolve('brightness')
    if isinstance(controller, UnsupportedFeature):
        # Preserve existing consumers; initialization failures must still escape.
        LogManager.log_console(
            f"Brightness control ignored: {router.context.os_name} is not currently supported."
        )
        return None
    return controller
