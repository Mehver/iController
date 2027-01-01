# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from ._paths import CORE, CORE_UI

sys.path[:0] = [str(root) for root in (CORE, CORE_UI) if str(root) not in sys.path]


@pytest.fixture
def control_host(monkeypatch, tmp_path):
    pytest.importorskip('quart')
    monkeypatch.chdir(tmp_path)
    # Use canonical imports after tests that temporarily patch sys.modules.
    server = importlib.import_module('icontroller_core.http_server')
    from icontroller_core.infra.files.config import Config
    from icontroller_core.infra.files.log_manager import LogManager

    monkeypatch.setattr(Config.HttpServer, 'active', SimpleNamespace(
        ip_check_mode='blacklist', ip_blacklist=[],
    ))
    console = Mock()
    monkeypatch.setattr(LogManager, 'log_console', console)
    monkeypatch.setattr(LogManager, 'log_connection', Mock())

    def make_app(**kwargs):
        return server.HttpServer(str(tmp_path), **kwargs)

    async def request(app, path, method='GET', body=None, content_type='text/plain;charset=UTF-8'):
        authority = '127.0.0.1:3030'
        headers = {'Host': authority, 'Origin': 'http://' + authority}
        if content_type:
            headers['Content-Type'] = content_type
        response = await app.test_client().open(
            f'/api/{path}', method=method, data=body, headers=headers,
            scope_base={'server': ('127.0.0.1', 3030), 'client': ('127.0.0.1', 50123)},
        )
        payload = await response.get_json() if response.is_json else await response.get_data(as_text=True)
        return response.status_code, payload

    return SimpleNamespace(server=server, make_app=make_app, request=request, console=console, config=Config)
