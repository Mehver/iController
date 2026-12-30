# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

class BaseInputController:
    def get_screen_size(self):
        raise NotImplementedError("This method is not implemented.")

    def move_relative(self, x, y, duration=0):
        raise NotImplementedError("This method is not implemented.")

    def move_to(self, x, y, duration=0):
        raise NotImplementedError("This method is not implemented.")

    def click(self, button):
        raise NotImplementedError("This method is not implemented.")

    def scroll(self, steps):
        raise NotImplementedError("This method is not implemented.")

    def press(self, key):
        raise NotImplementedError("This method is not implemented.")

    def write_text(self, text, interval=0.05):
        raise NotImplementedError("This method is not implemented.")

    def hotkey(self, *keys):
        raise NotImplementedError("This method is not implemented.")

    def copy_to_clipboard(self, text):
        raise NotImplementedError("This method is not implemented.")
