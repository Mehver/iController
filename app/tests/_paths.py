# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from pathlib import Path

APP = Path(__file__).resolve().parents[1]
CORE = APP / 'core'
CORE_UI = APP / 'core_ui'
BUILD_DESKTOP = APP / 'build_desktop'


def source_path(relative):
    root = CORE_UI if relative.startswith('icontroller_desktop/') else CORE
    return root / relative
