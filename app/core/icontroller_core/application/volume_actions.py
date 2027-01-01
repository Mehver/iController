# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from dataclasses import dataclass
from enum import Enum, auto

from icontroller_core.infra.files.log_manager import LogManager


class VolumeOutcome(Enum):
    OK = auto()
    UNSUPPORTED = auto()
    INVALID = auto()
    FAILED = auto()


@dataclass(frozen=True)
class VolumeResult:
    outcome: VolumeOutcome
    volume: int | float | None = None
    error: str | None = None


class VolumeActions:
    def __init__(self, provider, execute):
        """Await execute(sync_callable, *args); resolve the provider inside that callable.

        The provider returns None only for unsupported control. Neither the
        controller nor its device handles are stored on this app-scoped object.
        """
        self._provider = provider
        self._execute = execute

    def _read(self):
        controller = self._provider()
        if controller is None:
            return VolumeResult(VolumeOutcome.UNSUPPORTED)
        return VolumeResult(VolumeOutcome.OK, volume=controller.get_current_volume())

    def _write(self, value):
        controller = self._provider()
        if controller is None:
            return VolumeResult(VolumeOutcome.UNSUPPORTED)
        controller.set_volume(value)
        return VolumeResult(VolumeOutcome.OK)

    async def get(self) -> VolumeResult:
        try:
            result = await self._execute(self._read)
            if result.outcome is VolumeOutcome.OK:
                LogManager.log_console(f"Volume obtain: {int(result.volume)}.")
            return result
        except Exception as e:
            LogManager.log_console(f"Error: {e}.")
            return VolumeResult(VolumeOutcome.FAILED, error=str(e))

    async def set(self, body: bytes) -> VolumeResult:
        volume = "Failed to get volume."
        try:
            volume = body.decode('utf-8')
            volume_value = int(volume)
        except (UnicodeDecodeError, ValueError) as e:
            LogManager.log_console(f"Invalid volume value received: {volume}.")
            LogManager.log_console(f"Exception: {e}.")
            return VolumeResult(VolumeOutcome.INVALID)

        try:
            result = await self._execute(self._write, volume_value)
            if result.outcome is VolumeOutcome.OK:
                LogManager.log_console(f"Volume set to: {volume}.")
            return result
        except Exception as e:
            LogManager.log_console(f"Volume control error: {e}.")
            return VolumeResult(VolumeOutcome.FAILED, error=str(e))
