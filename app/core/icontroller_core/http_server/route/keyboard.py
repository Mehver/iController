# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import jsonify, request
import platform
from icontroller_core.infra.files.log_manager import LogManager
from icontroller_core.infra.files.config import Config
from icontroller_core.input_controller import get_input_controller


def keyboard_log_text_payload(text):
    if Config.Log.KEYBOARD_TEXT_LOG:
        return f"\"{text}\""
    return f"[length={len(text)}]"


async def keyboard_buttons():
    """app.route('/api/keyboard/buttons', methods=['POST'])(keyboard_buttons)"""
    signal = (await request.get_data()).decode('utf-8')
    if signal == 'Backspace':
        key, action = 'backspace', "press backspace"
    elif signal == 'Enter':
        key, action = 'enter', "press enter"
    else:
        return "Invalid signal", 400
    input_controller = get_input_controller()
    if input_controller is None:
        return jsonify({"status": "success", "action": "ignored",
                        "message": "Keyboard control ignored."})
    input_controller.press(key)
    LogManager.log_console(f"Keyboard performed {action}.")
    return jsonify({"status": "success", "action": action})


async def keyboard_typewriting():
    """app.route('/api/keyboard/typewriting', methods=['POST'])(keyboard_typewriting)"""
    text = (await request.get_data()).decode('utf-8')
    text_payload = keyboard_log_text_payload(text)
    try:
        input_controller = get_input_controller()
        if input_controller is None:
            return jsonify({"status": "success", "message": "Keyboard typewriting ignored."})
        input_controller.write_text(text, interval=0.05)
        LogManager.log_console(f"Keyboard typewriting: {text_payload}.")
        return jsonify({"status": "success", "message": "Text has been sent successfully."})
    except Exception as e:
        LogManager.log_console(f"Keyboard typewriting error after input {text_payload}: {e}.")
        return jsonify({"status": "error", "message": "An error occurred while sending text."}), 500


async def keyboard_pastetext():
    """app.route('/api/keyboard/pastetext', methods=['POST'])(keyboard_pastetext)"""
    text = (await request.get_data()).decode('utf-8')
    text_payload = keyboard_log_text_payload(text)
    os_name = platform.system()
    if os_name == 'Windows':
        try:
            input_controller = get_input_controller()
            if input_controller is None:
                return jsonify({"status": "success", "message": "Keyboard paste text ignored."})
            input_controller.copy_to_clipboard(text)
            input_controller.hotkey('ctrl', 'v')
            LogManager.log_console(f"Keyboard paste text: {text_payload}.")
            return jsonify({"status": "success", "message": "Text has been pasted successfully."})
        except Exception as e:
            LogManager.log_console(f"Keyboard paste text error after input {text_payload}: {e}.")
            return jsonify({"status": "error", "message": "An error occurred while pasting text."}), 500
    elif os_name == 'Darwin':
        try:
            input_controller = get_input_controller()
            if input_controller is None:
                return jsonify({"status": "success", "message": "Keyboard paste text ignored."})
            input_controller.write_text(text, interval=0.05)
            return jsonify({"status": "success", "message": "Text has been sent successfully."})
        except Exception as e:
            LogManager.log_console(f"Keyboard paste text error after input {text_payload}: {e}.")
            return jsonify({"status": "error", "message": "An error occurred while sending text."}), 500
    else:
        # TODO: Add paste text support for other operating systems.
        LogManager.log_console(
            f"Keyboard paste text ignored: {os_name} is not currently supported."
        )
        return jsonify({"status": "success", "message": "Keyboard paste text ignored."})
