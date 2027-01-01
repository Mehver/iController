# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import current_app, jsonify, request
from icontroller_core.application.volume_actions import VolumeOutcome


async def volume_get():
    """app.route('/api/volume/get', methods=['GET'])(volume_get)"""
    result = await current_app.volume_actions.get()
    if result.outcome is VolumeOutcome.OK:
        return jsonify({"status": "success", "volume": result.volume})
    if result.outcome is VolumeOutcome.UNSUPPORTED:
        return jsonify({"status": "success", "volume": 0, "message": "Volume control ignored."})
    return jsonify({
        "status": "error",
        "message": f"An error ({result.error}) occurred while reading volume."
    })


async def volume_set():
    """app.route('/api/volume/set', methods=['POST'])(volume_set)"""
    result = await current_app.volume_actions.set(await request.get_data())
    if result.outcome is VolumeOutcome.INVALID:
        return jsonify({"status": "error", "message": "Invalid volume value."})
    if result.outcome is VolumeOutcome.UNSUPPORTED:
        return jsonify({"status": "success", "message": "Volume control ignored."})
    if result.outcome is VolumeOutcome.OK:
        return jsonify({"status": "success", "message": "Volume has been set successfully."})
    return jsonify({
        "status": "error",
        "message": f"An error ({result.error}) occurred while setting volume."
    })
