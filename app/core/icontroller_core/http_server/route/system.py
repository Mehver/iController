# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import jsonify
import platform
from icontroller_core.infra.files.log_manager import LogManager


async def get_system_info():
    """app.route('/api/system/info', methods=['GET'])(get_system_info)"""
    os_name = platform.system()
    LogManager.log_console(f"Get system platform: {os_name}.")
    # os_name = 'Windows'  # 测试值
    # os_name = 'Darwin'  # 测试值
    # os_version = platform.version()
    # os_arch = platform.architecture()
    # os_machine = platform.machine()
    # os_processor = platform.processor()
    return jsonify({
        "status": "success",
        "os": os_name,
    })
