# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from icontroller_core.volume_controller.base import BaseVolumeController
from icontroller_core.infra.files.log_manager import LogManager


def get_volume_controller(*, router=None) -> BaseVolumeController | None:
    from icontroller_core.environment import get_environment_router, UnsupportedFeature

    router = router if router is not None else get_environment_router()
    controller = router.resolve('volume')
    if isinstance(controller, UnsupportedFeature):
        # Preserve the legacy HTTP ignored-success contract, not factory errors.
        LogManager.log_console(
            f"Volume control ignored: {router.context.os_name} is not currently supported."
        )
        return None
    return controller
