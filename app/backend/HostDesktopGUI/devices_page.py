# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
from datetime import datetime
from ipaddress import ip_address

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from HostCore.devices import history, mark_device, matches
from HostCore.infra.files.config import Config
from HostDesktopGUI.i18n import tr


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
        self.note = QLabel()
        layout.addWidget(self.note)
        self.table = QTreeWidget()
        self.table.setRootIsDecorated(False)
        self.table.setColumnCount(5)
        self.table.setColumnWidth(0, 180)
        self.table.setColumnWidth(2, 175)
        self.table.setColumnWidth(3, 130)
        self.table.header().setMinimumSectionSize(90)
        self.table.setSortingEnabled(True)
        self.table.sortItems(2, Qt.DescendingOrder)
        layout.addWidget(self.table)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.retranslate()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
        self.timer.start(1000)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def retranslate(self):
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
        for ip, (count, stamp) in history.snapshot().items():
            black = matches(ip, blacklist)
            white = matches(ip, whitelist)
            status = ' / '.join(label for matched, label in (
                (black, tr('黑名单', 'Blacklist')), (white, tr('白名单', 'Whitelist'))
            ) if matched) or tr('未记录', 'Unlisted')
            addr = ip_address(ip)
            keys = ((addr.version, int(addr), ip), count, stamp, status, ip)
            if ip not in self.rows:
                row = DeviceRow([ip, '', '', '', ''])
                row.keys = keys
                self.rows[ip] = row
                self.table.addTopLevelItem(row)
                actions = QWidget()
                bar = QHBoxLayout(actions)
                bar.setContentsMargins(2, 2, 2, 2)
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
            row.setSizeHint(4, self.table.itemWidget(row, 4).sizeHint())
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
