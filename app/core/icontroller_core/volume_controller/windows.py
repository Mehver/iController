# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from icontroller_core.volume_controller.base import BaseVolumeController
from pycaw.pycaw import AudioUtilities
from comtypes import COMError, CoInitializeEx, COINIT_MULTITHREADED, CoUninitialize


class WindowsVolumeController(BaseVolumeController):
    def get_current_volume(self):
        return self._with_endpoint(
            lambda volume: volume.GetMasterVolumeLevelScalar() * 100
        )

    def set_volume(self, target_volume):
        def set_endpoint_volume(volume):
            volume.SetMute(0, None)
            volume.SetMasterVolumeLevelScalar(target_volume / 100, None)

        self._with_endpoint(set_endpoint_volume)

    @staticmethod
    def _with_endpoint(operation):
        initialized = False
        volume = None
        try:
            try:
                CoInitializeEx(COINIT_MULTITHREADED)
                initialized = True  # Both S_OK and S_FALSE own one balanced init.
            except (OSError, COMError) as error:
                code = getattr(error, "hresult", None)
                if code is None:
                    code = getattr(error, "winerror", None)
                if code is None and error.args:
                    code = error.args[0]
                if not isinstance(code, int) or code not in (-2147417850, 0x80010106):
                    raise
                # First-import comtypes may already have initialized STA here.
                # Borrow that apartment; do not uninitialize somebody else's init.
            volume = AudioUtilities.GetSpeakers().EndpointVolume
            return operation(volume)
        finally:
            try:
                if volume is not None:
                    release = getattr(volume, "Release", None)
                    if callable(release):
                        release()
            finally:
                if initialized:
                    CoUninitialize()
