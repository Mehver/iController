# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
from datetime import datetime
from ipaddress import ip_address
from itertools import accumulate

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import (QGroupBox, QHeaderView, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from HostCore.devices import history, mark_device, matches
from HostCore.infra.files.config import Config
from HostDesktopGUI.i18n import tr


def _scale(width):
    font = 12 if width < 900 else 13 if width < 1200 else 14 if width < 1500 else 15
    return font, max(6, min(16, round(width / 104)))


def _columns(width, minimums):
    weights = (25, 15, 24, 16, 20)
    # Keep proportions even when the table needs horizontal scrolling.
    for minimum, weight in zip(minimums, weights):
        width = max(width, (100 * minimum + weight - 1) // weight)
    edges = [round(width * percent / 100) for percent in accumulate(weights, initial=0)]
    return [right - left for left, right in zip(edges, edges[1:])]


class DeviceRow(QTreeWidgetItem):
    def __lt__(self, other):
        column = self.treeWidget().sortColumn()
        return self.keys[column] < other.keys[column]


class DevicesPage(QWidget):
    def __init__(self, settings):
        super().__init__()
        self.setObjectName('pageRoot')
        self.settings = settings
        self.rows = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 16)
        self.group = QGroupBox()
        layout.addWidget(self.group)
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
        self.table.setColumnCount(5)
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
        self._resize = QTimer(self, singleShot=True)
        self._resize.timeout.connect(self._fit_table)
        self.table.installEventFilter(self)
        self.table.viewport().installEventFilter(self)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.retranslate()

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
                QGroupBox, QLabel#hintLabel, QTreeWidget#devicesTable,
                QHeaderView, QHeaderView::section, QPushButton {{ font-size: {font}px; }}
                QHeaderView::section {{ padding: {gap - 2}px {gap}px; }}
                QTreeWidget#devicesTable::item {{ padding: 0 {gap}px; }}
                QPushButton {{ padding: {gap // 2}px {gap}px; }}
            ''')
            self.group.layout().setSpacing(gap)
            for row in self.rows.values():
                self._fit_actions(row)

        text = self.table.fontMetrics().horizontalAdvance
        minimums = (text('255.255.255.255') + 2 * gap + 8,
                    text('Requests') + 2 * gap + 24,
                    text('8888-88-88 88:88:88') + 2 * gap + 8,
                    text('Blacklist / Whitelist') + 2 * gap + 8,
                    text('Blacklist') + text('Whitelist') + 7 * gap + 12)
        for column, width in enumerate(_columns(self.table.viewport().width(), minimums)):
            self.table.setColumnWidth(column, width)

    def _fit_actions(self, row):
        _, gap = self._metrics or (13, 10)
        actions = self.table.itemWidget(row, 4)
        bar = actions.layout()
        bar.setContentsMargins(gap, gap // 2, gap, gap // 2)
        bar.setSpacing(gap // 2 + 1)
        row.setSizeHint(4, actions.sizeHint())

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
        self.timer.start(1000)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def retranslate(self):
        self.group.setTitle(tr('连接设备', 'Devices'))
        self.empty.setText(tr('本次运行暂无 HTTP 请求', 'No HTTP requests this session'))
        self.table.setHeaderLabels(['IP', tr('请求次数', 'Requests'), tr('最后请求时间', 'Last request'),
                                    tr('名单状态', 'List status'), tr('操作', 'Actions')])
        self.refresh()

    def refresh(self):
        policy = Config.HttpServer.active
        self.note.setText(tr('本次运行的 HTTP 请求（含拒绝）。标记立即保存，不改变模式：',
                             'HTTP requests this session, including denials. Changes save immediately. Mode stays: ')
                          + (tr('黑名单', 'Blacklist') if policy.ip_check_mode == 'blacklist'
                             else tr('白名单', 'Whitelist')))
        blacklist = set(policy.ip_blacklist)
        whitelist = set(policy.ip_whitelist)
        snapshot = history.snapshot()
        self.empty.setVisible(not snapshot and not self.rows)
        for ip, (count, stamp) in snapshot.items():
            black = matches(ip, blacklist)
            white = matches(ip, whitelist)
            status = ' / '.join(label for matched, label in (
                (black, tr('黑名单', 'Blacklist')), (white, tr('白名单', 'Whitelist'))
            ) if matched) or tr('未记录', 'Unlisted')
            addr = ip_address(ip)
            keys = ((addr.version, int(addr), ip), count, stamp, status, ip)
            if ip not in self.rows:
                row = DeviceRow([ip, '', '', '', ''])
                row.setToolTip(0, ip)
                row.keys = keys
                self.rows[ip] = row
                self.table.addTopLevelItem(row)
                actions = QWidget()
                bar = QHBoxLayout(actions)
                row.buttons = (QPushButton(), QPushButton())
                for button, flag in zip(row.buttons, (True, False)):
                    bar.addWidget(button)
                    button.clicked.connect(lambda checked=False, peer=ip, value=flag: self.mark(peer, value))
                self.table.setItemWidget(row, 4, actions)
            row = self.rows[ip]
            row.keys = keys
            row.setText(1, str(count))
            row.setText(2, datetime.fromtimestamp(stamp // 10**9).strftime('%Y-%m-%d %H:%M:%S'))
            row.setText(3, status)
            row.buttons[0].setText(tr('标黑', 'Blacklist'))
            row.buttons[1].setText(tr('标白', 'Whitelist'))
            row.buttons[0].setEnabled(not black or white)
            row.buttons[1].setEnabled(not white or black)
            self._fit_actions(row)
        if self.rows:
            self.table.sortItems(self.table.sortColumn(), self.table.header().sortIndicatorOrder())

    def mark(self, ip, black):
        page = self.settings()
        http = Config.HttpServer
        if page is not None:
            edits = page.blacklist_edit, page.whitelist_edit
            if any(edit.toPlainText() != '\n'.join(entries) for edit, entries in
                   zip(edits, (http.IP_BLACKLIST, http.IP_WHITELIST))):
                QMessageBox.warning(self, tr('名单尚未保存', 'Unsaved lists'),
                                    tr('请先保存或重载设置中的 IP 名单。', 'Save or reload the IP lists in Settings first.'))
                return
        try:
            mark_device(Config, ip, black)
        except Exception as error:
            QMessageBox.critical(self, tr('保存失败', 'Save Failed'), str(error))
            return
        if page is not None:
            for edit, entries in zip(edits, (http.IP_BLACKLIST, http.IP_WHITELIST)):
                edit.setPlainText('\n'.join(entries))
        self.refresh()
