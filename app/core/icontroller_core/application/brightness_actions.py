# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from dataclasses import dataclass
from enum import Enum, auto

from icontroller_core.brightness_controller.base import BrightnessUnsupportedError
from icontroller_core.infra.files.log_manager import LogManager


class BrightnessOutcome(Enum):
    OK = auto()
    NO_PROVIDER = auto()
    DEVICE_UNSUPPORTED = auto()
    INVALID = auto()
    FAILED = auto()


@dataclass(frozen=True)
class BrightnessResult:
    outcome: BrightnessOutcome
    brightness: int | float | None = None
    error: str | None = None


class BrightnessActions:
    def __init__(self, provider, execute):
        """Resolve and call the provider inside the callable passed to execute."""
        self._provider = provider
        self._execute = execute

    def _read(self):
        controller = self._provider()
        if controller is None:
            return BrightnessResult(BrightnessOutcome.NO_PROVIDER)
        return BrightnessResult(BrightnessOutcome.OK, brightness=controller.get_current_brightness())

    def _write(self, value):
        controller = self._provider()
        if controller is None:
            return BrightnessResult(BrightnessOutcome.NO_PROVIDER)
        controller.set_brightness(value)
        return BrightnessResult(BrightnessOutcome.OK)

    async def get(self) -> BrightnessResult:
        try:
            result = await self._execute(self._read)
            if result.outcome is BrightnessOutcome.OK:
                LogManager.log_console(f"Brightness obtain: {result.brightness}.")
            return result
        except BrightnessUnsupportedError:
            LogManager.log_console("Brightness control is not supported on this device.")
            return BrightnessResult(BrightnessOutcome.DEVICE_UNSUPPORTED)
        except Exception as error:
            LogManager.log_console(f"Brightness control error: {error}.")
            return BrightnessResult(BrightnessOutcome.FAILED, error=str(error))

    async def set(self, body: bytes) -> BrightnessResult:
        brightness = "Failed to get brightness."
        try:
            brightness = body.decode('utf-8')
            value = int(brightness)
            if not 0 <= value <= 100:
                raise ValueError("Brightness must be between 0 and 100.")
        except (UnicodeDecodeError, ValueError) as error:
            LogManager.log_console(f"Invalid brightness value received: {brightness}.")
            LogManager.log_console(f"Exception: {error}.")
            return BrightnessResult(BrightnessOutcome.INVALID)

        try:
            result = await self._execute(self._write, value)
            if result.outcome is BrightnessOutcome.OK:
                LogManager.log_console(f"Brightness set to: {value}.")
            return result
        except BrightnessUnsupportedError:
            LogManager.log_console("Brightness control is not supported on this device.")
            return BrightnessResult(BrightnessOutcome.DEVICE_UNSUPPORTED)
        except Exception as error:
            LogManager.log_console(f"Brightness control error: {error}.")
            return BrightnessResult(BrightnessOutcome.FAILED, error=str(error))
