# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

BUILD_DESKTOP = Path(SPECPATH).resolve().parent
APP = BUILD_DESKTOP.parent
CORE = APP / 'core'
CORE_UI = APP / 'core_ui'

a = Analysis(
    [str(CORE / 'iController.py')],
    pathex=[str(CORE), str(CORE_UI)],
    binaries = [],
    datas = [
        (str(APP / 'frontend' / 'build'), 'app/frontend/build/'),
        (str(CORE / 'icontroller_core'), 'icontroller_core/'),
        (str(CORE / 'icontroller_cli'), 'icontroller_cli/'),
        (str(CORE_UI / 'icontroller_desktop'), 'icontroller_desktop/')
    ],
    hiddenimports = ['PySide6.QtCore', 'PySide6.QtGui', 'PySide6.QtWidgets', 'PySide6.QtNetwork'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(BUILD_DESKTOP / 'hooks' / 'host_gui.py')],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='iController',
    debug=False,
    bootloader_ignore_signals=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(APP.parent / 'docs' / 'icon' / '256a.ico')],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='iController',
)
