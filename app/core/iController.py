# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

VERSION = "v0.8.5"

from pathlib import Path
import sys

from icontroller_core.utils.pyinstaller_context import PyInstallerContext
from icontroller_core.environment import configure_environment

def run_cli():
    configure_environment(host='cli')
    try:
        from icontroller_cli import HostDesktopCLI
        HostDesktopCLI(VERSION)
    except ImportError as e:
        print(f"【Error】 Cannot import icontroller_cli: {e}")

def run_gui():
    configure_environment(host='qt_gui')
    if not getattr(sys, 'frozen', False):
        gui_root = str(Path(__file__).resolve().parents[1] / 'core_ui')
        if gui_root not in sys.path:
            sys.path.insert(0, gui_root)
    try:
        from icontroller_desktop import HostDesktopGUI
        HostDesktopGUI(VERSION)
    except ImportError as e:
        print(f"【Error】 Cannot import icontroller_desktop: {e}")

def main():
    context = PyInstallerContext()
    if context.check_build():
        if context.is_cli():
            run_cli()
        elif context.is_gui():
            run_gui()
        else:
            raise RuntimeError('The frozen entrypoint must select cli or qt_gui.')
    else:
        print("This program is not built but in dev mode.")
        print("Two options are available:")
        print("【1】 Run CLI version")
        print("【2】 Run GUI version")
        while True:
            choice = (input("Select 1/2 (default: 1) > ").strip() or "1")
            if choice in {"1", "2"}:
                break
            print("Invalid selection. Please enter 1 or 2.")
        if choice == "1":
            run_cli()
        elif choice == "2":
            run_gui()

if __name__ == "__main__":
    main()
