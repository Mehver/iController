# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import struct
from dataclasses import dataclass
from enum import Enum, auto

from icontroller_core.infra.files.config import Config
from icontroller_core.infra.files.log_manager import LogManager


class InputOutcome(Enum):
    OK = auto()
    IGNORED = auto()
    INVALID = auto()


@dataclass(frozen=True)
class InputResult:
    outcome: InputOutcome
    action: str | None = None
    steps: int | None = None


class TextOutcome(Enum):
    IGNORED = auto()
    SENT = auto()
    PASTED = auto()
    SEND_FAILED = auto()
    PASTE_FAILED = auto()


class InputActions:
    def __init__(self, provider, submit_background, *, os_name: str):
        """submit_background(callable, *args) submits work without awaiting it."""
        self._provider = provider
        self._submit_background = submit_background
        self._os_name = os_name

    def touchpad(self, body: bytes) -> InputOutcome:
        controller = self._provider()
        if controller is None:
            return InputOutcome.IGNORED
        self._submit_background(self._move_touchpad, body, controller)
        return InputOutcome.OK

    @staticmethod
    def _move_touchpad(body, controller):
        x_percentage, y_percentage = struct.unpack('<ff', body)
        width, height = controller.get_screen_size()
        if x_percentage != 0 or y_percentage != 0:
            x_move = (x_percentage / 100.0) * width * Config.Control.TPad_SENSITIVITY * 0.06
            y_move = (y_percentage / 100.0) * height * Config.Control.TPad_SENSITIVITY * 0.06
            controller.move_relative(x_move, y_move, duration=0)
            LogManager.log_console(f"Touchpad received coordinates: x={x_percentage:07.2f}%, y={y_percentage:07.2f}%.")

    def reposition(self) -> InputOutcome:
        controller = self._provider()
        if controller is None:
            return InputOutcome.IGNORED
        controller.move_to(controller.get_screen_size()[0] / 2,
                           controller.get_screen_size()[1] / 2, duration=0.25)
        LogManager.log_console("Touchpad has been repositioned to the center of the screen.")
        return InputOutcome.OK

    def mouse_button(self, body: bytes) -> InputResult:
        return self._button(body, {'Left': 'left', 'Middle': 'middle', 'Right': 'right'}, 'Mouse', click=True)

    def dpad(self, body: bytes) -> InputResult:
        return self._button(body, {'DUp': 'up', 'DLeft': 'left', 'DDown': 'down', 'DRight': 'right'}, 'D-Pad')

    def keyboard_buttons(self, body: bytes) -> InputResult:
        return self._button(body, {'Backspace': 'backspace', 'Enter': 'enter'}, 'Keyboard')

    def _button(self, body, signals, label, *, click=False):
        key = signals.get(body.decode('utf-8'))
        if key is None:
            return InputResult(InputOutcome.INVALID)
        controller = self._provider()
        if controller is None:
            return InputResult(InputOutcome.IGNORED)
        if click:
            controller.click(key)
            action = f"{key} click"
        else:
            controller.press(key)
            action = f"press {key}"
        LogManager.log_console(f"{label} performed {action}.")
        return InputResult(InputOutcome.OK, action=action)

    def mouse_wheel(self, body: bytes) -> InputResult:
        # The old request.get_data(as_text=True) decoded strictly before the try.
        raw_data = body.decode('utf-8').strip()
        try:
            steps = int(round(int(raw_data) ** 5 * Config.Control.MWheel_SENSITIVITY
                              + Config.Control.MWheel_CONSTANT))
            controller = self._provider()
            if controller is None:
                return InputResult(InputOutcome.IGNORED)
            controller.scroll(steps)
            LogManager.log_console(f"Mouse wheel scrolled {steps} steps.")
            return InputResult(InputOutcome.OK, steps=steps)
        except ValueError as e:
            LogManager.log_console(f"Error converting data to int: {e}")
            return InputResult(InputOutcome.INVALID)

    @staticmethod
    def _text_for_log(text):
        return f'"{text}"' if Config.Log.KEYBOARD_TEXT_LOG else f"[length={len(text)}]"

    def keyboard_typewriting(self, body: bytes) -> TextOutcome:
        text = body.decode('utf-8')
        text_payload = self._text_for_log(text)
        try:
            controller = self._provider()
            if controller is None:
                return TextOutcome.IGNORED
            controller.write_text(text, interval=0.05)
            LogManager.log_console(f"Keyboard typewriting: {text_payload}.")
            return TextOutcome.SENT
        except Exception as e:
            LogManager.log_console(f"Keyboard typewriting error after input {text_payload}: {e}.")
            return TextOutcome.SEND_FAILED

    def keyboard_pastetext(self, body: bytes) -> TextOutcome:
        text = body.decode('utf-8')
        text_payload = self._text_for_log(text)
        if self._os_name not in ('Windows', 'Darwin'):
            LogManager.log_console(f"Keyboard paste text ignored: {self._os_name} is not currently supported.")
            return TextOutcome.IGNORED

        try:
            controller = self._provider()
            if controller is None:
                return TextOutcome.IGNORED
            if self._os_name == 'Windows':
                controller.copy_to_clipboard(text)
                controller.hotkey('ctrl', 'v')
                LogManager.log_console(f"Keyboard paste text: {text_payload}.")
                return TextOutcome.PASTED
            controller.write_text(text, interval=0.05)
            return TextOutcome.SENT
        except Exception as e:
            LogManager.log_console(f"Keyboard paste text error after input {text_payload}: {e}.")
            return TextOutcome.PASTE_FAILED if self._os_name == 'Windows' else TextOutcome.SEND_FAILED
