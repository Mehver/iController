# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
from datetime import datetime
from ipaddress import ip_address
from itertools import accumulate
from time import monotonic
from urllib.parse import urlsplit

from PySide6.QtCore import QEvent, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (QComboBox, QGroupBox, QHeaderView, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QSizePolicy, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from icontroller_core.devices import history, mark_device, matches
from icontroller_core.infra.files.config import Config
from icontroller_desktop.gui_config import palette
from icontroller_desktop.i18n import tr
from icontroller_desktop.widgets import QRCodeView


def _scale(width):
    font = 12 if width < 900 else 13 if width < 1200 else 14 if width < 1500 else 15
    return font, max(6, min(16, round(width / 104)))


def _columns(width, minimums):
    weights = (40, 10, 20, 30)
    width = max(0, width - sum(minimums))
    edges = [round(width * percent / 100) for percent in accumulate(weights, initial=0)]
    return [m + right - left for m, left, right in zip(minimums, edges, edges[1:])]


QUICK_COUNTDOWN = ('倒计时: {:05.2f}s', 'Countdown: {:05.2f}s')
QUICK_UPDATING = ('更新中...', 'Updating…')
QUICK_WARNING = ('请勿分享二维码.\n扫码后将自动加入白名单, 并移出黑名单.',
                 'Do not share.\nScan adds to whitelist, removes from blacklist.')
QUICK_START = ('开始', 'START')
QUICK_STOP = ('停止', 'STOP')
QUICK_REFRESH = ('刷新', 'REFRESH')
QUICK_QR_UNAVAILABLE = ('请先启动服务\n后再扫码', 'Start service\nthen scan QR')
LIST_CHOICES = ((True, '黑名单', 'Blacklist'), (None, '不记录', 'Unlisted'), (False, '白名单', 'Whitelist'))
ACCESS_HEADER = ('权限标记', 'Access Label')
BOTH_LISTS = ('黑名单 / 白名单', 'Blacklist / Whitelist')


def _quick_label_height(heights, padding=2):
    """Reserve one fixed height covering every copy variant for this width."""
    return max([0, *heights]) + max(0, padding)


def _quick_status_text(seconds=60):
    if seconds <= 0:
        return tr(*QUICK_UPDATING)
    return tr(*QUICK_COUNTDOWN).format(seconds)


def _quick_status_variants():
    return (*(text.format(60) for text in QUICK_COUNTDOWN), *QUICK_UPDATING)


def _quick_warning_variants():
    return QUICK_WARNING


class RegistrationQR(QRCodeView):
    def __init__(self, parent=None):
        self._paused = True
        self._away = False
        super().__init__(parent)

    def clear(self, paused=True, away=False):
        self._paused = bool(paused)
        self._away = away
        super().clear()

    def _placeholder(self):
        if self._away:
            return tr('请聚焦此窗口\n以恢复注册', 'Focus this window\nto resume')
        if self._paused:
            return tr('注册未开启\n点击开启', 'Registration off\nClick to start')
        return tr(*QUICK_QR_UNAVAILABLE)


class DeviceRow(QTreeWidgetItem):
    def __lt__(self, other):
        column = self.treeWidget().sortColumn()
        return self.keys[column] < other.keys[column]


class DeviceListCombo(QComboBox):
    def wheelEvent(self, event):
        # Scrolling the table must not save a different access rule.
        event.ignore()


class DevicesPage(QWidget):
    def __init__(self, settings):
        super().__init__()
        self.setObjectName('pageRoot')
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.settings = settings
        self.rows = {}
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 16)
        self.group = QGroupBox()
        layout.addWidget(self.group, 7)
        self.quick = QGroupBox()
        self.quick.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        layout.addWidget(self.quick, 3)
        self.quick_panel = QVBoxLayout(self.quick)
        self.quick_panel.setSpacing(0)
        self.qr = RegistrationQR()
        self.quick_panel.addWidget(self.qr, 0, Qt.AlignHCenter)
        self.countdown = QLabel()
        self.countdown.setObjectName('quickStatus')
        self.warning = QLabel()
        self.warning.setObjectName('hintLabel')
        for label in (self.countdown, self.warning):
            label.setAlignment(Qt.AlignCenter)
            label.setWordWrap(True)
            label.setMinimumWidth(0)
            label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.warning.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.quick_panel.addWidget(self.countdown)
        self.toggle, self.renew = QPushButton(), QPushButton()
        for button in (self.toggle, self.renew):
            button.setObjectName('registrationAction')
            self.quick_panel.addWidget(button, 0, Qt.AlignHCenter)
        self.quick_panel.addStretch(1)
        self.quick_panel.addWidget(self.warning)
        self.target = lambda: (None, '')
        self.host_active = lambda: self.window().isActiveWindow() and not self.window().isMinimized()
        self._resume = None
        self._available = False
        self.session = self.base = self.shown = None
        self.toggle.clicked.connect(self._toggle)
        self.renew.clicked.connect(self._renew)
        self.poll = QTimer(self, interval=200)
        self.poll.timeout.connect(self._tick)
        self.display_timer = QTimer(self, interval=33)
        self.display_timer.timeout.connect(self._display_countdown)
        content = QVBoxLayout(self.group)
        content.setContentsMargins(12, 24, 12, 12)
        content.setSpacing(10)
        self.note = QLabel()
        self.note.setObjectName('hintLabel')
        self.note.setWordWrap(True)
        content.addWidget(self.note)
        self.table = QTreeWidget()
        self.table.setObjectName('devicesTable')
        self.table.setRootIsDecorated(False)
        self.table.setMouseTracking(True)
        self.table.setHorizontalScrollMode(QTreeWidget.ScrollPerPixel)
        self.table.setColumnCount(4)
        header = self.table.header()
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(0)
        header.setSectionResizeMode(QHeaderView.Fixed)
        self.table.setSortingEnabled(True)
        self.table.sortItems(2, Qt.DescendingOrder)
        content.addWidget(self.table, 1)
        self.empty = QLabel()
        self.empty.setObjectName('hintLabel')
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setAttribute(Qt.WA_TransparentForMouseEvents)
        QVBoxLayout(self.table.viewport()).addWidget(self.empty)
        self._metrics = None
        self._quick_fit = None
        self._resize = QTimer(self, singleShot=True)
        self._resize.timeout.connect(self._fit_table)
        self.table.installEventFilter(self)
        self.quick.installEventFilter(self)
        self.table.viewport().installEventFilter(self)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.apply_theme()
        self.retranslate()

    def apply_theme(self):
        # Item views paint uncovered space from palette roles, not item QSS.
        colors = palette()
        for view, background in ((self.table, 'log_bg'), (self.table.header(), 'window')):
            for widget in (view, view.viewport()):
                pal = widget.palette()
                for role in (QPalette.Base, QPalette.Window, QPalette.AlternateBase):
                    pal.setColor(role, QColor(colors[background]))
                widget.setPalette(pal)
                widget.update()
        self.qr.apply_theme()
        self._metrics = self._quick_fit = None
        self._resize.start(0)
        self.update()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Resize:
            self._resize.start(0)
        return super().eventFilter(watched, event)

    def _fit_table(self):
        # Scrollbars change the viewport, not the typography breakpoint.
        font, gap = _scale(self.table.width())
        if self._metrics != (font, gap):
            self._metrics = font, gap
            self.setStyleSheet(f'''
                QGroupBox, QLabel#hintLabel, QLabel#quickStatus,
                QTreeWidget#devicesTable, QHeaderView, QHeaderView::section, QPushButton {{ font-size: {font}px; }}
                QHeaderView::section {{ padding: {gap - 2}px {gap}px; }}
                QTreeWidget#devicesTable::item {{ padding: 0 {gap}px; }}
                QPushButton {{ padding: {gap // 2}px {gap}px; }}
                QComboBox#deviceListCombo {{ font-size: {font}px; }}
            ''')
            self.group.layout().setSpacing(gap)
            for row in self.rows.values():
                self._fit_actions(row)

        text = self.table.fontMetrics().horizontalAdvance
        combo_width = max(text(tr(*BOTH_LISTS)), *(text(tr(zh, en)) for _, zh, en in LIST_CHOICES)) + 52
        minimums = (text('255.255.255.255') + 2 * gap + 4,
                    text(tr('请求次数', 'Requests')) + 2 * gap + 20,
                    text('8888-88-88 88:88:88') + 2 * gap + 4,
                    max(text(tr(*ACCESS_HEADER)) + 20, combo_width) + 2 * gap)
        for column, width in enumerate(_columns(self.table.viewport().width(), minimums)):
            self.table.setColumnWidth(column, width)
        self._fit_quick()

    def _fit_quick(self):
        if self._metrics is None:
            return
        frame = self.quick.width()
        width = frame - 26
        # Exclude the QSS margin above the frame and the bottom border + layout inset.
        height = self.quick.height() - 14 - (12 + 1)
        if width < 32:
            return
        font, gap = self._metrics
        key = (width, height, font, gap)
        if key == self._quick_fit:
            return
        self._quick_fit = key
        gap = max(4, min(14, height // 46))
        self.quick_panel.setSpacing(gap)
        scale = max(13, min(20, width // 13, height // 29))
        self.countdown.setStyleSheet('font-family: Consolas, "SimHei", "Microsoft YaHei UI", '
                                     '"PingFang SC", "Noto Sans CJK SC", monospace; '
                                     f'font-size: {scale}px; font-weight: bold;')
        self.warning.setStyleSheet(f'font-size: {min(12, font - 1)}px;')
        reserved = []
        for label, variants in ((self.countdown, _quick_status_variants()),
                                (self.warning, _quick_warning_variants())):
            label.ensurePolished()
            metrics = label.fontMetrics()
            heights = [metrics.boundingRect(QRect(0, 0, width, 100000),
                                            Qt.AlignCenter | Qt.TextWordWrap, text).height()
                       for text in variants]
            reserved.append(_quick_label_height(heights, 6))
        row = max(reserved[0], min(62, height // 10), 32)
        budget = height - reserved[1] - 3 * row - 4 * gap
        # side + (frame - side) / 2 must fit above the controls.
        # In very short windows reduce the top gap before shrinking below 128px.
        side = max(96, min(frame - 72, 360, budget - 9, max(128, 2 * budget - frame)))
        inset = min((frame - side) // 2, budget - side)
        self.quick_panel.setContentsMargins(12, max(0, inset - 1 - 8), 12, 12)
        self.warning.setFixedHeight(reserved[1])
        self.countdown.setFixedHeight(row)
        self.qr.setFixedSize(side, side)
        for button in (self.toggle, self.renew):
            button.setStyleSheet(f'font-size: {scale}px; font-weight: bold; padding: 0;')
            button.setFixedSize(side, row)

    def _fit_actions(self, row):
        _, gap = self._metrics or (13, 10)
        actions = self.table.itemWidget(row, 3)
        bar = actions.layout()
        bar.setContentsMargins(gap, gap // 2, gap, gap // 2)
        row.setSizeHint(3, actions.sizeHint())

    def showEvent(self, event):
        super().showEvent(event)
        self._tick()
        self.poll.start()
        self.refresh()
        self.timer.start(1000)

    def hideEvent(self, event):
        self.poll.stop()
        self.suspend_registration()
        self.timer.stop()
        super().hideEvent(event)

    def retranslate(self):
        self.quick.setTitle(tr('快速注册', 'Quick Registration'))
        self._display_countdown()
        self.warning.setText(tr(*QUICK_WARNING))
        self.renew.setText(tr(*QUICK_REFRESH))
        self.qr.apply_theme()
        self._controls()
        self._resize.start(0)
        self.group.setTitle(tr('连接设备', 'Devices'))
        self.empty.setText(tr('本次运行暂无 HTTP 请求', 'No HTTP requests this session'))
        self.table.setHeaderLabels(['IP', tr('请求次数', 'Requests'), tr('最后请求时间', 'Last Request'),
                                    tr(*ACCESS_HEADER)])
        self.refresh()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_quick()

    def _controls(self):
        self.toggle.setEnabled(self._available)
        self.qr.set_action((self._renew if self.session else self._toggle) if self._available else None)
        self.toggle.setText(tr(*QUICK_STOP) if self.session else tr(*QUICK_START))
        self.renew.setText(tr(*QUICK_REFRESH))
        self.renew.setEnabled(self._available and bool(self.session))

    def suspend_registration(self):
        self._available = False
        if self.session:
            self.pause_registration(suspended=True)
        else:
            self._controls()

    def pause_registration(self, suspended=False):
        self.display_timer.stop()
        self._resume = (self.session, self.base) if suspended else None
        if self.session:
            self.session.reset()
        self.session = self.base = self.shown = None
        self.qr.clear(True, suspended)
        self._controls()
        self.countdown.setText(_quick_status_text())

    def _toggle(self):
        if self.session:
            self.pause_registration()
        else:
            self._tick(start=True)

    def _renew(self):
        if self.session:
            self._tick(start=True)

    def _authority(self):
        url = urlsplit(self.base)
        return url.hostname if url.port == 80 else url.netloc.lower()

    def _tick(self, start=False):
        try:
            self._update_registration(start)
        except Exception:
            report = bool(self.session or self._resume or start)
            self._available = False
            self.pause_registration()
            if not report:
                self.qr.clear(False)
                self.countdown.setText(_quick_status_text())
                return
            QMessageBox.warning(self, tr('注册失败', 'Registration failed'),
                                tr('请检查未保存的名单和配置写入权限.', 'Check unsaved IP lists and configuration write access.'))

    def _update_registration(self, start):
        session, bind = self.target()
        base = None
        if session:
            from icontroller_core.http_server.access import control_url
            from icontroller_desktop.main_page import detect_local_ip
            base = control_url(bind, detect_local_ip() if bind.startswith('0.0.0.0:') else None)
        active = self.isVisible() and self.host_active()
        self._available = bool(base and active)
        if self.session and (session is not self.session or base != self.base):
            self.pause_registration()
            start = False
        if self._resume and (session is not self._resume[0] or base != self._resume[1]):
            self.pause_registration()
        self._controls()
        if not base:
            if not self.qr._pixmap.isNull() or self.qr._paused:
                self.qr.clear(False)
            self.countdown.setText(_quick_status_text())
            return
        if not active:
            self.suspend_registration()
            return
        if start or self._resume:
            self._resume = None
            self.session, self.base = session, base
            session.reset(True, self._authority())
            self._controls()
        if not self.session:
            if self.qr._pixmap.isNull() and not self.qr._paused:
                self.qr.clear(True)
            self.countdown.setText(_quick_status_text())
            return
        token, _ = session.tick(lambda ip: self.mark(ip, False, automatic=True))
        if not token:
            self.pause_registration()
            return
        if token != self.shown:
            self.qr.set_url(base + 'register#' + token)
            if self.qr._pixmap.isNull():
                self.pause_registration()
                return
            self.shown = token
            self.display_timer.start()
            self._display_countdown()

    def _display_countdown(self):
        # Only the 200 ms poll validates the target and rotates the token.
        seconds = self.session.deadline - monotonic() if self.session else 60
        if seconds <= 0:
            self.display_timer.stop()
        self.countdown.setText(_quick_status_text(seconds))

    def refresh(self):
        policy = Config.HttpServer.active
        self.note.setText(tr('本次运行的 HTTP 请求 (含拒绝). 标记立即保存, 不改变模式: ',
                             'HTTP requests this session, including denials. Changes save immediately. Mode stays: ')
                          + (tr('黑名单', 'Blacklist') if policy.ip_check_mode == 'blacklist'
                             else tr('白名单', 'Whitelist')))
        blacklist = set(policy.ip_blacklist)
        whitelist = set(policy.ip_whitelist)
        labels = [tr(zh, en) for _, zh, en in LIST_CHOICES]
        both_lists = tr(*BOTH_LISTS)
        snapshot = history.snapshot()
        self.empty.setVisible(not snapshot and not self.rows)
        for ip, (count, stamp) in snapshot.items():
            black = matches(ip, blacklist)
            white = matches(ip, whitelist)
            list_index = (-1 if white else 0) if black else (2 if white else 1)
            status = both_lists if list_index == -1 else labels[list_index]
            addr = ip_address(ip)
            keys = ((addr.version, int(addr), ip), count, stamp, status)
            if ip not in self.rows:
                row = DeviceRow([ip, '', '', ''])
                row.setToolTip(0, ip)
                row.keys = keys
                self.rows[ip] = row
                self.table.addTopLevelItem(row)
                actions = QWidget()
                actions.setObjectName('deviceActions')
                bar = QHBoxLayout(actions)
                row.combo = DeviceListCombo()
                row.combo.setObjectName('deviceListCombo')
                row.combo.addItems(labels)
                row.combo.activated.connect(lambda index, peer=ip, item=row: self._select_list(peer, item, index))
                bar.addWidget(row.combo)
                self.table.setItemWidget(row, 3, actions)
            row = self.rows[ip]
            row.keys = keys
            row.setText(1, str(count))
            row.setText(2, datetime.fromtimestamp(stamp // 10**9).strftime('%Y-%m-%d %H:%M:%S'))
            row.list_index = list_index
            if row.combo.placeholderText() != both_lists:
                row.combo.setPlaceholderText(both_lists)
            for index, label in enumerate(labels):
                if row.combo.itemText(index) != label:
                    row.combo.setItemText(index, label)
            row.combo.setCurrentIndex(list_index)
            self._fit_actions(row)
        if self.rows:
            self.table.sortItems(self.table.sortColumn(), self.table.header().sortIndicatorOrder())

    def _select_list(self, ip, row, index):
        if index != row.list_index:
            self.mark(ip, LIST_CHOICES[index][0])

    def mark(self, ip, black, automatic=False):
        page = self.settings()
        http = Config.HttpServer
        if page is not None:
            edits = page.blacklist_edit, page.whitelist_edit
            if any(edit.toPlainText() != '\n'.join(entries) for edit, entries in
                   zip(edits, (http.IP_BLACKLIST, http.IP_WHITELIST))):
                if automatic:
                    raise ValueError('Unsaved IP lists')
                self.refresh()
                QMessageBox.warning(self, tr('名单尚未保存', 'Unsaved lists'),
                                    tr('请先保存或重载设置中的 IP 名单.', 'Save or reload the IP lists in Settings first.'))
                return
        try:
            mark_device(Config, ip, black)
        except Exception as error:
            if automatic:
                raise
            self.refresh()
            QMessageBox.critical(self, tr('保存失败', 'Save Failed'), str(error))
            return
        if page is not None:
            for edit, entries in zip(edits, (http.IP_BLACKLIST, http.IP_WHITELIST)):
                edit.setPlainText('\n'.join(entries))
        self.refresh()
