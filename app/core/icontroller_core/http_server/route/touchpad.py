# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import current_app, jsonify, request

from icontroller_core.application.input_actions import InputOutcome


async def touchpad():
    outcome = current_app.input_actions.touchpad(await request.get_data())
    if outcome is InputOutcome.IGNORED:
        return jsonify({"status": "success", "message": "Touchpad control ignored."})
    return jsonify({"status": "success", "message": "Touchpad request is being processed."})


async def touchpad_reposition():
    outcome = current_app.input_actions.reposition()
    if outcome is InputOutcome.IGNORED:
        return jsonify({"status": "success", "message": "Touchpad control ignored."})
    return jsonify({"status": "success", "message": "Touchpad has been repositioned."})
