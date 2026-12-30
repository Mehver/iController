# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import platform

def get_platform():
    return platform.system()

def is_mac():
    return get_platform() == "Darwin"
