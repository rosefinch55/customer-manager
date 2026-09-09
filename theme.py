# -*- coding: utf-8 -*-
"""界面主题：页面配色与全局样式表"""
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QPushButton, QTableWidget, QHeaderView, QLabel, QLineEdit, QComboBox, QDateEdit, QTextEdit, QDialog, QSpinBox, QDoubleSpinBox, QAbstractItemView, QScrollArea
)


PAGE_COLORS = {
    'stats':     {'banner': '#c8e6cd', 'accent': '#1ea64a', 'icon': '📊'},
    'customers': {'banner': '#c5b0f4', 'accent': '#5645d4', 'icon': '👥'},
    'products':  {'banner': '#f4ecd6', 'accent': '#7a5a00', 'icon': '📦'},
    'orders':    {'banner': '#efd4d4', 'accent': '#cc3333', 'icon': '🧾'},
    'view':      {'banner': '#dceeb1', 'accent': '#3a7a00', 'icon': '🔗'},
}


STYLESHEET = """
/* =============================================
   Figma 色块风 Design System
   柔和色块 + 轻盈视觉
   ============================================= */

QMainWindow {
    background-color: #f7f7f5;
}

/* ======= 顶部导航 ======= */
#topNav {
    background-color: #ffffff;
    border-bottom: 1px solid #e6e6e6;
    min-height: 56px;
    max-height: 56px;
}

#navLogo {
    font-size: 16px;
    font-weight: 700;
    color: #2d2d2b;
    padding: 0 24px 0 24px;
}

.topNavBtn {
    background-color: transparent;
    color: #5d5b54;
    border: none;
    border-radius: 50px;
    padding: 8px 18px;
    font-size: 14px;
    font-weight: 500;
}

.topNavBtn:hover {
    background-color: #f0eeec;
    color: #2d2d2b;
}

.topNavBtn_active {
    background-color: #eee8ff !important;
    color: #5645d4 !important;
    font-weight: 600;
}

#exportBtn {
    background-color: #5645d4;
    color: #ffffff;
    border: none;
    border-radius: 50px;
    padding: 8px 20px;
    font-size: 13px;
    font-weight: 600;
}

#exportBtn:hover {
    background-color: #4536c2;
}

/* ======= 内容区 ======= */
#contentArea {
    background-color: #f7f7f5;
}

/* ======= 彩色头部 ======= */
#pageBanner {
    border-radius: 16px;
    margin-bottom: 0px;
}

#bannerTitle {
    font-size: 28px;
    font-weight: 600;
    color: #2d2d2b;
    letter-spacing: -0.5px;
}

#bannerDesc {
    font-size: 14px;
    color: #5d5b54;
    margin-top: 4px;
}

/* ======= 白色卡片 ======= */
#dataCard {
    background-color: #ffffff;
    border: 1px solid #e6e6e6;
    border-radius: 12px;
    padding: 0px;
}

/* ======= 表格 ======= */
QTableCornerButton::section {
    background-color: #f7f7f5;
    border: none;
}

QHeaderView:vertical {
    background-color: #f7f7f5;
    border: none;
}

QHeaderView::section:vertical {
    background-color: #f7f7f5;
    color: #a0a0a0;
    font-size: 10px;
    font-weight: 500;
    padding: 4px 6px;
    border: none;
    border-bottom: 1px solid #f1f1f1;
    min-width: 28px;
    max-width: 28px;
}

QTableWidget {
    background-color: #ffffff;
    border: none;
    border-radius: 12px;
    gridline-color: #f1f1f1;
    font-size: 13px;
    outline: none;
    color: #2d2d2b;
}

QTableWidget::item {
    padding: 18px 12px;
    border-bottom: 1px solid #f1f1f1;
    color: #2d2d2b;
}

QTableWidget::item:alternate {
    background-color: #fafaf9;
}

QTableWidget::item:selected {
    background-color: #eee8ff;
    color: #2d2d2b;
    font-weight: 600;
}

QHeaderView::section {
    background-color: #f7f7f5;
    color: #787671;
    font-weight: 600;
    font-size: 11px;
    padding: 16px 12px;
    border: none;
    border-bottom: 1px solid #e6e6e6;
    border-right: 1px solid #f1f1f1;
    text-transform: uppercase;
    letter-spacing: 0.6px;
}

QHeaderView::section:last {
    border-right: none;
}

QHeaderView::section:hover {
    background-color: #f0eeec;
}

/* ======= 按钮 (pill 形状) ======= */
QPushButton {
    border-radius: 50px;
    padding: 8px 20px;
    font-size: 13px;
    font-weight: 600;
    min-height: 16px;
}

.btn_primary {
    background-color: #5645d4;
    color: #ffffff;
    border: none;
}

.btn_primary:hover {
    background-color: #4536c2;
}

.btn_success {
    background-color: #1ea64a;
    color: #ffffff;
    border: none;
}

.btn_success:hover {
    background-color: #178a3c;
}

.btn_danger {
    background-color: #ff3d8b;
    color: #ffffff;
    border: none;
}

.btn_danger:hover {
    background-color: #e6006b;
}

.btn_warning {
    background-color: #f4ecd6;
    color: #7a5a00;
    border: none;
}

.btn_warning:hover {
    background-color: #e8dcc0;
}

.btn_outline {
    background-color: #ffffff;
    color: #2d2d2b;
    border: 1px solid #e6e6e6;
}

.btn_outline:hover {
    border-color: #c8c4be;
    background-color: #fafaf9;
}

.expandBtn {
    background-color: transparent;
    color: #5645d4;
    border: 1px solid #d4cef0;
    border-radius: 50px;
    padding: 7px 18px;
    font-size: 12px;
    font-weight: 500;
}

.expandBtn:hover {
    background-color: #f5f3ff;
    color: #4536c2;
    border-color: #5645d4;
}

/* ======= 输入框 ======= */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    border: 1px solid #e6e6e6;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    background-color: #ffffff;
    color: #2d2d2b;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #5645d4;
}

QDateEdit {
    border: 1px solid #e6e6e6;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    background-color: #ffffff;
    color: #2d2d2b;
}

QDateEdit:focus {
    border-color: #5645d4;
}

QDateEdit::drop-down {
    width: 24px;
    subcontrol-position: top right;
    border: 1px solid #e6e6e6;
    border-top-right-radius: 8px;
    border-bottom-right-radius: 8px;
    background: #f7f7f5;
}

QDateEdit::drop-down:hover {
    background: #eee8ff;
}

QCalendarWidget {
    background-color: #ffffff;
    border: 1px solid #e6e6e6;
    border-radius: 12px;
    padding: 4px;
}

QCalendarWidget QWidget#qt_calendar_navigationbar {
    background-color: #f7f7f5;
    border-bottom: 1px solid #eeeeee;
    padding: 8px 12px;
}

QCalendarWidget QToolButton {
    color: #2d2d2b;
    background-color: #ffffff;
    border: 1px solid #e6e6e6;
    border-radius: 6px;
    padding: 4px 12px;
    font-size: 13px;
    font-weight: 600;
}

QCalendarWidget QToolButton:hover {
    background-color: #f7f7f5;
    border-color: #d0d0d0;
}

QCalendarWidget QToolButton:pressed {
    background-color: #eeeeee;
}

QCalendarWidget QSpinBox {
    border: 1px solid #e6e6e6;
    border-radius: 6px;
    padding: 2px 8px;
    background: #ffffff;
    color: #2d2d2b;
    font-size: 13px;
}

QCalendarWidget QAbstractItemView {
    font-size: 13px;
    color: #2d2d2b;
    background-color: #ffffff;
    selection-background-color: #e8e6e2;
    selection-color: #2d2d2b;
    border: none;
    outline: none;
}

QCalendarWidget QAbstractItemView:enabled {
    font-size: 13px;
}

QCalendarWidget QWidget#qt_calendar_prevmonth,
QCalendarWidget QWidget#qt_calendar_nextmonth {
    border: none;
    background: transparent;
    padding: 4px;
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #2d2d2b;
    selection-background-color: #eee8ff;
    border: 1px solid #e6e6e6;
}

QComboBox QAbstractItemView QScrollBar:vertical {
    background: transparent;
    width: 6px;
}

QComboBox QAbstractItemView QScrollBar::handle:vertical {
    background: #c8c4be;
    border-radius: 3px;
    min-height: 20px;
}

QComboBox QAbstractItemView QScrollBar::handle:vertical:hover {
    background: #a4a097;
}

QComboBox QAbstractItemView QScrollBar::add-line:vertical,
QComboBox QAbstractItemView QScrollBar::sub-line:vertical {
    height: 0;
}

QTextEdit {
    border: 1px solid #e6e6e6;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    background-color: #ffffff;
    color: #2d2d2b;
}

QTextEdit:focus {
    border-color: #5645d4;
}

/* ======= 统计卡片 ======= */
.statCard {
    background: #ffffff;
    border-radius: 12px;
    padding: 20px 22px;
    border: 1px solid #e6e6e6;
}

.statLabel {
    font-size: 12px;
    color: #787671;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.3px;
}

.statValue {
    font-size: 28px;
    font-weight: 600;
    color: #2d2d2b;
    padding-top: 6px;
    letter-spacing: -0.5px;
}

/* ======= 侧边面板 ======= */
#sidePanel {
    background-color: #ffffff;
    border-left: 1px solid #e6e6e6;
}

#sidePanelHeader {
    background-color: #ffffff;
    border-bottom: 1px solid #f1f1f1;
}

#sidePanelClose {
    background-color: transparent;
    border: none;
    border-radius: 8px;
    font-size: 16px;
    color: #787671;
}

#sidePanelClose:hover {
    background-color: #f0eeec;
    color: #2d2d2b;
}

#sidePanelFooter {
    background-color: #ffffff;
    border-top: 1px solid #f1f1f1;
}

/* ======= 分组框 ======= */
QGroupBox {
    font-size: 14px;
    font-weight: 600;
    color: #2d2d2b;
    border: 1px solid #e6e6e6;
    border-radius: 12px;
    margin-top: 10px;
    padding-top: 20px;
    background: #ffffff;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 15px;
    padding: 0 8px;
}

/* ======= 搜索框 ======= */
.searchBox {
    border: 1px solid #e6e6e6;
    border-radius: 8px;
    padding: 8px 14px;
    font-size: 13px;
    background-color: #ffffff;
    min-width: 220px;
    color: #2d2d2b;
}

.searchBox:focus {
    border-color: #5645d4;
}

/* ======= 工具栏 ======= */
#toolbar {
    background-color: transparent;
    border: none;
    padding: 16px 0px;
}

/* ======= 滚动区域 ======= */
QScrollArea {
    background-color: #f7f7f5;
    border: none;
}

QScrollArea > QWidget {
    background-color: #f7f7f5;
}

QScrollArea > QWidget > QWidget {
    background-color: #f7f7f5;
}

/* ======= 滚动条 ======= */
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #c8c4be;
    border-radius: 4px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background: #a4a097;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}

"""


DIALOG_STYLE = """
QDialog {
    background-color: #ffffff;
}
QDialog QLabel#dialogTitle {
    font-size: 20px;
    font-weight: 600;
    color: #2d2d2b;
}
QDialog QTableCornerButton::section {
    background-color: #ffffff;
    border: none;
}
QDialog QHeaderView:vertical {
    background-color: #ffffff;
    border: none;
}
QDialog QHeaderView::section:vertical {
    background-color: #ffffff;
    color: #a0a0a0;
    font-size: 10px;
    font-weight: 500;
    padding: 4px 6px;
    border: none;
    border-bottom: 1px solid #f1f1f1;
    min-width: 28px;
    max-width: 28px;
}
QDialog QTableWidget {
    background-color: #ffffff;
    border: 1px solid #e6e6e6;
    border-radius: 8px;
    gridline-color: #f1f1f1;
    font-size: 13px;
}
QDialog QTableWidget::item {
    padding: 14px 10px;
    border-bottom: 1px solid #f1f1f1;
    color: #2d2d2b;
}
QDialog QTableWidget::item:alternate {
    background-color: #fafaf9;
}
QDialog QHeaderView::section {
    background-color: #f7f7f5;
    color: #787671;
    font-weight: 600;
    font-size: 11px;
    padding: 14px 10px;
    border: none;
    border-bottom: 1px solid #e6e6e6;
    border-right: 1px solid #f1f1f1;
}
"""
