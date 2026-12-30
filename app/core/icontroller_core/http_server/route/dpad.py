# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import jsonify, request
from icontroller_core.infra.files.log_manager import LogManager
from icontroller_core.input_controller import get_input_controller


async def dpad():
    """app.route('/api/dpad', methods=['POST'])(dpad)"""
    signal = (await request.get_data()).decode('utf-8')
    if signal == 'DUp':
        key, action = 'up', "press up"
    elif signal == 'DLeft':
        key, action = 'left', "press left"
    elif signal == 'DDown':
        key, action = 'down', "press down"
    elif signal == 'DRight':
        key, action = 'right', "press right"
    else:
        return "Invalid signal", 400
    input_controller = get_input_controller()
    if input_controller is None:
        return jsonify({"status": "success", "action": "ignored",
                        "message": "D-Pad control ignored."})
    input_controller.press(key)
    LogManager.log_console(f"D-Pad performed {action}.")
    return jsonify({"status": "success", "action": action})
