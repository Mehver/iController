# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import request, jsonify
from icontroller_core.infra.files.log_manager import LogManager
from icontroller_core.input_controller import get_input_controller


async def mousebutton():
    """app.route('/api/mousebutton', methods=['POST'])(mousebutton)"""
    signal = (await request.get_data()).decode('utf-8')
    if signal == 'Left':
        button, action = 'left', "left click"
    elif signal == 'Middle':
        button, action = 'middle', "middle click"
    elif signal == 'Right':
        button, action = 'right', "right click"
    else:
        return "Invalid signal", 400
    input_controller = get_input_controller()
    if input_controller is None:
        return jsonify({"status": "success", "action": "ignored",
                        "message": "Mouse control ignored."})
    input_controller.click(button)
    LogManager.log_console(f"Mouse performed {action}.")
    return jsonify({"status": "success", "action": action})
