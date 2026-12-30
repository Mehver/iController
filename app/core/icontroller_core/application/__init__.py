# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Platform-independent application state shared by CLI and GUI entrypoints."""

from .server_state import ServerState
from .service_apply import ServiceApply

__all__ = ['ServerState', 'ServiceApply']
