# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from icontroller_core.input_controller.base import BaseInputController


class DesktopInputController(BaseInputController):
    """Desktop input provider backed by lazily imported pyautogui/pyperclip."""

    def get_screen_size(self):
        import pyautogui
        return pyautogui.size()

    def move_relative(self, x, y, duration=0):
        import pyautogui
        pyautogui.FAILSAFE = False
        pyautogui.moveRel(x, y, duration=duration, _pause=False)

    def move_to(self, x, y, duration=0):
        import pyautogui
        pyautogui.moveTo(x, y, duration=duration)

    def click(self, button):
        import pyautogui
        pyautogui.click(button=button)

    def scroll(self, steps):
        import pyautogui
        pyautogui.scroll(steps, _pause=False)

    def press(self, key):
        import pyautogui
        pyautogui.press(key)

    def write_text(self, text, interval=0.05):
        import pyautogui
        pyautogui.write(text, interval=interval)

    def hotkey(self, *keys):
        import pyautogui
        pyautogui.hotkey(*keys)

    def copy_to_clipboard(self, text):
        import pyperclip
        pyperclip.copy(text)
