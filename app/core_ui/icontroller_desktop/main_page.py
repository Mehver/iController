# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

"""主界面：左侧启动参数表单 + 居中大号开关 + 右侧二维码 + 下半部分终端式日志。"""

import errno
import socket
from types import MethodType as method

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtWidgets import QLabel, QMessageBox, QSizePolicy, QWidget

from icontroller_core.application.server_state import ServerState
from icontroller_core.infra.files.config import Config
from icontroller_desktop.i18n import tr
from icontroller_desktop.ui_main_page import Ui_MainPage
from icontroller_desktop.widgets import LinkLabel, LogView, PowerButton, QRCodeView
from icontroller_presentation.main_page import (
    MODE_BROADCAST, MODE_CONFIG, MODE_CUSTOM, MODE_DETECTED,
    host_hint, parameters_dirty, power_action, power_enabled, resolve_host,
)

# 布局常量
LOG_MIN = 72       # 日志区域最小高度（窗口偏矮时优先挤压日志）
POWER_MAX = 176    # 开关按钮最大直径
POWER_MIN = 92     # 开关按钮最小直径


def detect_local_ip() -> str | None:
    """检测本机局域网 IP（失败时返回 None）。"""
    try:
        from icontroller_core.utils.check_ip import check_ip

        return check_ip()
    except Exception:
        return None


def _errno_is(e: OSError, *names: str) -> bool:
    """跨平台 errno 比较（Windows 下 socket 错误可能是 WSA* 代码）。"""
    return any(e.errno == getattr(errno, name, None) for name in names)


def check_bind(host: str, port: int):
    """试绑定检测地址/端口可用性，返回 (是否可用, 错误类型, 提示信息)。

    错误类型："inuse"（端口被占用）/ "noaddr"（本机没有该地址）/ "other"。
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
            return True, "", ""
        except OSError as e:
            if _errno_is(e, "EADDRINUSE", "WSAEADDRINUSE"):
                return False, "inuse", tr("端口 {port} 已被占用", "Port {port} is already in use").format(port=port)
            if _errno_is(e, "EADDRNOTAVAIL", "WSAEADDRNOTAVAIL"):
                return False, "noaddr", tr("本机没有该 IP 地址", "This IP does not exist on this machine")
            return False, "other", str(e)


class _TopRow(QWidget):
    """上半部分容器：手动布置左/中/右三个正方形区域（左右贴边、间隙均分，中间区域精确居中）。

    不使用 QLayout + setFixedWidth 的组合：固定尺寸会写入最小尺寸并“滞留”，
    导致窗口/缩放容器无法再把内容缩小。手动 setGeometry 不受尺寸提示影响。
    """

    def __init__(self, left: QWidget, center: QWidget, right: QWidget, parent=None):
        super().__init__(parent)
        self.left = left
        self.center = center
        self.right = right
        for w in (left, center, right):
            w.setParent(self)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def resizeEvent(self, event):
        side = self.height()
        total = 3 * side
        gap = max(0, (self.width() - total) // 2)
        x = 0
        for w in (self.left, self.center, self.right):
            w.setGeometry(x, 0, side, side)
            x += side + gap
        super().resizeEvent(event)


def _make_click_clear_focus(widget: QWidget):
    """让点击 widget 空白区域时释放其子孙控件的键盘焦点。"""
    widget.setFocusPolicy(Qt.ClickFocus)

    def handler(self, event):
        QWidget.mousePressEvent(self, event)
        focused = self.focusWidget()
        if focused is not None and focused is not self:
            focused.clearFocus()

    widget.mousePressEvent = method(handler, widget)


def _replace_slot(slot, widget):
    """复用共享表单的名称、布局位置、对齐和伸缩比例。"""
    widget.setObjectName(slot.objectName())
    slot.parentWidget().layout().replaceWidget(slot, widget)
    slot.setParent(None)
    slot.deleteLater()
    return widget


class MainPage(QWidget, Ui_MainPage):
    """主面板页：启动参数表单（可随时修改、实时校验）+ 开关 + 二维码 + 日志。"""

    start_requested = Signal(str, int)  # host, port
    stop_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)  # 普通 QWidget 需此属性才绘制样式表背景
        self._state = ServerState()
        self._busy = False  # 启动/停止过渡状态
        self._busy_kind = ""  # "starting" / "stopping"
        self._auto_stop_cancellable = False
        self._local_ip = detect_local_ip()
        self._tr_widgets = []  # (setter, zh, en) 注册表，供 retranslate 使用

        self._build_ui()
        self.reload_from_config()
        self._validate_all()

    # ---------------------------------------------------------- 文案注册

    def _tr_reg(self, setter, zh: str, en: str):
        """注册一条可翻译文案并立即生效。"""
        self._tr_widgets.append((setter, zh, en))
        setter(tr(zh, en))

    def retranslate(self):
        """语言切换后重设所有文案。"""
        for setter, zh, en in self._tr_widgets:
            setter(tr(zh, en))
        self._refresh_host_mode_texts()
        # 状态相关文案
        if self._busy:
            self.status_label.setText(self._busy_text())
        else:
            self.status_label.setText(
                tr("运行中", "Running") if self._state.running else tr("已停止", "Stopped")
            )
        self._validate_all()  # 重新生成内联提示
        self.qr_view.apply_theme()  # 占位提示文案
        self._link = self._url  # 同步复制提示语言

    def apply_theme(self):
        """主题切换后刷新自绘/独立配色组件。"""
        self.power_button.update()
        self.qr_view.apply_theme()
        self.log_view.apply_theme()

    def _busy_text(self) -> str:
        if self._busy_kind == "stopping":
            return tr("停止中…", "Stopping…")
        return tr("启动中…", "Starting…")

    # ------------------------------------------------------------------ UI

    def _build_ui(self):
        # 在 app/ 下生成：pyside6-uic -a core_ui/forms/main_page.ui -o core_ui/icontroller_desktop/ui_main_page.py
        self.setupUi(self)
        self._root_layout = self.root_layout
        # Designer 中的预览容器由手动布置三个正方形区域的 _TopRow 接管。
        self._top = _replace_slot(self.top_placeholder, _TopRow(self.left_panel, self.center_panel, self.qr_group))
        self._top.setObjectName("top_row")
        del self.top_placeholder
        self.power_button = _replace_slot(self.power_button, PowerButton(POWER_MAX))
        self.qr_view = _replace_slot(self.qr_view, QRCodeView())
        link = LinkLabel("")
        link.setAlignment(self.qr_url_label.alignment())
        link.setWordWrap(self.qr_url_label.wordWrap())
        self.qr_url_label = _replace_slot(self.qr_url_label, link)
        self.log_view = _replace_slot(self.log_view, LogView())
        # 重新挂载面板会把输入框移到焦点链末尾，恢复表单在日志之前的顺序。
        QWidget.setTabOrder(self.port_spin, self.log_view)

        self.power_button.clicked.connect(self._on_power_clicked)
        self.log_group.setMinimumHeight(LOG_MIN)

        # 保留主题选择器；两个表单提示的 objectName 还会随校验结果变化。
        self.status_label = self.statusLabel
        self.dirty_label = self.warningLabel
        self.status_label.setProperty("running", False)
        self.status_label.setText(tr("已停止", "Stopped"))
        self.dirty_label.hide()
        for label in (self.bind_hint, self.port_hint, self.qr_url_label):
            label.setObjectName("hintLabel")
        self._link = None

        self._tr_reg(self.bind_group.setTitle, "绑定地址", "Bind Address")
        self._tr_reg(self.host_mode_label.setText, "地址来源", "Source")
        self._tr_reg(self.custom_ip_label.setText, "自定义 IP", "Custom IP")
        self._tr_reg(self.custom_ip.setPlaceholderText, "例如 192.168.1.50", "e.g. 192.168.1.50")
        self._tr_reg(self.port_group.setTitle, "端口", "Port")
        self._tr_reg(self.port_label.setText, "监听端口", "Listen port")
        self._tr_reg(self.dirty_label.setText, '参数与当前监听不同', 'Panel parameters differ from listener')
        self._tr_reg(self.qr_group.setTitle, "快速链接", "Quick Link")
        self._tr_reg(self.log_group.setTitle, "运行日志", "Logs")

        for mode in (MODE_CONFIG, MODE_DETECTED, MODE_BROADCAST, MODE_CUSTOM):
            self.host_mode.addItem("", mode)
        self.host_mode.currentIndexChanged.connect(self._on_host_mode_changed)
        self.custom_ip.textChanged.connect(self._validate_all)
        self.port_spin.valueChanged.connect(self._validate_all)

        # 点击空白区域时释放输入控件的焦点
        _make_click_clear_focus(self)
        for c in (self.left_panel, self.center_panel,
                  self.bind_group, self.port_group, self.qr_group, self.log_group):
            _make_click_clear_focus(c)

    # ------------------------------------------------------------ 自适应布局

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout_top()

    def _relayout_top(self):
        """让上半部分的三个区域尽量为正方形；高度不足时优先压缩日志。

        - 理想：上半高度 = 可用宽度 / 3，三个区域均为正方形（_TopRow 手动布置）；
        - 窗口偏矮：日志被压到 LOG_MIN 后，上半部分再相应变矮（区域仍保持正方形）；
        - 上下高度分配用 stretch 比例实现，不写固定尺寸，避免最小尺寸滞留。
        """
        m = self._root_layout.contentsMargins()
        sp = self._root_layout.spacing()
        avail_w = self.width() - m.left() - m.right()
        avail_h = self.height() - m.top() - m.bottom() - sp
        if avail_w < 80 or avail_h < 80:
            return

        cell = (avail_w - 6 * sp) / 3.0  # 三个正方形 + 四段间隙（近似按 spacing 计）
        top_h = int(min(cell, avail_h - LOG_MIN))
        top_h = max(96, top_h)  # 极限保护

        self._root_layout.setStretchFactor(self._top, top_h)
        self._root_layout.setStretchFactor(self.log_group, max(1, avail_h - top_h))
        self.power_button.set_diameter(min(POWER_MAX, max(POWER_MIN, top_h - 116)))

    # ------------------------------------------------------------ 参数与校验

    def reload_from_config(self):
        """从内存中的 Config 预填启动参数表单。"""
        self._refresh_host_mode_texts()
        if self.host_mode.currentData() != MODE_CONFIG:
            self.host_mode.setCurrentIndex(0)
        self.port_spin.setValue(int(Config.HttpServer.PORT))
        self._validate_all()

    def sync_config_bind(self, previous, current):
        """Preserve detected/custom host and a manually edited panel port.

        Config-mode host follows Config naturally; only a panel port still
        matching the previous Config port is updated to the new default.
        """
        self._refresh_host_mode_texts()
        if previous != current and self.port_spin.value() == previous[1]:
            self.port_spin.setValue(current[1])
        self._validate_all()

    def _refresh_host_mode_texts(self):
        """地址来源下拉项文案（含配置文件 HOST / 本机 IP 的动态值）。"""
        host = str(Config.HttpServer.HOST)
        self.host_mode.setItemText(0, f"{tr('配置文件', 'Config file')}（{host}）")
        ip_text = f"（{self._local_ip}）" if self._local_ip else ""
        self.host_mode.setItemText(1, f"{tr('本机 IP', 'Local IP')}{ip_text}")
        self.host_mode.setItemText(2, tr("0.0.0.0（所有接口）", "0.0.0.0 (all interfaces)"))
        self.host_mode.setItemText(3, tr("自定义", "Custom"))

    def current_params(self):
        """返回 (host, port)；参数非法时返回 None。"""
        host = self._current_host()
        if host is None:
            return None
        return host, self.port_spin.value()

    def _current_host(self) -> str | None:
        return resolve_host(self.host_mode.currentData(), str(Config.HttpServer.HOST),
                            self._local_ip, self.custom_ip.text())

    def _set_invalid(self, widget, invalid: bool):
        if widget.property("invalid") != invalid:
            widget.setProperty("invalid", invalid)
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    @Slot()
    def _on_host_mode_changed(self):
        self._validate_all()

    @Slot()
    def _validate_all(self):
        """表单每次修改时做合法性验证（内联提示 + 控制启动按钮可用性）。"""
        mode = self.host_mode.currentData()
        host = self._current_host()

        # 绑定地址校验
        custom = mode == MODE_CUSTOM
        self.custom_ip_label.setVisible(custom)
        self.custom_ip.setVisible(custom)
        self._set_invalid(self.custom_ip, custom and host is None)
        self._set_hint(self.bind_hint, tr(*host_hint(mode, host)),
                       "errorLabel" if host is None else "hintLabel")

        # 端口占用检测（仅在地址有效，且不是“本服务正在占用”时）
        port = self.port_spin.value()
        self_hold = self._state.running and f"{host}:{port}" == self._state.bind
        if host is not None and not self_hold:
            ok, kind, msg = check_bind(host, port)
            if not ok:
                # 地址缺失在地址栏提示，端口占用在端口栏提示
                if kind == "noaddr":
                    self._set_hint(self.bind_hint, f"⚠ {msg}", "warningLabel")
                    self._set_hint(self.port_hint, "", "hintLabel")
                else:
                    self._set_hint(self.port_hint, f"⚠ {msg}", "warningLabel")
            else:
                self._set_hint(self.port_hint, "", "hintLabel")
        else:
            self._set_hint(self.port_hint, "", "hintLabel")

        self._update_power_enabled()
        self._check_dirty()

    @staticmethod
    def _set_hint(label: QLabel, text: str, style_name: str):
        label.setText(text)
        if label.objectName() != style_name:
            label.setObjectName(style_name)
            label.style().unpolish(label)
            label.style().polish(label)

    def _update_power_enabled(self):
        self.power_button.setEnabled(power_enabled(
            self._state, busy=self._busy, kind=self._busy_kind,
            auto_cancel=self._auto_stop_cancellable, valid=self.current_params() is not None))

    def _check_dirty(self):
        """服务运行中修改了启动参数时给出提示。"""
        self.dirty_label.setVisible(parameters_dirty(self._state, self.current_params()))

    # ------------------------------------------------------------ 开关与状态

    @Slot()
    def _on_power_clicked(self):
        action = power_action(self._state.running, self._busy, self._busy_kind, self._auto_stop_cancellable)
        if action is None:
            return
        if action == 'stop':
            self._set_busy(True, "stopping")
            self.stop_requested.emit()
            return

        params = self.current_params()
        if params is None:
            return
        host, port = params

        # 端口占用 -> 询问是否强制使用（对应 CLI 的 force 选项）
        ok, kind, msg = check_bind(host, port)
        if not ok:
            if kind == "inuse":
                ret = QMessageBox.question(
                    self,
                    tr("端口被占用", "Port Occupied"),
                    tr("{msg}\n\n仍要强制尝试启动吗？", "{msg}\n\nTry to start anyway?").format(msg=msg),
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                if ret != QMessageBox.Yes:
                    return
            else:
                QMessageBox.warning(self, tr("无法启动", "Cannot Start"), f"{msg}." if not msg.endswith("。") else msg)
                return

        self._set_busy(True, "starting")
        self.start_requested.emit(host, port)

    def _set_busy(self, busy: bool, kind: str = "", *, auto_cancel=False):
        if busy:
            self._link = None
        self._busy = busy
        self._busy_kind = kind
        self._auto_stop_cancellable = bool(busy and kind == 'stopping' and auto_cancel)
        if busy:
            self.status_label.setText(self._busy_text())
        self._update_power_enabled()

    @property
    def _link(self):
        return self._url

    @_link.setter
    def _link(self, url):
        self._url = url
        for widget in (self.qr_view, self.qr_url_label):
            widget.set_action(self._copy_link if url else None, tr('点击复制', 'Click to copy'))

    def _copy_link(self):
        if not self._link or not self._state.running or self._busy:
            return
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QApplication, QToolTip
        QApplication.clipboard().setText(self._link)
        QToolTip.showText(QCursor.pos(), tr('已复制', 'Copied'), self, QRect(), 1100)

    @Slot(object)
    def on_state_changed(self, st: ServerState):
        previous = self._state
        self._state = st
        self._link = None
        if st.phase == 'starting':
            self._set_busy(True, 'starting')
            return
        self._busy = False
        self._busy_kind = ""
        self._auto_stop_cancellable = False
        self.power_button.set_running(st.running)
        self.status_label.setProperty("running", st.running)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

        if st.running:
            self.status_label.setText(tr("运行中", "Running"))
            from icontroller_core.http_server.access import control_url
            url = control_url(st.bind, self._local_ip)
            if not url:
                self.qr_view.clear()
                self.qr_url_label.setToolTip('')
                self.qr_url_label.setText(tr(
                    '无法检测局域网 IP。请停止服务并指定主机实际的局域网 IPv4 地址后重新启动。',
                    'Could not detect a LAN IP. Stop the service and restart it bound to the host’s actual LAN IPv4 address.'))
            else:
                self.qr_view.set_url(url)
                self.qr_url_label.setText(url)
                self._link = url
                if not previous.running or previous.request_id != st.request_id:
                    self.append_log(f'[info] connection URL: {url}\n')
        else:
            self.status_label.setText(tr("已停止", "Stopped"))
            self.qr_view.clear()
            self.qr_url_label.setText("")
            self.qr_url_label.setToolTip('')

        self._validate_all()

    # ------------------------------------------------------------ 日志

    @Slot(str)
    def append_log(self, s: str):
        self.log_view.append_text(s)
