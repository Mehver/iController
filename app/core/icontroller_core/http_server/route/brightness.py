# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import current_app, jsonify, request

from icontroller_core.application.brightness_actions import BrightnessOutcome


def _device_unsupported():
    return jsonify({"status": "error", "message": "Brightness control is not supported on this device."})


async def brightness_get():
    result = await current_app.brightness_actions.get()
    if result.outcome is BrightnessOutcome.OK:
        return jsonify({"status": "success", "brightness": result.brightness})
    if result.outcome is BrightnessOutcome.NO_PROVIDER:
        return jsonify({"status": "success", "brightness": 0, "message": "Brightness control ignored."})
    if result.outcome is BrightnessOutcome.DEVICE_UNSUPPORTED:
        return _device_unsupported()
    return jsonify({"status": "error", "message": f"An error ({result.error}) occurred while reading brightness."})


async def brightness_set():
    result = await current_app.brightness_actions.set(await request.get_data())
    if result.outcome is BrightnessOutcome.OK:
        return jsonify({"status": "success", "message": "Brightness has been set successfully."})
    if result.outcome is BrightnessOutcome.NO_PROVIDER:
        return jsonify({"status": "success", "message": "Brightness control ignored."})
    if result.outcome is BrightnessOutcome.INVALID:
        return jsonify({"status": "error", "message": "Invalid brightness value."})
    if result.outcome is BrightnessOutcome.DEVICE_UNSUPPORTED:
        return _device_unsupported()
    return jsonify({"status": "error", "message": f"An error ({result.error}) occurred while setting brightness."})
