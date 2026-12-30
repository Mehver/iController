# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from quart import request, abort
from icontroller_core.devices import history, matches as _matches
from icontroller_core.infra.files.config import Config


async def ip_checker():
    history.record(request.remote_addr)
    if (request.method, request.path, request.endpoint) in {
        ('GET', '/register', 'register_page'), ('GET', '/register.js', 'register_script'),
        ('POST', '/api/register', 'register_device'),
    }:
        return
    policy = Config.HttpServer.active
    client_ip = request.remote_addr
    if policy.ip_check_mode == "blacklist":
        if _matches(client_ip, policy.ip_blacklist):
            print(f"IP denied: {client_ip} (blacklisted)")
            abort(403)
    elif policy.ip_check_mode == "whitelist":
        if not _matches(client_ip, policy.ip_whitelist):
            print(f"IP denied: {client_ip} (not whitelisted)")
            abort(403)
    else:
        print("Invalid IP check mode, please check the configuration file.")
        abort(500)
