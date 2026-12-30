# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""The explicit desktop feature table. All native imports stay inside factories."""

from .router import EnvironmentRouter, UnsupportedFeature


class UnsupportedVolume(UnsupportedFeature):
    def get_current_volume(self):
        self.require_supported()

    def set_volume(self, value):
        self.require_supported()


class UnsupportedBrightness(UnsupportedFeature):
    def get_current_brightness(self):
        self.require_supported()

    def set_brightness(self, value):
        self.require_supported()


class UnsupportedInput(UnsupportedFeature):
    def get_screen_size(self):
        self.require_supported()

    def move_relative(self, x, y, duration=0):
        self.require_supported()

    def move_to(self, x, y, duration=0):
        self.require_supported()

    def click(self, button):
        self.require_supported()

    def scroll(self, steps):
        self.require_supported()

    def press(self, key):
        self.require_supported()

    def write_text(self, text, interval=0.05):
        self.require_supported()

    def hotkey(self, *keys):
        self.require_supported()

    def copy_to_clipboard(self, text):
        self.require_supported()


class UnsupportedResources(UnsupportedFeature):
    def frontend_root(self, *, validate=True):
        self.require_supported()


def _unsupported_volume(*, context):
    return UnsupportedVolume('volume', context)


def _unsupported_brightness(*, context):
    return UnsupportedBrightness('brightness', context)


def _unsupported_input(*, context):
    return UnsupportedInput('input', context)


def _unsupported_resources(*, context):
    return UnsupportedResources('resources', context)


def _windows_volume(*, context):
    from icontroller_core.volume_controller.windows import WindowsVolumeController
    return WindowsVolumeController()


def _mac_volume(*, context):
    from icontroller_core.volume_controller.mac import MacVolumeController
    return MacVolumeController()


def _windows_brightness(*, context):
    from icontroller_core.brightness_controller.windows import WindowsBrightnessController
    return WindowsBrightnessController()


def _desktop_input(*, context):
    from icontroller_core.input_controller.desktop import DesktopInputController
    return DesktopInputController()


def _resources(*, context):
    from .resources import ResourceResolver
    return ResourceResolver(context=context)


def build_environment_router(context):
    router = EnvironmentRouter(context)
    router.register('volume', fallback=_unsupported_volume)
    router.register('brightness', fallback=_unsupported_brightness)
    router.register('input', fallback=_unsupported_input)
    router.register('resources', fallback=_unsupported_resources)
    # Explicit hosts prevent even a Windows preview from importing native code.
    for host in ('cli', 'qt_gui'):
        router.bind('volume', _windows_volume, os_name='Windows', host=host)
        router.bind('volume', _mac_volume, os_name='Darwin', host=host)
        router.bind('brightness', _windows_brightness, os_name='Windows', host=host)
        # pyautogui/pyperclip are cross-platform wrappers, so desktop hosts share
        # the same input provider on every OS; preview keeps the explicit fallback.
        router.bind('input', _desktop_input, host=host)
        router.bind('resources', _resources, host=host)
    # GUI overlay registration/lifetime stays with its existing Qt owner. The
    # same Windows controller manages hardware/Gamma/overlay fallback internally.
    return router.freeze()
