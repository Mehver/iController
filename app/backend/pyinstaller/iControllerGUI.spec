# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all
from pathlib import Path
qt_datas, qt_binaries, qt_hiddenimports = collect_all("PySide6")

a = Analysis(
    ['../iController.py'],
    pathex=['..'],
    binaries = qt_binaries + [],
    datas = qt_datas + [
        ('../../../app/frontend/build', 'app/frontend/build/'),
        ('../HostCore', 'HostCore/'),
        ('../HostDesktopCLI', 'HostDesktopCLI/'),
        ('../HostDesktopGUI', 'HostDesktopGUI/')
    ],
    hiddenimports = qt_hiddenimports + [],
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
