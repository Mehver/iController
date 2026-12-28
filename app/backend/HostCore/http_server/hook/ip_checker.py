# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import ipaddress

from quart import request, abort
from HostCore.infra.files.config import Config


def _matches(client_ip, entries):
    if client_ip in entries:
        return True
    if 'localhost' in entries:
        try:
            address = ipaddress.ip_address(client_ip)
        except (TypeError, ValueError):
            return False
        # "localhost" means only the exact IPv4/IPv6 loopback hosts, not all of 127.0.0.0/8.
        return address in (ipaddress.ip_address('127.0.0.1'), ipaddress.ip_address('::1'))
    return False


async def ip_checker():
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
