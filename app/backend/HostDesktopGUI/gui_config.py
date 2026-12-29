# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from colorsys import hsv_to_rgb, rgb_to_hsv
from pathlib import Path

# 应用名称和版本（标题栏会用到）
APP_NAME = "iController"

# 当前目录
BASE_DIR = Path(__file__).resolve().parent

# 应用图标（ico / png 均可，Windows 上推荐 ico）
ASSETS_DIR = BASE_DIR / "assets"
APP_ICON_PATH = ASSETS_DIR / "256a.ico"

# 控件小图标（QSS image: url() 使用，绝对路径在打包/开发环境均可解析）
ARROW_DOWN_LIGHT = (ASSETS_DIR / "arrow-down-light.png").as_posix()
ARROW_DOWN_DARK = (ASSETS_DIR / "arrow-down-dark.png").as_posix()
CHECK_WHITE = (ASSETS_DIR / "check-white.png").as_posix()

THEME_LIGHT = "light"
THEME_DARK = "dark"
UI_FONTS = ('Segoe UI', 'Microsoft YaHei UI', 'Microsoft YaHei', 'PingFang SC', 'Noto Sans CJK SC', 'SimHei')

_theme = THEME_LIGHT


def set_theme(theme: str):
    global _theme
    _theme = theme if theme in (THEME_LIGHT, THEME_DARK) else THEME_LIGHT


def theme() -> str:
    return _theme


def system_theme() -> str:
    """跟随系统的亮暗主题（检测失败时按亮色处理）。"""
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QGuiApplication

        scheme = QGuiApplication.styleHints().colorScheme()
        return THEME_DARK if scheme == Qt.ColorScheme.Dark else THEME_LIGHT
    except Exception:
        return THEME_LIGHT


THEME_COLOR = '#0891b2'

# 亮 / 暗两列。每档为 (灰度中点, 染色跨度, 相对主色的色相偏移°)。
# 中点 = (max + min) / 2，跨度 = max - min，换色不改变各档的明暗与染色强度。
_TONES = {
    'window':            ((237.5, 9, 22), (29, 2, 48)),
    'card':              ((255, 0, 0), (43.5, 3, 48)),
    'border':            ((227.5, 9, 22), (63.5, 5, 48)),
    'text':              ((43, 24, 23), (229.5, 3, 48)),
    'text_secondary':    ((101.5, 21, 22), (165.5, 9, 48)),
    'accent':            ((93, 170, 0), (136, 204, -3.7)),
    'accent_hover':      ((79, 130, 1.3), (176, 146, -4.7)),
    'accent_pressed':    ((69, 96, 3), (109, 206, -3)),
    'accent_disabled':   ((177, 100, -2.6), (71.5, 85, -2)),
    'accent_soft':       ((230.5, 47, -7), (44, 52, 0)),
    'accent_fg':         ((255, 0, 0), (38, 60, 5)),
    'input_bg_disabled': ((240.5, 5, 22), (43.5, 3, 48)),
    'input_border':      ((202, 14, 22), (86.5, 9, 48)),
    'nav_bg':            ((230.5, 7, 22), (43.5, 3, 48)),
    'power_off_fg':      ((87, 24, 23), (214, 4, 48)),
    'power_disabled_bg': ((211, 12, 23), (50, 4, 48)),
    'placeholder_fg':    ((149, 16, 26), (117.5, 9, 48)),
    'log_bg':            ((255, 0, 0), (21, 2, 48)),
    'qr_bg':             ((255, 0, 0), (236, 4, 22)),
    'qr_fg':             ((18, 10, 23), (15, 6, 23)),
    'registration_fg':   ((89, 0, 0), (200, 0, 0)),
    'registration_bg':   ((246, 0, 0), (52, 0, 0)),
    'registration_hover': ((232, 0, 0), (66, 0, 0)),
    'registration_pressed': ((218, 0, 0), (80, 0, 0)),
    'registration_disabled': ((130, 0, 0), (146, 0, 0)),
}


def build_palettes(color: str) -> dict:
    """用一个 #RRGGBB 的色相生成两套配色；无彩色输入生成灰阶。"""
    hue, saturation, _ = rgb_to_hsv(*(v / 255 for v in bytes.fromhex(color.removeprefix('#'))))

    def tone(gray, span, offset):
        channels = hsv_to_rgb((hue + offset / 360) % 1, 1, 1)
        if not saturation:
            span = 0
        return '#' + bytes(round(gray + span * (v - 0.5)) for v in channels).hex()

    light, dark = ({key: tone(*pair[i]) for key, pair in _TONES.items()} for i in (0, 1))
    light.update(warning='#d97706', error='#dc2626', error_bg='#fef2f2', arrow=ARROW_DOWN_LIGHT,
                 nav_hover='rgba(255, 255, 255, 0.55)', input_bg=light['card'],
                 power_off_bg=light['nav_bg'], qr_border=light['border'])
    dark.update(warning='#f59e0b', error='#f87171', error_bg='#451a1a', arrow=ARROW_DOWN_DARK,
                nav_hover='rgba(0, 0, 0, 0.35)', input_bg=dark['window'],
                power_off_bg=dark['border'], qr_border=dark['qr_fg'])
    for p in (light, dark):
        p.update(running=p['accent'], running_fg=p['accent_fg'], nav_checked=p['input_bg'],
                 menu_hover=p['accent_soft'], power_disabled_fg=p['placeholder_fg'],
                 placeholder_border=p['input_border'], log_fg=p['text'])
        for role in ('running', 'power_off_bg'):
            rgb = bytes.fromhex(p[role][1:])
            for state, factor in (('hover', 1.08), ('pressed', 1.15)):
                p[f'{role}_{state}'] = '#' + bytes(round(v / factor) for v in rgb).hex()
    return {THEME_LIGHT: light, THEME_DARK: dark}


_PALETTES = build_palettes(THEME_COLOR)


def palette() -> dict:
    """当前主题的调色板（自绘组件直接读取）。"""
    return _PALETTES[_theme]


def build_stylesheet() -> str:
    """按当前主题生成全局样式表（配合 Fusion 风格使用）。"""
    p = palette()
    families = ', '.join(f'"{name}"' for name in UI_FONTS)
    return f"""
QWidget {{
    font-family: {families}, sans-serif;
    font-size: 13px;
    color: {p['text']};
}}
QWidget#appRoot {{
    background: {p['window']};
}}
/* 两个页面根控件：不透明填充窗口色，避免下层 QGraphicsView 的
   调色板默认背景透出（亮暗主题下与 appRoot 不一致） */
QWidget#pageRoot {{
    background: {p['window']};
}}
QDialog, QMessageBox {{
    background: {p['window']};
}}

/* ---- 顶部导航 ---- */
QWidget#navBar {{
    background: {p['nav_bg']};
    border-radius: 9px;
}}
QPushButton#navButton {{
    border: none;
    border-radius: 7px;
    padding: 7px 30px;
    font-size: 14px;
    color: {p['text_secondary']};
    background: transparent;
}}
QPushButton#navButton:hover {{
    background: {p['nav_hover']};
}}
QPushButton#navButton:checked {{
    background: {p['nav_checked']};
    color: {p['accent']};
    font-weight: 600;
}}

/* ---- 卡片式分组 ---- */
QGroupBox {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 10px;
    margin-top: 14px;
    padding-top: 8px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 4px;
    color: {p['text']};
}}

QLabel#qrSurface {{
    background: {p['qr_bg']}; color: {p['qr_fg']};
    border: 1px solid {p['qr_border']};
    font-size: 13px; font-weight: 400;
}}
QTreeWidget#devicesTable {{
    background: {p['log_bg']};
    border: 1px solid {p['border']};
    border-radius: 6px;
    padding: 4px;
    selection-background-color: {p['accent_soft']};
    selection-color: {p['text']};
}}
QTreeWidget#devicesTable QHeaderView {{ background: {p['window']}; }}
QWidget#deviceActions {{ background: transparent; }}
QTreeWidget#devicesTable QHeaderView::section {{
    background: {p['window']};
    color: {p['text_secondary']};
    border: none;
    border-bottom: 1px solid {p['border']};
    padding: 8px 10px;
}}
QTreeWidget#devicesTable::item {{
    background: {p['log_bg']};
    padding: 0 10px;
    border-bottom: 1px solid {p['border']};
}}
QTreeWidget#devicesTable::item:hover {{ background: {p['window']}; }}
QTreeWidget#devicesTable::item:selected {{ background: {p['accent_soft']}; }}
QTreeWidget#devicesTable QPushButton:disabled {{
    color: {p['placeholder_fg']};
    background: {p['input_bg_disabled']};
    border-color: {p['border']};
}}

/* ---- 输入控件 ---- */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit {{
    background: {p['input_bg']};
    border: 1px solid {p['input_border']};
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: {p['accent_soft']};
    selection-color: {p['text']};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QComboBox:focus, QPlainTextEdit:focus {{
    border: 1px solid {p['accent']};
}}
QLineEdit[invalid="true"], QPlainTextEdit[invalid="true"] {{
    border: 1px solid {p['error']};
    background: {p['error_bg']};
}}
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
    background: {p['input_bg_disabled']};
    color: {p['placeholder_fg']};
}}

/* 数字输入框：隐藏无意义的上下按钮（键盘/滚轮仍可调节） */
QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
    width: 0px;
    border: none;
}}

/* 下拉框：补下拉展开提示箭头 */
QComboBox::drop-down {{
    border: none;
    width: 26px;
}}
QComboBox::down-arrow {{
    image: url({p['arrow']});
    width: 12px;
    height: 12px;
}}
QComboBox QAbstractItemView {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['border']};
    selection-background-color: {p['accent_soft']};
    selection-color: {p['text']};
    outline: none;
}}

/* 勾选框：选中为强调色底 + 白色勾选符号，保证两种主题下的对比度 */
QCheckBox {{
    spacing: 8px;
    font-weight: 400;
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {p['input_border']};
    border-radius: 4px;
    background: {p['input_bg']};
}}
QCheckBox::indicator:hover {{
    border-color: {p['accent']};
}}
QCheckBox::indicator:checked {{
    background: {p['accent']};
    border-color: {p['accent']};
    image: url({CHECK_WHITE});
}}
QCheckBox::indicator:disabled {{
    background: {p['input_bg_disabled']};
}}

/* ---- 按钮 ---- */
QPushButton {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['input_border']};
    border-radius: 6px;
    padding: 6px 16px;
}}
QPushButton:enabled:hover {{
    background: {p['accent_soft']};
}}
QPushButton#primaryButton {{
    background: {p['accent']};
    color: {p['accent_fg']};
    border: none;
    border-radius: 8px;
    padding: 9px 24px;
    font-weight: 600;
}}
QPushButton#primaryButton:hover {{ background: {p['accent_hover']}; }}
QPushButton#primaryButton:pressed {{ background: {p['accent_pressed']}; }}
QPushButton#primaryButton:disabled {{ background: {p['accent_disabled']}; }}

QPushButton#secondaryButton {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['input_border']};
    border-radius: 8px;
    padding: 9px 24px;
}}
QPushButton#secondaryButton:hover {{ background: {p['accent_soft']}; }}

QLabel#quickStatus, QPushButton#registrationAction {{ color: {p['registration_fg']}; }}
QPushButton#registrationAction {{
    background: {p['registration_bg']};
    border: 1px solid {p['input_border']}; border-radius: 8px;
}}
QPushButton#registrationAction:enabled:hover {{
    background: {p['registration_hover']};
}}
QPushButton#registrationAction:enabled:pressed {{
    background: {p['registration_pressed']};
}}
QPushButton#registrationAction:disabled {{
    background: {p['card']}; color: {p['registration_disabled']}; border-color: {p['border']};
}}

/* ---- 文本标签 ---- */
QLabel#hintLabel {{ color: {p['text_secondary']}; font-weight: 400; }}
QLabel#warningLabel {{ color: {p['warning']}; font-weight: 400; }}
QLabel#errorLabel {{ color: {p['error']}; font-weight: 400; }}
QLabel#statusLabel {{ font-size: 15px; font-weight: 600; color: {p['text_secondary']}; }}
QLabel#statusLabel[running="true"] {{ color: {p['running']}; }}

/* ---- 菜单（含托盘右键菜单）：文字与背景保持对比色 ---- */
QMenu {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    padding: 6px;
}}
QMenu::item {{
    padding: 7px 28px 7px 20px;
    border-radius: 5px;
    background: transparent;
    color: {p['text']};
}}
QMenu::item:selected {{
    background: {p['menu_hover']};
    color: {p['text']};
}}
QMenu::item:disabled {{
    color: {p['placeholder_fg']};
}}

/* ---- 滚动区域 / 滚动条 ---- */
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {p['input_border']};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: {p['text_secondary']};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {p['input_border']};
    border-radius: 5px;
    min-width: 30px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {p['text_secondary']};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: none;
}}

QToolTip {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['border']};
    padding: 4px 6px;
}}
"""
