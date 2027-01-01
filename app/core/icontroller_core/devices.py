# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
from ipaddress import ip_address
from threading import Lock
from time import time_ns


class DeviceHistory:
    def __init__(self):
        self._lock = Lock()
        self._rows = {}

    def record(self, peer):
        try:
            ip_address(peer)
            ip = peer  # Access rules distinguish literal IPv6 spellings.
        except ValueError:
            return
        with self._lock:
            count, _ = self._rows.get(ip, (0, 0))
            self._rows[ip] = count + 1, time_ns()

    def snapshot(self):
        with self._lock:
            return self._rows.copy()


history = DeviceHistory()
LOOPBACKS = ('127.0.0.1', '::1')


def matches(client_ip, entries):
    if client_ip in entries:
        return True
    if 'localhost' not in entries:
        return False
    try:
        return str(ip_address(client_ip)) in LOOPBACKS
    except (TypeError, ValueError):
        return False


def mark_device(config, ip, black: bool | None):
    """Move an IP to one list, or remove it from both when black is None."""
    canonical = str(ip_address(ip))
    http = config.HttpServer
    old = http.IP_BLACKLIST, http.IP_WHITELIST

    def without(entries):
        result = []
        for entry in entries:
            if entry == 'localhost' and canonical in LOOPBACKS:
                result.extend(other for other in LOOPBACKS if other != canonical)
            elif entry != ip:
                result.append(entry)
        return result

    lists = [without(entries) for entries in old]
    if black is not None:
        lists[0 if black else 1].append(ip)
    http.IP_BLACKLIST, http.IP_WHITELIST = lists
    try:
        config.save()
    except Exception:
        http.IP_BLACKLIST, http.IP_WHITELIST = old
        raise
