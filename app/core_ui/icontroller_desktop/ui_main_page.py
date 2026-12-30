# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'main_page.ui'
##
## Created by: Qt User Interface Compiler version 6.11.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QComboBox, QFormLayout, QGroupBox,
    QLabel, QLineEdit, QPlainTextEdit, QSizePolicy,
    QSpacerItem, QSpinBox, QVBoxLayout, QWidget)

class Ui_MainPage(object):
    def setupUi(self, pageRoot):
        if not pageRoot.objectName():
            pageRoot.setObjectName(u"pageRoot")
        self.root_layout = QVBoxLayout(pageRoot)
        self.root_layout.setSpacing(12)
        self.root_layout.setObjectName(u"root_layout")
        self.root_layout.setContentsMargins(16, 12, 16, 16)
        self.top_placeholder = QWidget(pageRoot)
        self.top_placeholder.setObjectName(u"top_placeholder")
        self.left_panel = QWidget(self.top_placeholder)
        self.left_panel.setObjectName(u"left_panel")
        self.left_panel.setGeometry(QRect(0, 0, 280, 280))
        self.left_layout = QVBoxLayout(self.left_panel)
        self.left_layout.setSpacing(12)
        self.left_layout.setObjectName(u"left_layout")
        self.left_layout.setContentsMargins(0, 0, 0, 0)
        self.bind_group = QGroupBox(self.left_panel)
        self.bind_group.setObjectName(u"bind_group")
        self.bind_form = QFormLayout(self.bind_group)
        self.bind_form.setObjectName(u"bind_form")
        self.bind_form.setHorizontalSpacing(10)
        self.bind_form.setVerticalSpacing(10)
        self.bind_form.setContentsMargins(12, 24, 12, 12)
        self.host_mode_label = QLabel(self.bind_group)
        self.host_mode_label.setObjectName(u"host_mode_label")
        self.host_mode_label.setMinimumSize(QSize(64, 0))

        self.bind_form.setWidget(0, QFormLayout.ItemRole.LabelRole, self.host_mode_label)

        self.host_mode = QComboBox(self.bind_group)
        self.host_mode.setObjectName(u"host_mode")
        self.host_mode.setMinimumSize(QSize(120, 0))

        self.bind_form.setWidget(0, QFormLayout.ItemRole.FieldRole, self.host_mode)

        self.custom_ip_label = QLabel(self.bind_group)
        self.custom_ip_label.setObjectName(u"custom_ip_label")
        self.custom_ip_label.setMinimumSize(QSize(64, 0))

        self.bind_form.setWidget(1, QFormLayout.ItemRole.LabelRole, self.custom_ip_label)

        self.custom_ip = QLineEdit(self.bind_group)
        self.custom_ip.setObjectName(u"custom_ip")
        self.custom_ip.setMinimumSize(QSize(108, 0))

        self.bind_form.setWidget(1, QFormLayout.ItemRole.FieldRole, self.custom_ip)

        self.bind_hint = QLabel(self.bind_group)
        self.bind_hint.setObjectName(u"bind_hint")
        self.bind_hint.setWordWrap(True)

        self.bind_form.setWidget(2, QFormLayout.ItemRole.SpanningRole, self.bind_hint)


        self.left_layout.addWidget(self.bind_group)

        self.port_group = QGroupBox(self.left_panel)
        self.port_group.setObjectName(u"port_group")
        self.port_form = QFormLayout(self.port_group)
        self.port_form.setObjectName(u"port_form")
        self.port_form.setHorizontalSpacing(10)
        self.port_form.setVerticalSpacing(10)
        self.port_form.setContentsMargins(12, 24, 12, 12)
        self.port_label = QLabel(self.port_group)
        self.port_label.setObjectName(u"port_label")
        self.port_label.setMinimumSize(QSize(64, 0))

        self.port_form.setWidget(0, QFormLayout.ItemRole.LabelRole, self.port_label)

        self.port_spin = QSpinBox(self.port_group)
        self.port_spin.setObjectName(u"port_spin")
        self.port_spin.setMinimumSize(QSize(92, 0))
        self.port_spin.setMinimum(1)
        self.port_spin.setMaximum(65534)

        self.port_form.setWidget(0, QFormLayout.ItemRole.FieldRole, self.port_spin)

        self.port_hint = QLabel(self.port_group)
        self.port_hint.setObjectName(u"port_hint")
        self.port_hint.setWordWrap(True)

        self.port_form.setWidget(1, QFormLayout.ItemRole.SpanningRole, self.port_hint)


        self.left_layout.addWidget(self.port_group)

        self.left_layout.setStretch(0, 3)
        self.left_layout.setStretch(1, 2)
        self.center_panel = QWidget(self.top_placeholder)
        self.center_panel.setObjectName(u"center_panel")
        self.center_panel.setGeometry(QRect(300, 0, 280, 280))
        self.center_layout = QVBoxLayout(self.center_panel)
        self.center_layout.setSpacing(6)
        self.center_layout.setObjectName(u"center_layout")
        self.center_layout.setContentsMargins(0, 0, 0, 0)
        self.above_power = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.center_layout.addItem(self.above_power)

        self.power_button = QWidget(self.center_panel)
        self.power_button.setObjectName(u"power_button")

        self.center_layout.addWidget(self.power_button, 0, Qt.AlignCenter)

        self.statusLabel = QLabel(self.center_panel)
        self.statusLabel.setObjectName(u"statusLabel")
        self.statusLabel.setAlignment(Qt.AlignCenter)

        self.center_layout.addWidget(self.statusLabel)

        self.warningLabel = QLabel(self.center_panel)
        self.warningLabel.setObjectName(u"warningLabel")
        self.warningLabel.setAlignment(Qt.AlignCenter)

        self.center_layout.addWidget(self.warningLabel)

        self.below_status = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.center_layout.addItem(self.below_status)

        self.center_layout.setStretch(0, 1)
        self.center_layout.setStretch(4, 1)
        self.qr_group = QGroupBox(self.top_placeholder)
        self.qr_group.setObjectName(u"qr_group")
        self.qr_group.setGeometry(QRect(600, 0, 280, 280))
        self.qr_layout = QVBoxLayout(self.qr_group)
        self.qr_layout.setSpacing(8)
        self.qr_layout.setObjectName(u"qr_layout")
        self.qr_layout.setContentsMargins(12, 24, 12, 12)
        self.qr_view = QWidget(self.qr_group)
        self.qr_view.setObjectName(u"qr_view")

        self.qr_layout.addWidget(self.qr_view)

        self.qr_url_label = QLabel(self.qr_group)
        self.qr_url_label.setObjectName(u"qr_url_label")
        self.qr_url_label.setAlignment(Qt.AlignCenter)
        self.qr_url_label.setWordWrap(True)

        self.qr_layout.addWidget(self.qr_url_label)

        self.qr_layout.setStretch(0, 1)

        self.root_layout.addWidget(self.top_placeholder)

        self.log_group = QGroupBox(pageRoot)
        self.log_group.setObjectName(u"log_group")
        self.log_layout = QVBoxLayout(self.log_group)
        self.log_layout.setObjectName(u"log_layout")
        self.log_layout.setContentsMargins(12, 24, 12, 12)
        self.log_view = QPlainTextEdit(self.log_group)
        self.log_view.setObjectName(u"log_view")

        self.log_layout.addWidget(self.log_view)


        self.root_layout.addWidget(self.log_group)

        self.root_layout.setStretch(0, 1)
        self.root_layout.setStretch(1, 1)

        self.retranslateUi(pageRoot)
    # setupUi

    def retranslateUi(self, pageRoot):
        pass
    # retranslateUi

