# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

class BaseVolumeController:
    def get_current_volume(self):
        raise NotImplementedError("This method is not implemented.")

    def set_volume(self, target_volume):
        raise NotImplementedError("This method is not implemented.")
