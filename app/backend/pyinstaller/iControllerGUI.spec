# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

a = Analysis(
    ['../iController.py'],
    pathex=['..'],
    binaries = [],
    datas = [
        ('../../../app/frontend/build', 'app/frontend/build/'),
        ('../HostCore', 'HostCore/'),
        ('../HostDesktopCLI', 'HostDesktopCLI/'),
        ('../HostDesktopGUI', 'HostDesktopGUI/')
    ],
    hiddenimports = ['PySide6.QtCore', 'PySide6.QtGui', 'PySide6.QtWidgets', 'PySide6.QtNetwork'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(Path(SPECPATH) / 'host_gui.py')],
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
    icon=['../../../docs/icon/256a.ico'],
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
