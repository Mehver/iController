# SPDX-License-Identifier: BSD-3-Clause
"""PyInstaller runtime hook: declare build intent without importing Qt."""
import sys

sys._icontroller_host = 'qt_gui'
