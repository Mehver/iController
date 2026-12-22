# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Environment facts only: no optional imports or capability probes."""

from dataclasses import dataclass
import platform
import sys
from typing import Literal


@dataclass(frozen=True)
class EnvContext:
    os_name: str
    host: Literal['cli', 'qt_gui', 'preview']
    packaging: Literal['source', 'pyinstaller']

    def __post_init__(self):
        if not isinstance(self.os_name, str) or not self.os_name:
            raise ValueError('os_name must be a nonempty string.')
        if self.host not in ('cli', 'qt_gui', 'preview'):
            raise ValueError(f'Unknown host: {self.host!r}')
        if self.packaging not in ('source', 'pyinstaller'):
            raise ValueError(f'Unknown packaging: {self.packaging!r}')


def detect_environment(*, host=None):
    """Entrypoints pass host explicitly; unmarked bundles safely default to CLI."""
    bundled = bool(getattr(sys, 'frozen', False))
    if host is None:
        host = getattr(sys, '_icontroller_host', 'cli') if bundled else 'cli'
    return EnvContext(platform.system(), host, 'pyinstaller' if bundled else 'source')
