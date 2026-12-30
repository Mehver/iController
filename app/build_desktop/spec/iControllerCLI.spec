# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

BUILD_DESKTOP = Path(SPECPATH).resolve().parent
APP = BUILD_DESKTOP.parent
CORE = APP / 'core'

a = Analysis(
    [str(CORE / 'iController.py')],
    pathex=[str(CORE)],
    binaries=[],
    datas=[
        (str(APP / 'frontend' / 'build'), 'app/frontend/build/'),
        (str(CORE / 'icontroller_core'), 'icontroller_core/'),
        (str(CORE / 'icontroller_cli'), 'icontroller_cli/')
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(BUILD_DESKTOP / 'hooks' / 'host_cli.py')],
    excludes=['PySide6', 'icontroller_desktop'],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='iController',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(APP.parent / 'docs' / 'icon' / '256a.ico')],
)
