# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from icontroller_core.environment import get_environment_context, get_environment_router


class PyInstallerContext:
    """Compatibility facade: explicit host facts and routed read-only resources.

    Inspecting build/host does not configure the process, so source startup can
    still select CLI or GUI. Resource access requires the selected router.
    """

    def __init__(self, *, router=None):
        self._router = router

    @property
    def context(self):
        return self._router.context if self._router is not None else get_environment_context()

    @property
    def bundled(self):
        return self.context.packaging == 'pyinstaller'

    @property
    def mode(self):
        # Keep the facade's historical spelling; EnvContext uses qt_gui.
        host = self.context.host
        return 'gui' if host == 'qt_gui' else host

    def frontend_resource_path(self):
        router = self._router if self._router is not None else get_environment_router()
        return str(router.resolve('resources').frontend_root())

    def check_build(self):
        return self.bundled

    def is_cli(self) -> bool:
        return self.mode == "cli"

    def is_gui(self) -> bool:
        return self.mode == "gui"
