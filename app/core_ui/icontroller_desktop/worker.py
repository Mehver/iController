# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from PySide6.QtCore import QObject, Signal, Slot

from icontroller_core.application.server_state import ServerState
from icontroller_core.server_runtime import HostServerRuntime


class ServerWorker(QObject):
    """后台 QThread 中运行 hypercorn + icontroller_core 的 worker。

    - 启动：GUI 通过信号触发 start_server(host, port)（在 worker 线程内执行并阻塞于 asyncio loop）。
    - 停止：GUI 线程直接调用 stop_server()，内部使用 call_soon_threadsafe，线程安全。
    """

    log = Signal(str)
    state_changed = Signal(object)  # ServerState

    def __init__(self, version: str = "dev"):
        super().__init__()
        self.version = version
        self._runtime = HostServerRuntime(log=self.log.emit, state_changed=self.state_changed.emit)

    @Slot()
    def print_banner(self):
        """在 worker 线程中打印启动横幅并预热亮度、音量控制。

        此 slot 在主窗口构建后、HTTP 服务启动前执行，因此控制后端的首次导入和
        探测不会阻塞 Qt 主线程。
        """
        try:
            from icontroller_presentation.cli_logo import cli_logo

            print(cli_logo(self.version))
        except Exception as exc:
            self.log.emit(f"[warn] failed to print banner: {exc}\n")

        try:
            from icontroller_core.control_warmup import warmup_controls

            warmup_controls()
        except Exception as exc:
            self.log.emit(f"[warn] control warmup skipped: {exc}\n")

    def prepare_start(self):
        """Reserve a queued start; a stop can cancel it even before its slot runs."""
        return self._runtime.prepare_start()

    @property
    def _loop(self):
        """Read-only compatibility view of the runtime event loop."""
        return self._runtime._loop

    @property
    def registration(self):
        return self._runtime.registration

    @registration.setter
    def registration(self, value):
        self._runtime.registration = value

    @staticmethod
    def _listener_addresses(host, port):
        return HostServerRuntime._listener_addresses(host, port)

    @staticmethod
    def _listener_matches(server, addresses, port):
        return HostServerRuntime._listener_matches(server, addresses, port)

    @Slot(str, int, int)
    def start_server(self, host: str, port: int, request_id=0):
        """在 worker 线程中启动 Web 服务（由主界面 start_requested 信号触发）。"""
        self._runtime.start(host, port, request_id)

    def stop_server(self):
        """停止服务。由 GUI 线程直接调用（worker 线程正阻塞在 asyncio loop 中）。"""
        self._runtime.stop()

    def registration_target(self):
        return self._runtime.registration_target()

    def state(self) -> ServerState:
        return self._runtime.state()
