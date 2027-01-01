# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import current_app, jsonify, request

from icontroller_core.application.input_actions import InputOutcome, TextOutcome


async def keyboard_buttons():
    result = current_app.input_actions.keyboard_buttons(await request.get_data())
    if result.outcome is InputOutcome.INVALID:
        return "Invalid signal", 400
    if result.outcome is InputOutcome.IGNORED:
        return jsonify({"status": "success", "action": "ignored", "message": "Keyboard control ignored."})
    return jsonify({"status": "success", "action": result.action})


def _text_response(outcome, ignored_message):
    if outcome is TextOutcome.IGNORED:
        return jsonify({"status": "success", "message": ignored_message})
    if outcome is TextOutcome.SENT:
        return jsonify({"status": "success", "message": "Text has been sent successfully."})
    if outcome is TextOutcome.PASTED:
        return jsonify({"status": "success", "message": "Text has been pasted successfully."})
    if outcome is TextOutcome.PASTE_FAILED:
        return jsonify({"status": "error", "message": "An error occurred while pasting text."}), 500
    return jsonify({"status": "error", "message": "An error occurred while sending text."}), 500


async def keyboard_typewriting():
    outcome = current_app.input_actions.keyboard_typewriting(await request.get_data())
    return _text_response(outcome, "Keyboard typewriting ignored.")


async def keyboard_pastetext():
    outcome = current_app.input_actions.keyboard_pastetext(await request.get_data())
    return _text_response(outcome, "Keyboard paste text ignored.")
