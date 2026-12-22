# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Read-only application resources, independent of Qt and the working directory."""

from pathlib import Path
import sys


class ResourceUnavailableError(FileNotFoundError):
    pass


class ResourceResolver:
    def __init__(self, *, context, bundle_root=None):
        if context.packaging == 'pyinstaller':
            root = bundle_root if bundle_root is not None else getattr(sys, '_MEIPASS', None)
            if root is None or not Path(root).is_absolute():
                raise ResourceUnavailableError('PyInstaller requires an absolute bundle root (_MEIPASS).')
            self._frontend = Path(root) / 'app' / 'frontend' / 'build'
        else:
            self._frontend = Path(__file__).resolve().parents[3] / 'frontend' / 'build'

    def frontend_root(self, *, validate=True):
        if validate and not (self._frontend / 'index.html').is_file():
            raise ResourceUnavailableError(f'Frontend index.html not found in {self._frontend}. Build the frontend first.')
        return self._frontend
