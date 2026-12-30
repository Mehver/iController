# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from xml.etree import ElementTree

import pytest

from ._paths import CORE_UI


def test_main_page_form():
    source = CORE_UI / 'forms/main_page.ui'
    form = ElementTree.parse(source)
    assert form.find('.//customwidget') is None
    assert form.find('.//header') is None
    assert form.find('widget').get('name') == 'pageRoot'
    widgets = {w.get('name'): w.get('class') for w in form.iter('widget')}
    assert widgets['host_mode'] == 'QComboBox'
    assert widgets['power_button'] == widgets['qr_view'] == 'QWidget'
    assert widgets['qr_url_label'] == 'QLabel'
    assert widgets['log_view'] == 'QPlainTextEdit'


@pytest.fixture
def page(monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM', 'offscreen')
    pytest.importorskip('PySide6')
    pytest.importorskip('segno')
    from PySide6.QtWidgets import QApplication
    from icontroller_desktop import main_page as panel
    from icontroller_desktop.ui_main_page import Ui_MainPage

    assert panel.Ui_MainPage is Ui_MainPage

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(panel, 'detect_local_ip', lambda: '192.168.1.23')
    monkeypatch.setattr(panel, 'check_bind', lambda *_: (True, '', ''))
    monkeypatch.setattr(panel.Config.HttpServer, 'HOST', '0.0.0.0')
    monkeypatch.setattr(panel.Config.HttpServer, 'PORT', 3030)
    widget = panel.MainPage()
    widget.resize(1000, 650)
    widget.show()
    app.processEvents()
    yield widget
    widget.close()
    widget.deleteLater()


def test_main_page_layout(page):
    from icontroller_desktop.widgets import LinkLabel, LogView, PowerButton, QRCodeView

    for name, cls in [('power_button', PowerButton), ('qr_view', QRCodeView), ('log_view', LogView)]:
        assert page.findChildren(cls, name) == [getattr(page, name)]
    assert isinstance(page.qr_url_label, LinkLabel) and page.qr_url_label.wordWrap()
    assert page.qr_layout.itemAt(0).widget() is page.qr_view
    assert page.qr_layout.itemAt(1).widget() is page.qr_url_label
    assert page.qr_layout.stretch(0) == 1
    assert page.log_layout.itemAt(0).widget() is page.log_view
    assert page.objectName() == 'pageRoot'
    assert page.status_label.objectName() == 'statusLabel'
    assert page.dirty_label.objectName() == 'warningLabel'
    assert page.dirty_label.isHidden() and page.custom_ip.isHidden()
    assert page.focusWidget() is page.host_mode
    assert page.status_label.property('running') is False
    assert page.qr_url_label.objectName() == 'hintLabel'
    assert page.layout().getContentsMargins() == (16, 12, 16, 16)
    assert page.layout().spacing() == 12
    assert page.layout().itemAt(0).widget() is page._top
    assert page.center_panel.layout().itemAt(1).widget() is page.power_button
    for panel in (page.left_panel, page.center_panel, page.qr_group):
        assert panel.width() == panel.height() == page._top.height()
    assert (page.port_spin.minimum(), page.port_spin.maximum()) == (1, 65534)
    assert page.log_group.minimumHeight() == 72


def test_log_view_uses_fixed_pitch_font(page):
    from PySide6.QtGui import QFontInfo, QFontMetrics

    assert QFontInfo(page.log_view.font()).fixedPitch()
    metrics = QFontMetrics(page.log_view.font())
    assert len({metrics.horizontalAdvance(c) for c in 'iM \\'}) == 1


def test_main_page_signals(page):
    events = []
    page.start_requested.connect(lambda host, port: events.append((host, port)))
    page.stop_requested.connect(lambda: events.append('stop'))
    page.host_mode.setCurrentIndex(3)
    assert page.custom_ip.isVisible() and page.custom_ip.property('invalid')
    assert page.bind_hint.objectName() == 'errorLabel'
    assert not page.power_button.isEnabled()
    page.custom_ip.setText('192.168.1.23')
    page.port_spin.setValue(4040)
    assert page.bind_hint.objectName() == 'hintLabel'
    page.power_button.click()
    page.power_button.click()
    assert events == [('192.168.1.23', 4040), 'stop']
    page.append_log('运行日志\n')
    assert page.log_view.toPlainText() == '运行日志\n'
