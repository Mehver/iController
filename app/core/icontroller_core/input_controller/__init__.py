# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from icontroller_core.input_controller.base import BaseInputController


def get_input_controller(*, router=None) -> BaseInputController | None:
    from icontroller_core.environment import get_environment_router, UnsupportedFeature

    router = router if router is not None else get_environment_router()
    controller = router.resolve('input')
    if isinstance(controller, UnsupportedFeature):
        # Keep unsupported hosts explicit; initialization failures must still escape.
        from icontroller_core.infra.files.log_manager import LogManager
        LogManager.log_console(
            f"Input control ignored: {router.context.os_name}/{router.context.host} "
            "is not currently supported."
        )
        return None
    return controller
