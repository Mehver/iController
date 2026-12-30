# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import threading
import struct
from quart import request, jsonify
from icontroller_core.infra.files.config import Config
from icontroller_core.infra.files.log_manager import LogManager
from icontroller_core.input_controller import get_input_controller


def handle_touchpad(data, input_controller=None):
    """Use by touchpad(), call by threading to reduce delay."""
    x_percentage, y_percentage = struct.unpack('<ff', data)
    if input_controller is None:
        input_controller = get_input_controller()
    if input_controller is None:
        return
    screen_width, screen_height = input_controller.get_screen_size()
    if x_percentage != 0 or y_percentage != 0:
        x_move = (x_percentage / 100.0) * screen_width * Config.Control.TPad_SENSITIVITY * 0.06
        y_move = (y_percentage / 100.0) * screen_height * Config.Control.TPad_SENSITIVITY * 0.06
        input_controller.move_relative(x_move, y_move, duration=0)
        LogManager.log_console(f"Touchpad received coordinates: x={x_percentage:07.2f}%, y={y_percentage:07.2f}%.")


async def touchpad():
    """app.route('/api/touchpad', methods=['POST'])(touchpad)"""
    data = await request.get_data()
    input_controller = get_input_controller()
    if input_controller is None:
        return jsonify({"status": "success", "message": "Touchpad control ignored."})
    # Use threading to reduce delay
    thread = threading.Thread(target=handle_touchpad, args=(data, input_controller))
    thread.start()
    return jsonify({"status": "success", "message": "Touchpad request is being processed."})


async def touchpad_reposition():
    """app.route('/api/touchpad/reposition', methods=['POST'])(touchpad_reposition)"""
    input_controller = get_input_controller()
    if input_controller is None:
        return jsonify({"status": "success", "message": "Touchpad control ignored."})
    # 鼠标回到屏幕中间
    input_controller.move_to(input_controller.get_screen_size()[0] / 2,
                             input_controller.get_screen_size()[1] / 2, duration=0.25)
    LogManager.log_console("Touchpad has been repositioned to the center of the screen.")
    return jsonify({"status": "success", "message": "Touchpad has been repositioned."})
