# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import asyncio
from icontroller_core.environment import configure_environment

def HostDesktopCLI(version='dev'):
    configure_environment(host='cli')
    from hypercorn.config import Config as HypercornConfig
    from hypercorn.asyncio import serve
    from icontroller_core.control_warmup import warmup_controls
    from icontroller_core.http_server import HttpServer
    from icontroller_core.http_server.access import control_url
    from icontroller_core.infra.files.config import Config
    from icontroller_core.utils.pyinstaller_context import PyInstallerContext
    from icontroller_core.utils.check_ip import check_ip
    from icontroller_cli.get_address import get_address
    from icontroller_cli.cli_logo import cli_logo
    from icontroller_cli.cli_qrcode import url_to_qrcode_print

    print(cli_logo(version))
    Config.init()
    warmup_controls()
    host_ip_address = get_address()
    static_folder = PyInstallerContext().frontend_resource_path()
    app = HttpServer(static_folder)
    lan_ip = None
    if host_ip_address.startswith('0.0.0.0:'):
        try:
            lan_ip = check_ip()
        except Exception:
            pass  # The QR output explains how to select an address.
    url_to_qrcode_print(control_url(host_ip_address, lan_ip))
    hypercorn_config = HypercornConfig()
    hypercorn_config.bind = [host_ip_address]
    asyncio.run(serve(app, hypercorn_config))
