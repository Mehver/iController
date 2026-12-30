# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Pure bind-host, listen-port and IP-list validation rules shared by CLI and GUI."""

import ipaddress


def is_valid_ipv4(text: str) -> bool:
    """合法的 IPv4 绑定地址（排除组播地址），与 CLI 的校验规则一致。"""
    try:
        ip = ipaddress.ip_address(text.strip())
        return ip.version == 4 and not ip.is_multicast
    except ValueError:
        return False


def is_valid_bind_host(text: str) -> bool:
    return text.strip().lower() == 'localhost' or is_valid_ipv4(text)


def parse_ip_list(text: str):
    """解析“每行一个 IP”的文本，返回 (ip 列表, 第一个非法行或 None)。"""
    ips = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line == 'localhost':
            ips.append(line)
            continue
        try:
            ipaddress.ip_address(line)
        except ValueError:
            return ips, line
        ips.append(line)
    return ips, None


def is_valid_listen_port(port) -> bool:
    return type(port) is int and 1 <= port <= 65534
