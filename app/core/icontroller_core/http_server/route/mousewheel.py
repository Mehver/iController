# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import request, jsonify
from icontroller_core.infra.files.config import Config
from icontroller_core.infra.files.log_manager import LogManager
from icontroller_core.input_controller import get_input_controller


async def mousewheel():
    """app.route('/api/mousewheel', methods=['POST'])(mousewheel)"""
    raw_data = (await request.get_data(as_text=True)).strip()
    try:
        wheel_amount = int(raw_data)
        wheel_amount = wheel_amount * wheel_amount * wheel_amount * wheel_amount * wheel_amount
        wheel_amount = int(round(
            wheel_amount * Config.Control.MWheel_SENSITIVITY
            + Config.Control.MWheel_CONSTANT
        ))
        input_controller = get_input_controller()
        if input_controller is None:
            return jsonify({"status": "success", "steps": 0,
                            "message": "Mouse wheel control ignored."})
        input_controller.scroll(wheel_amount)
        LogManager.log_console(f"Mouse wheel scrolled {wheel_amount} steps.")
        return jsonify({"status": "success", "steps": wheel_amount})
    except ValueError as e:
        LogManager.log_console(f"Error converting data to int: {e}")
        return jsonify({"status": "error", "message": "Invalid data format"}), 400
