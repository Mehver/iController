# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from dataclasses import dataclass


@dataclass(frozen=True)
class ServerState:
    url: str = ""
    bind: str = ""
    running: bool = False
    phase: str = 'stopped'
    error: str = ''
    request_id: int = 0
