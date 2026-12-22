# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import ipaddress
import re
import secrets
from urllib.parse import urlsplit

from quart import request


def pairing_url(bind: str, token: str, lan_ip: str | None = None) -> str | None:
    host, _, port = bind.rpartition(':')
    if host == '0.0.0.0':
        if not lan_ip:
            return None
        host = lan_ip
    return f'http://{host}:{port}/#pair={token}'


def request_origin():
    """Validate Host against the accepted connection, not DNS or forwarded headers."""
    hosts = request.headers.getlist('Host')
    server = request.scope.get('server')
    defaults = {'http': 80, 'https': 443}
    default_port = defaults.get(request.scheme)
    if len(hosts) != 1 or not server or default_port is None:
        return None
    try:
        address = ipaddress.ip_address(server[0])
    except ValueError:
        return None
    port = server[1]
    if address.is_unspecified or address.is_multicast or not isinstance(port, int):
        return None
    host = hosts[0].lower()
    names = [str(address) if address.version == 4 else f'[{address}]']
    if address.is_loopback:
        names.append('localhost')
    for name in names:
        authority = f'{name}:{port}'
        if port == default_port and host in (name, authority):
            return f'{request.scheme}://{name}'
        if host == authority:
            return f'{request.scheme}://{authority}'
    return None


def same_origin(origin):
    origins = request.headers.getlist('Origin')
    referrers = request.headers.getlist('Referer')
    sites = request.headers.getlist('Sec-Fetch-Site')
    if (origins and origins != [origin]) or len(referrers) > 1:
        return False
    if sites and sites not in (['same-origin'], ['none']):
        return False
    if referrers:
        try:
            referrer = urlsplit(referrers[0])
        except ValueError:
            return False
        if f'{referrer.scheme}://{referrer.netloc}' != origin:
            return False
    return True


def protect(app):
    token = secrets.token_urlsafe(32)
    app.extensions['pairing_token'] = token

    @app.before_request
    async def check_access():
        origin = request_origin()
        if origin is None:
            return {'error': 'Unrecognized Host'}, 403
        if not is_api():
            return None
        if not same_origin(origin) or request.method == 'OPTIONS':
            return {'error': 'Cross-origin access is not supported'}, 403

        headers = request.headers.getlist('Authorization')
        match = (re.fullmatch(r'Bearer ([A-Za-z0-9_-]{43})', headers[0], re.IGNORECASE | re.ASCII)
                 if len(headers) == 1 else None)
        if match is None or not secrets.compare_digest(match[1], token):
            return {'error': 'Pairing required'}, 401, {'WWW-Authenticate': 'Bearer realm="iController"'}

        # Existing wire formats are intentional (raw text / binary touchpad).
        # The required Authorization header already makes browser writes non-simple.
        if request.method == 'POST':
            expected = {'/api/touchpad': 'application/octet-stream',
                        '/api/touchpad/reposition': ''}.get(request.path, 'text/plain')
            if len(request.headers.getlist('Content-Type')) > 1 or request.mimetype != expected:
                return {'error': 'Unsupported control payload type'}, 415
        return None

    @app.after_request
    async def response_policy(response):
        # no-referrer can cause browsers to serialize Origin as null on POST.
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Content-Security-Policy'] = (
            "frame-ancestors 'none'; base-uri 'none'; script-src 'self'; connect-src 'self'"
        )
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        if is_api() or request.path in ('/', '/index.html'):
            response.headers['Cache-Control'] = 'no-store'
        return response


def is_api():
    return request.path == '/api' or request.path.startswith('/api/')
