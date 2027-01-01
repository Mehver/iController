# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import current_app, jsonify, request

from icontroller_core.application.input_actions import InputOutcome


async def mouse_wheel():
    result = current_app.input_actions.mouse_wheel(await request.get_data())
    if result.outcome is InputOutcome.INVALID:
        return jsonify({"status": "error", "message": "Invalid data format"}), 400
    if result.outcome is InputOutcome.IGNORED:
        return jsonify({"status": "success", "steps": 0, "message": "Mouse wheel control ignored."})
    return jsonify({"status": "success", "steps": result.steps})
