# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import current_app, jsonify, request

from icontroller_core.application.input_actions import InputOutcome


async def dpad():
    result = current_app.input_actions.dpad(await request.get_data())
    if result.outcome is InputOutcome.INVALID:
        return "Invalid signal", 400
    if result.outcome is InputOutcome.IGNORED:
        return jsonify({"status": "success", "action": "ignored", "message": "D-Pad control ignored."})
    return jsonify({"status": "success", "action": result.action})
