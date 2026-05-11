import sys
import os
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QLabel, QLineEdit, QComboBox, QDateEdit, QTextEdit,
    QDialog, QMessageBox, QFileDialog, QFrame,
    QSpinBox, QDoubleSpinBox, QAbstractItemView, QStackedWidget,
    QCheckBox, QScrollArea
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib
matplotlib.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun']
matplotlib.rcParams['axes.unicode_minus'] = False
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QColor, QPalette
import database as db
import math


def safe_str(val):
    if val is None:
        return ''
    s = str(val)
    return '' if s == 'nan' or s == 'None' else s


def setup_row_numbers(table):
    table.verticalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
    def renumber():
        for i in range(table.rowCount()):
            if not table.verticalHeaderItem(i):
                table.setVerticalHeaderItem(i, QTableWidgetItem())
            table.verticalHeaderItem(i).setText(str(i + 1))
    def on_section_moved(*_):
        renumber()
    table.model().rowsInserted.connect(lambda *_: renumber())
    table.model().rowsRemoved.connect(lambda *_: renumber())
    table.horizontalHeader().sectionMoved.connect(on_section_moved)
    renumber()


def make_number_item(value, fmt='.2f'):
    item = QTableWidgetItem()
    try:
        num = float(value) if value is not None and value != '' else 0
    except (ValueError, TypeError):
        num = 0
    if math.isnan(num):
        item.setData(Qt.ItemDataRole.UserRole, 0)
        item._numeric = True
        item.setText('')
        return item
    item.setData(Qt.ItemDataRole.UserRole, num)
    item._numeric = True
    text = f'{num:{fmt}}' if num != 0 or (value is not None and value != '') else ''
    item.setText(text)
    return item


def make_int_item(value):
    item = QTableWidgetItem()
    try:
        num = int(float(value)) if value is not None and value != '' else 0
    except (ValueError, TypeError):
        num = 0
    if math.isnan(num) if isinstance(num, float) else False:
        item.setData(Qt.ItemDataRole.UserRole, 0)
        item._numeric = True
        item.setText('')
        return item
    item.setData(Qt.ItemDataRole.UserRole, num)
    item._numeric = True
    text = str(num) if num != 0 or (value is not None and value != '') else ''
    item.setText(text)
    return item


_original_lt = QTableWidgetItem.__lt__
def _numeric_lt(self, other):
    if hasattr(self, '_numeric') and self._numeric:
        return self.data(Qt.ItemDataRole.UserRole) < other.data(Qt.ItemDataRole.UserRole)
    return _original_lt(self, other)
QTableWidgetItem.__lt__ = _numeric_lt


class LimitedCombo(QComboBox):
    MAX_VISIBLE = 15
    def showPopup(self):
        row_h = self.view().sizeHintForRow(0) or 24
        n = min(self.MAX_VISIBLE, self.count()) if self.count() > 0 else 1
        h = row_h * n
        self.view().setFixedHeight(h)
        popup = self.view().parentWidget()
        if popup:
            popup.setFixedHeight(h + popup.frameWidth() * 2)
        super().showPopup()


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


class TableDialog(QDialog):
    def __init__(self, title, columns, labels, data_df, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(900, 600)
        self.setStyleSheet(DIALOG_STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title_label = QLabel(title)
        title_label.setObjectName('dialogTitle')
        layout.addWidget(title_label)

        table = QTableWidget()
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setAlternatingRowColors(True)
        table.setSortingEnabled(True)
        table.setColumnCount(len(columns))
        table.setHorizontalHeaderLabels(labels)
        table.setRowCount(len(data_df))

        for i, (_, row) in enumerate(data_df.iterrows()):
            for j, col in enumerate(columns):
                val = row.get(col)
                if val is None:
                    table.setItem(i, j, QTableWidgetItem(''))
                elif col in ('总消费金额', '总成本金额', '盈利金额', '价格', '成本每件', '总销售额', '总利润'):
                    item = make_number_item(val)
                    if col == '盈利金额' or col == '总利润':
                        fv = float(val)
                        if fv > 0:
                            item.setForeground(QColor('#1ea64a'))
                        elif fv < 0:
                            item.setForeground(QColor('#cc3333'))
                    table.setItem(i, j, item)
                elif col in ('总销量', '消费次数'):
                    table.setItem(i, j, make_int_item(val))
                elif col in ('消费金额(元)',):
                    table.setItem(i, j, make_number_item(val))
                elif col == '最近消费(天前)':
                    v = int(float(val)) if val is not None and val != '' else 0
                    table.setItem(i, j, QTableWidgetItem('-' if v >= 9999 else str(v)))
                else:
                    table.setItem(i, j, QTableWidgetItem(safe_str(val)))

        table.setSortingEnabled(True)
        table.horizontalHeader().setStretchLastSection(True)
        table.resizeColumnsToContents()
        # 客户ID和昵称列扩宽100%
        for j, col in enumerate(columns):
            if col in ('客户ID', '昵称'):
                table.setColumnWidth(j, table.columnWidth(j) * 2)
        setup_row_numbers(table)
        layout.addWidget(table, 1)

        close_btn = QPushButton('关闭')
        close_btn.setProperty('class', 'btn_primary')
        close_btn.setFixedWidth(100)
        close_btn.clicked.connect(self.accept)
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)


class PageBanner(QFrame):
    def __init__(self, title, desc='', color='#c8e6cd', parent=None):
        super().__init__(parent)
        self.setObjectName('pageBanner')
        self.setStyleSheet(f'#pageBanner {{ background-color: {color}; }}')
        self.setFixedHeight(120)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(4)

        t = QLabel(title)
        t.setObjectName('bannerTitle')
        t.setStyleSheet('background: transparent;')
        layout.addWidget(t)

        if desc:
            d = QLabel(desc)
            d.setObjectName('bannerDesc')
            d.setStyleSheet('background: transparent;')
            layout.addWidget(d)

        layout.addStretch()


class SidePanel(QFrame):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName('sidePanel')
        self.setFixedWidth(420)
        self.setVisible(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName('sidePanelHeader')
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(20, 16, 16, 16)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet('font-size: 16px; font-weight: 600; color: #000000;')
        h_layout.addWidget(self.title_label)
        h_layout.addStretch()

        close_btn = QPushButton('✕')
        close_btn.setObjectName('sidePanelClose')
        close_btn.setFixedSize(32, 32)
        close_btn.clicked.connect(self.close_panel)
        h_layout.addWidget(close_btn)

        layout.addWidget(header)

        self.form_scroll = QScrollArea()
        self.form_scroll.setWidgetResizable(True)
        self.form_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.form_scroll.setStyleSheet('background: #ffffff;')

        form_container = QWidget()
        self.form_layout = QVBoxLayout(form_container)
        self.form_layout.setContentsMargins(20, 20, 20, 20)
        self.form_layout.setSpacing(16)

        self.form_scroll.setWidget(form_container)
        layout.addWidget(self.form_scroll, 1)

        footer = QFrame()
        footer.setObjectName('sidePanelFooter')
        f_layout = QHBoxLayout(footer)
        f_layout.setContentsMargins(20, 12, 20, 12)

        cancel_btn = QPushButton('取消')
        cancel_btn.setProperty('class', 'btn_outline')
        cancel_btn.clicked.connect(self.close_panel)
        f_layout.addWidget(cancel_btn)

        self.save_btn = QPushButton('保存')
        self.save_btn.setProperty('class', 'btn_primary')
        self.save_btn.clicked.connect(self._on_save)
        f_layout.addWidget(self.save_btn)

        layout.addWidget(footer)

        self.widgets = {}
        self._save_callback = None
        self._field_defs = []

    @staticmethod
    def _fix_calendar_palette(widget):
        p = widget.palette()
        p.setColor(QPalette.ColorRole.Base, QColor('#ffffff'))
        p.setColor(QPalette.ColorRole.Window, QColor('#f7f7f5'))
        p.setColor(QPalette.ColorRole.Button, QColor('#ffffff'))
        p.setColor(QPalette.ColorRole.Highlight, QColor('#e8e6e2'))
        p.setColor(QPalette.ColorRole.HighlightedText, QColor('#2d2d2b'))
        p.setColor(QPalette.ColorRole.Text, QColor('#2d2d2b'))
        p.setColor(QPalette.ColorRole.ButtonText, QColor('#2d2d2b'))
        p.setColor(QPalette.ColorRole.WindowText, QColor('#787671'))
        p.setColor(QPalette.ColorRole.AlternateBase, QColor('#f7f7f5'))
        widget.setPalette(p)
        for child in widget.findChildren(QWidget):
            SidePanel._fix_calendar_palette(child)

    def open_for(self, title, fields, data=None, on_save=None):
        self.title_label.setText(title)
        self._field_defs = fields
        self._save_callback = on_save
        self.widgets = {}

        for i in reversed(range(self.form_layout.count())):
            w = self.form_layout.itemAt(i).widget()
            if w:
                w.deleteLater()

        for field_name, field_type, field_opts in fields:
            label = QLabel(field_opts if isinstance(field_opts, str) else field_name)
            label.setStyleSheet('font-size: 13px; font-weight: 600; color: #000000;')

            if field_type == 'text':
                w = QLineEdit()
                if data:
                    w.setText(str(data.get(field_name, '')))
            elif field_type == 'combo':
                w = LimitedCombo()
                w.addItems(field_opts or [])
                if data:
                    idx = w.findText(str(data.get(field_name, '')))
                    if idx >= 0:
                        w.setCurrentIndex(idx)
            elif field_type == 'int':
                w = QSpinBox()
                w.setRange(0, 999999)
                if data:
                    w.setValue(int(data.get(field_name, 0) or 0))
            elif field_type == 'float':
                w = QDoubleSpinBox()
                w.setRange(0, 999999.99)
                w.setDecimals(2)
                if data:
                    val = data.get(field_name, 0)
                    w.setValue(float(val) if val else 0)
            elif field_type == 'date':
                date_container = QWidget()
                date_layout = QHBoxLayout(date_container)
                date_layout.setContentsMargins(0, 0, 0, 0)
                date_layout.setSpacing(8)

                has_date = bool(data and data.get(field_name))
                cb = QCheckBox('设置日期')
                cb.setChecked(has_date)
                cb.setStyleSheet('font-size: 13px; color: #2d2d2b; background: #f7f7f5; padding: 2px 4px; border-radius: 3px;')

                w = QDateEdit()
                w.setCalendarPopup(True)
                w.setMinimumDate(QDate(1900, 1, 1))
                w.setDate(QDate.currentDate())
                w.setDisplayFormat('yyyy-MM-dd')
                w.setEnabled(has_date)
                cal = w.calendarWidget()
                if cal:
                    normal_fmt = cal.weekdayTextFormat(Qt.DayOfWeek.Monday)
                    cal.setWeekdayTextFormat(Qt.DayOfWeek.Saturday, normal_fmt)
                    cal.setWeekdayTextFormat(Qt.DayOfWeek.Sunday, normal_fmt)
                    self._fix_calendar_palette(cal)
                if has_date:
                    try:
                        d = QDate.fromString(str(data[field_name]), 'yyyy-MM-dd')
                        if d.isValid():
                            w.setDate(d)
                    except (ValueError, TypeError):
                        pass
                cb.toggled.connect(w.setEnabled)

                date_layout.addWidget(cb)
                date_layout.addWidget(w, 1)
                self.widgets[field_name] = (w, cb)
                self.form_layout.addWidget(label)
                self.form_layout.addWidget(date_container)
                continue
            elif field_type == 'textarea':
                w = QTextEdit()
                w.setMaximumHeight(100)
                if data:
                    w.setText(str(data.get(field_name, '')))
            elif field_type == 'bool':
                w = QComboBox()
                w.addItems(['男', '女'])
                if data:
                    val = data.get(field_name, 1)
                    w.setCurrentIndex(0 if val == 1 or val == '1' else 1)

            self.widgets[field_name] = w
            self.form_layout.addWidget(label)
            self.form_layout.addWidget(w)

        self.form_layout.addStretch()
        self.form_scroll.verticalScrollBar().setValue(0)
        self.setVisible(True)

    def close_panel(self):
        self.setVisible(False)

    def _collect_values(self):
        result = {}
        for name, w in self.widgets.items():
            if isinstance(w, tuple):
                date_edit, cb = w
                if cb.isChecked():
                    d = date_edit.date()
                    result[name] = d.toString('yyyy-MM-dd')
                else:
                    result[name] = None
            elif isinstance(w, QLineEdit):
                result[name] = w.text().strip()
            elif isinstance(w, QComboBox):
                result[name] = w.currentText().strip()
            elif isinstance(w, QSpinBox):
                result[name] = w.value()
            elif isinstance(w, QDoubleSpinBox):
                result[name] = w.value()
            elif isinstance(w, QTextEdit):
                result[name] = w.toPlainText().strip()
        return result

    def _on_save(self):
        if self._save_callback:
            self._save_callback(self._collect_values())
        self.close_panel()

    def get_values(self):
        return self._collect_values()


def make_data_card(table_widget, search_box=None, buttons=None):
    card = QFrame()
    card.setObjectName('dataCard')
    card_layout = QVBoxLayout(card)
    card_layout.setContentsMargins(0, 0, 0, 0)
    card_layout.setSpacing(0)

    if search_box or buttons:
        toolbar = QFrame()
        toolbar.setObjectName('toolbar')
        tb = QHBoxLayout(toolbar)
        tb.setContentsMargins(16, 12, 16, 12)
        tb.setSpacing(8)

        if buttons:
            for btn in buttons:
                tb.addWidget(btn)
        tb.addStretch()

        if search_box:
            tb.addWidget(search_box)

        card_layout.addWidget(toolbar)

    card_layout.addWidget(table_widget)

    card.setStyleSheet('#dataCard { background-color: #ffffff; border: 1px solid #e6e6e6; border-radius: 12px; }')

    return card


# ===================================================================
# 客户管理页
# ===================================================================
class CustomerPage(QWidget):
    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window
        self.current_data = None
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        c = PAGE_COLORS['customers']
        banner = PageBanner(f'{c["icon"]} 客户管理', '管理所有客户的基本信息、性别和备注', c['banner'])
        main_layout.addWidget(banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(16)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText('🔍 搜索客户昵称...')
        self.search_box.setProperty('class', 'searchBox')
        self.search_box.textChanged.connect(self.filter_data)

        btn_add = QPushButton('＋ 新增')
        btn_add.setProperty('class', 'btn_success')
        btn_add.clicked.connect(self.add_customer)

        btn_edit = QPushButton('✏️ 编辑')
        btn_edit.setProperty('class', 'btn_warning')
        btn_edit.clicked.connect(self.edit_customer)

        btn_delete = QPushButton('🗑️ 删除')
        btn_delete.setProperty('class', 'btn_danger')
        btn_delete.clicked.connect(self.delete_customer)

        btn_refresh = QPushButton('🔄 刷新')
        btn_refresh.setProperty('class', 'btn_outline')
        btn_refresh.clicked.connect(self.load_data)

        self.table = QTableWidget()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        setup_row_numbers(self.table)

        card = make_data_card(self.table, self.search_box, [btn_add, btn_edit, btn_delete, btn_refresh])
        layout.addWidget(card, 1)

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

    def load_data(self):
        self.current_data = db.get_all_customers()
        self.update_table(self.current_data)

    def update_table(self, df):
        self.table.setSortingEnabled(False)
        self.table.clear()
        if df.empty:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.table.setSortingEnabled(True)
            return

        columns = ['id', '昵称', '性别', '出生时间', '备注']
        labels = ['编号', '昵称', '性别', '出生日期', '备注']
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(labels)
        self.table.setRowCount(len(df))

        for i, (_, row) in enumerate(df.iterrows()):
            self.table.setItem(i, 0, QTableWidgetItem(safe_str(row['id'])))
            self.table.setItem(i, 1, QTableWidgetItem(safe_str(row['昵称'])))
            gender_item = QTableWidgetItem()
            gender_item.setText('男' if row['性别'] == 1 or row['性别'] == '1' else '女')
            gender_item.setData(Qt.ItemDataRole.UserRole, 1 if row['性别'] == 1 or row['性别'] == '1' else 0)
            self.table.setItem(i, 2, gender_item)

            birth = safe_str(row['出生时间'])
            self.table.setItem(i, 3, QTableWidgetItem(birth))
            note = safe_str(row['备注'])
            self.table.setItem(i, 4, QTableWidgetItem(note))

        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.resizeColumnsToContents()
        if self.table.columnWidth(0) < 60:
            self.table.setColumnWidth(0, 60)

    def filter_data(self):
        keyword = self.search_box.text().strip()
        if not keyword:
            self.update_table(self.current_data)
            return
        filtered = self.current_data[self.current_data['昵称'].str.contains(keyword, na=False)]
        self.update_table(filtered)

    def get_selected_row(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.warning(self, '提示', '请先选择一行数据')
            return None
        row_idx = rows[0].row()
        return {
            'id': self.table.item(row_idx, 0).text(),
            '昵称': self.table.item(row_idx, 1).text(),
            '性别': self.table.item(row_idx, 2).text(),
            '出生时间': self.table.item(row_idx, 3).text(),
            '备注': self.table.item(row_idx, 4).text(),
        }

    def add_customer(self):
        if not self.main_window:
            return
        panel = self.main_window.side_panel
        fields = [
            ('昵称', 'text', '昵称'),
            ('性别', 'bool', '性别'),
            ('出生时间', 'date', '出生时间'),
            ('备注', 'textarea', '备注'),
        ]
        panel.open_for('新增客户', fields, on_save=self._save_new_customer)

    def _save_new_customer(self, vals):
        new_id = db.get_next_id('客户表')
        gender = 1 if vals['性别'] == '男' else 0
        birth = vals['出生时间'] if vals['出生时间'] else None
        note = vals['备注'] if vals['备注'] else None
        try:
            db.add_customer(new_id, vals['昵称'], gender, birth, note)
            self.load_data()
            QMessageBox.information(self, '成功', f'客户已添加，ID: {new_id}')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'添加失败: {e}')

    def edit_customer(self):
        row = self.get_selected_row()
        if not row or not self.main_window:
            return

        gender_val = 1 if row['性别'] == '男' else 0
        data = {
            '昵称': row['昵称'],
            '性别': gender_val,
            '出生时间': row['出生时间'] if row['出生时间'] else None,
            '备注': row['备注'],
        }
        fields = [
            ('昵称', 'text', '昵称'),
            ('性别', 'bool', '性别'),
            ('出生时间', 'date', '出生时间'),
            ('备注', 'textarea', '备注'),
        ]
        panel = self.main_window.side_panel
        panel.open_for('编辑客户', fields, data, on_save=lambda vals: self._save_edit_customer(row['id'], vals))

    def _save_edit_customer(self, customer_id, vals):
        gender = 1 if vals['性别'] == '男' else 0
        birth = vals['出生时间'] if vals['出生时间'] else None
        note = vals['备注'] if vals['备注'] else None
        try:
            db.update_customer(customer_id, vals['昵称'], gender, birth, note)
            self.load_data()
            QMessageBox.information(self, '成功', '客户已更新')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'更新失败: {e}')

    def delete_customer(self):
        row = self.get_selected_row()
        if not row:
            return
        order_count = db.get_customer_order_count(row['id'])
        if order_count > 0:
            msg = (f'客户 [{row["昵称"]}] 有 {order_count} 条消费记录。\n'
                   f'删除客户将同时删除所有消费记录，此操作不可恢复！\n\n'
                   f'确定要继续吗？')
        else:
            msg = f'确定要删除客户 [{row["昵称"]}] 吗？'
        reply = QMessageBox.question(
            self, '确认删除', msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                db.delete_customer(row['id'])
                self.load_data()
                QMessageBox.information(self, '成功', '客户已删除')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'删除失败: {e}')


# ===================================================================
# 商品管理页
# ===================================================================
class ProductPage(QWidget):
    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window
        self.current_data = None
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        c = PAGE_COLORS['products']
        banner = PageBanner(f'{c["icon"]} 商品管理', '管理商品信息、价格、成本和库存', c['banner'])
        main_layout.addWidget(banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(16)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText('🔍 搜索商品名...')
        self.search_box.setProperty('class', 'searchBox')
        self.search_box.textChanged.connect(self.filter_data)

        btn_add = QPushButton('＋ 新增')
        btn_add.setProperty('class', 'btn_success')
        btn_add.clicked.connect(self.add_product)

        btn_edit = QPushButton('✏️ 编辑')
        btn_edit.setProperty('class', 'btn_warning')
        btn_edit.clicked.connect(self.edit_product)

        btn_delete = QPushButton('🗑️ 删除')
        btn_delete.setProperty('class', 'btn_danger')
        btn_delete.clicked.connect(self.delete_product)

        btn_refresh = QPushButton('🔄 刷新')
        btn_refresh.setProperty('class', 'btn_outline')
        btn_refresh.clicked.connect(self.load_data)

        self.table = QTableWidget()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        setup_row_numbers(self.table)

        card = make_data_card(self.table, self.search_box, [btn_add, btn_edit, btn_delete, btn_refresh])
        layout.addWidget(card, 1)

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

    def load_data(self):
        self.current_data = db.get_all_products()
        self.update_table(self.current_data)

    def update_table(self, df):
        self.table.setSortingEnabled(False)
        self.table.clear()
        if df.empty:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.table.setSortingEnabled(True)
            return

        columns = ['消费商品编号', '商品名', '价格', '成本每件', '库存', '置办时间', '备注']
        labels = ['编号', '商品名', '售价(元)', '成本(元)', '库存', '置办时间', '备注']
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(labels)
        self.table.setRowCount(len(df))

        for i, (_, row) in enumerate(df.iterrows()):
            self.table.setItem(i, 0, QTableWidgetItem(safe_str(row['消费商品编号'])))
            self.table.setItem(i, 1, QTableWidgetItem(safe_str(row['商品名'])))

            price_val = float(row['价格']) if row['价格'] else 0
            cost_val = float(row['成本每件']) if row['成本每件'] else 0

            price_item = make_number_item(price_val)
            price_item.setForeground(QColor('#2d2d2b'))
            self.table.setItem(i, 2, price_item)

            cost_item = make_number_item(cost_val)
            cost_item.setForeground(QColor('#787671'))
            self.table.setItem(i, 3, cost_item)

            stock_val = int(row['库存']) if row['库存'] is not None else 0
            stock_item = make_int_item(stock_val)
            stock_item.setData(Qt.ItemDataRole.UserRole, stock_val)
            self.table.setItem(i, 4, stock_item)
            pdate = safe_str(row['置办时间'])
            self.table.setItem(i, 5, QTableWidgetItem(pdate))
            note = safe_str(row['备注'])
            self.table.setItem(i, 6, QTableWidgetItem(note))

        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.resizeColumnsToContents()
        if self.table.columnWidth(0) < 60:
            self.table.setColumnWidth(0, 60)

    def filter_data(self):
        keyword = self.search_box.text().strip()
        if not keyword:
            self.update_table(self.current_data)
            return
        filtered = self.current_data[
            self.current_data['商品名'].str.contains(keyword, na=False)
        ]
        self.update_table(filtered)

    def get_selected_row(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.warning(self, '提示', '请先选择一行数据')
            return None
        row_idx = rows[0].row()
        price_item = self.table.item(row_idx, 2)
        cost_item = self.table.item(row_idx, 3)
        stock_item = self.table.item(row_idx, 4)
        return {
            '消费商品编号': self.table.item(row_idx, 0).text(),
            '商品名': self.table.item(row_idx, 1).text(),
            '价格': price_item.data(Qt.ItemDataRole.UserRole) if price_item else 0,
            '成本每件': cost_item.data(Qt.ItemDataRole.UserRole) if cost_item else 0,
            '库存': stock_item.data(Qt.ItemDataRole.UserRole) if stock_item else 0,
            '置办时间': self.table.item(row_idx, 5).text(),
            '备注': self.table.item(row_idx, 6).text(),
        }

    def add_product(self):
        if not self.main_window:
            return
        fields = [
            ('商品名', 'text', '商品名'),
            ('价格', 'float', '售价(元)'),
            ('成本每件', 'float', '成本(元)'),
            ('库存', 'int', '库存数量'),
            ('置办时间', 'date', '置办时间'),
            ('备注', 'textarea', '备注'),
        ]
        self.main_window.side_panel.open_for('新增商品', fields, on_save=self._save_new_product)

    def _save_new_product(self, vals):
        import traceback
        new_id = db.get_next_id('商品表')
        try:
            db.add_product(
                new_id, vals['商品名'],
                vals['价格'], vals['成本每件'],
                vals['库存'], vals['置办时间'] or None,
                vals['备注'] or None
            )
            self.load_data()
            QMessageBox.information(self, '成功', f'商品已添加，编号: {new_id}')
        except Exception as e:
            log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'crash.log')
            with open(log_path, 'w', encoding='utf-8') as f:
                traceback.print_exc(file=f)
            QMessageBox.critical(self, '错误', f'添加失败: {e}')

    def edit_product(self):
        row = self.get_selected_row()
        if not row or not self.main_window:
            return

        data = {
            '商品名': row['商品名'],
            '价格': float(row['价格']) if row['价格'] else 0,
            '成本每件': float(row['成本每件']) if row['成本每件'] else 0,
            '库存': int(row['库存']) if row['库存'] else 0,
            '置办时间': row['置办时间'] if row['置办时间'] else None,
            '备注': row['备注'],
        }
        fields = [
            ('商品名', 'text', '商品名'),
            ('价格', 'float', '售价(元)'),
            ('成本每件', 'float', '成本(元)'),
            ('库存', 'int', '库存数量'),
            ('置办时间', 'date', '置办时间'),
            ('备注', 'textarea', '备注'),
        ]
        self.main_window.side_panel.open_for(
            '编辑商品', fields, data,
            on_save=lambda vals: self._save_edit_product(row['消费商品编号'], vals)
        )

    def _save_edit_product(self, product_id, vals):
        try:
            db.update_product(
                product_id, vals['商品名'],
                vals['价格'], vals['成本每件'],
                vals['库存'], vals['置办时间'] or None,
                vals['备注'] or None
            )
            self.load_data()
            QMessageBox.information(self, '成功', '商品已更新')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'更新失败: {e}')

    def delete_product(self):
        row = self.get_selected_row()
        if not row:
            return
        reply = QMessageBox.question(
            self, '确认删除',
            f'确定要删除商品 [{row["商品名"]}] 吗？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                db.delete_product(row['消费商品编号'])
                self.load_data()
                QMessageBox.information(self, '成功', '商品已删除')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'删除失败: {e}')


# ===================================================================
# 消费记录页
# ===================================================================
class OrderPage(QWidget):
    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window
        self.current_data = None
        self.customer_cache = {}
        self.product_cache = {}
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        c = PAGE_COLORS['orders']
        banner = PageBanner(f'{c["icon"]} 消费记录', '查看和管理所有客户的消费流水', c['banner'])
        main_layout.addWidget(banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(16)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText('🔍 搜索客户ID或昵称...')
        self.search_box.setProperty('class', 'searchBox')
        self.search_box.textChanged.connect(self.filter_data)

        btn_add = QPushButton('＋ 新增')
        btn_add.setProperty('class', 'btn_success')
        btn_add.clicked.connect(self.add_order)

        btn_edit = QPushButton('✏️ 编辑')
        btn_edit.setProperty('class', 'btn_warning')
        btn_edit.clicked.connect(self.edit_order)

        btn_delete = QPushButton('🗑️ 删除')
        btn_delete.setProperty('class', 'btn_danger')
        btn_delete.clicked.connect(self.delete_order)

        btn_refresh = QPushButton('🔄 刷新')
        btn_refresh.setProperty('class', 'btn_outline')
        btn_refresh.clicked.connect(self.load_data)

        self.table = QTableWidget()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        setup_row_numbers(self.table)

        card = make_data_card(self.table, self.search_box, [btn_add, btn_edit, btn_delete, btn_refresh])
        layout.addWidget(card, 1)

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

    def load_data(self):
        self.current_data = db.get_all_orders()
        customers = db.get_all_customers()
        products = db.get_all_products()

        self.customer_cache = {}
        for _, r in customers.iterrows():
            self.customer_cache[str(r['id'])] = str(r['昵称'])

        self.product_cache = {}
        self.product_price_cache = {}
        for _, r in products.iterrows():
            pid = str(r['消费商品编号'])
            self.product_cache[pid] = str(r['商品名']) if r['商品名'] else ''
            self.product_price_cache[pid] = float(r['价格']) if r['价格'] else 0

        self.update_table(self.current_data)

    def update_table(self, df):
        self.table.setSortingEnabled(False)
        self.table.clear()
        if df.empty:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.table.setSortingEnabled(True)
            return

        columns = ['客户ID', '客户昵称', '商品名', '数量', '消费时间', '小计(元)', '备注']
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(columns)
        self.table.setRowCount(len(df))

        for i, (_, row) in enumerate(df.iterrows()):
            cid = safe_str(row['id'])
            pid = safe_str(row['消费商品编号'])
            seq = safe_str(row['序号'])

            cid_item = QTableWidgetItem(cid)
            cid_item.setData(Qt.ItemDataRole.UserRole, seq)
            self.table.setItem(i, 0, cid_item)
            nickname = self.customer_cache.get(cid, cid)
            self.table.setItem(i, 1, QTableWidgetItem(nickname))
            pname = self.product_cache.get(pid, pid)
            pname_item = QTableWidgetItem(pname)
            pname_item.setData(Qt.ItemDataRole.UserRole, pid)
            self.table.setItem(i, 2, pname_item)

            qty = int(row['消费商品个数']) if row['消费商品个数'] else 0
            self.table.setItem(i, 3, make_int_item(qty))

            cdate = safe_str(row['消费时间'])
            self.table.setItem(i, 4, QTableWidgetItem(cdate))

            unit_price = self.product_price_cache.get(pid, 0)
            subtotal = qty * unit_price
            self.table.setItem(i, 5, make_number_item(subtotal))

            note = safe_str(row['备注'])
            self.table.setItem(i, 6, QTableWidgetItem(note))

        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.resizeColumnsToContents()
        if self.table.columnWidth(0) < 60:
            self.table.setColumnWidth(0, 60)

    def filter_data(self):
        keyword = self.search_box.text().strip()
        if not keyword:
            self.update_table(self.current_data)
            return
        filtered = self.current_data[
            self.current_data['id'].str.contains(keyword, na=False)
        ]
        self.update_table(filtered)

    def get_selected_row(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.warning(self, '提示', '请先选择一行数据')
            return None
        row_idx = rows[0].row()
        cid_item = self.table.item(row_idx, 0)
        seq = cid_item.data(Qt.ItemDataRole.UserRole) if cid_item else None
        pid_item = self.table.item(row_idx, 2)
        pid = pid_item.data(Qt.ItemDataRole.UserRole) if pid_item else None
        return {
            '序号': seq,
            'id': cid_item.text() if cid_item else '',
            '消费商品编号': pid,
            '消费商品个数': self.table.item(row_idx, 3).text() if self.table.item(row_idx, 3) else '0',
            '消费时间': self.table.item(row_idx, 4).text() if self.table.item(row_idx, 4) else '',
            '备注': self.table.item(row_idx, 6).text() if self.table.item(row_idx, 6) else '',
        }

    def add_order(self):
        if not self.main_window:
            return
        customers = db.get_all_customers()
        products = db.get_all_products()
        if customers.empty or products.empty:
            QMessageBox.warning(self, '提示', '请先添加客户和商品')
            return

        fields = [
            ('id', 'combo', [f"{r['id']} - {r['昵称']}" for _, r in customers.iterrows()]),
            ('消费商品编号', 'combo', [f"{r['消费商品编号']} - {r['商品名']}" for _, r in products.iterrows()]),
            ('消费商品个数', 'int', '数量'),
            ('消费时间', 'date', '消费时间'),
            ('备注', 'textarea', '备注'),
        ]
        self.main_window.side_panel.open_for('新增消费记录', fields, on_save=self._save_new_order)

    def _save_new_order(self, vals):
        cid = vals['id'].split(' - ')[0]
        pcode = vals['消费商品编号'].split(' - ')[0]
        seq = db.get_next_seq()
        try:
            db.add_order(cid, pcode, vals['消费商品个数'], seq,
                        vals['消费时间'] or None, vals['备注'] or None)
            self.load_data()
            QMessageBox.information(self, '成功', f'消费记录已添加，序号: {seq}')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'添加失败: {e}')

    def edit_order(self):
        row = self.get_selected_row()
        if not row or not self.main_window:
            return

        customers = db.get_all_customers()
        products = db.get_all_products()

        cid_text = row['id']
        nickname = self.customer_cache.get(cid_text, cid_text)
        cid_combo_text = f"{cid_text} - {nickname}"

        orig_pid = row['消费商品编号']
        pname = self.product_cache.get(orig_pid, '')
        pcode_combo_text = f"{orig_pid} - {pname}" if orig_pid else ''

        data = {
            'id': cid_combo_text,
            '消费商品编号': pcode_combo_text,
            '消费商品个数': int(row['消费商品个数']) if row['消费商品个数'] else 0,
            '消费时间': row['消费时间'] if row['消费时间'] else None,
            '备注': row['备注'],
        }
        fields = [
            ('id', 'combo', [f"{r['id']} - {r['昵称']}" for _, r in customers.iterrows()]),
            ('消费商品编号', 'combo', [f"{r['消费商品编号']} - {r['商品名']}" for _, r in products.iterrows()]),
            ('消费商品个数', 'int', '数量'),
            ('消费时间', 'date', '消费时间'),
            ('备注', 'textarea', '备注'),
        ]
        self.main_window.side_panel.open_for(
            '编辑消费记录', fields, data,
            on_save=lambda vals: self._save_edit_order(row['id'], row['序号'], vals)
        )

    def _save_edit_order(self, customer_id, seq, vals):
        cid = vals['id'].split(' - ')[0]
        pcode = vals['消费商品编号'].split(' - ')[0]
        try:
            db.update_order(cid, seq, pcode,
                           vals['消费商品个数'],
                           vals['消费时间'] or None, vals['备注'] or None)
            self.load_data()
            QMessageBox.information(self, '成功', '消费记录已更新')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'更新失败: {e}')

    def delete_order(self):
        row = self.get_selected_row()
        if not row:
            return
        reply = QMessageBox.question(
            self, '确认删除',
            f'确定要删除序号为 [{row["序号"]}] 的消费记录吗？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                db.delete_order(row['id'], row['序号'])
                self.load_data()
                QMessageBox.information(self, '成功', '消费记录已删除')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'删除失败: {e}')


# ===================================================================
# 统计概览页
# ===================================================================
class StatsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.profit_full_df = None
        self.sales_full_df = None
        self.setup_ui()
        self.load_stats()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        c = PAGE_COLORS['stats']
        banner = PageBanner(f'{c["icon"]} 统计概览', '总览客户数量、商品库存、销售和盈利数据', c['banner'])
        main_layout.addWidget(banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(16)

        card_layout = QHBoxLayout()
        card_layout.setSpacing(12)

        self.card_customers = self.make_card('👥 客户总数', '0')
        self.card_products = self.make_card('📦 商品总数', '0')
        self.card_orders = self.make_card('🧾 消费总次数', '0')
        self.card_revenue = self.make_card('💰 总营业额', '¥0')
        self.card_profit = self.make_card('📈 总利润', '¥0')

        card_layout.addWidget(self.card_customers)
        card_layout.addWidget(self.card_products)
        card_layout.addWidget(self.card_orders)
        card_layout.addWidget(self.card_revenue)
        card_layout.addWidget(self.card_profit)
        layout.addLayout(card_layout)

        profit_label = QLabel('📋 客户盈利排行')
        profit_label.setStyleSheet('font-size: 16px; font-weight: 600; color: #000000; padding: 4px 0 0 0;')
        layout.addWidget(profit_label)

        self.profit_table = QTableWidget()
        self.profit_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.profit_table.setAlternatingRowColors(True)
        self.profit_table.setSortingEnabled(True)
        self.profit_table.setMinimumHeight(200)
        setup_row_numbers(self.profit_table)

        self.profit_view_btn = QPushButton('查看全部')
        self.profit_view_btn.setProperty('class', 'expandBtn')
        self.profit_view_btn.clicked.connect(self.show_profit_dialog)
        self.profit_view_btn.setVisible(False)

        profit_card = make_data_card(self.profit_table, buttons=[self.profit_view_btn])
        layout.addWidget(profit_card)

        sales_label = QLabel('📋 商品销售排行')
        sales_label.setStyleSheet('font-size: 16px; font-weight: 600; color: #000000; padding: 4px 0 0 0;')
        layout.addWidget(sales_label)

        self.sales_table = QTableWidget()
        self.sales_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.sales_table.setAlternatingRowColors(True)
        self.sales_table.setSortingEnabled(True)
        self.sales_table.setMinimumHeight(200)
        setup_row_numbers(self.sales_table)

        self.sales_view_btn = QPushButton('查看全部')
        self.sales_view_btn.setProperty('class', 'expandBtn')
        self.sales_view_btn.clicked.connect(self.show_sales_dialog)
        self.sales_view_btn.setVisible(False)

        sales_card = make_data_card(self.sales_table, buttons=[self.sales_view_btn])
        layout.addWidget(sales_card)

        btn_refresh = QPushButton('🔄 刷新数据')
        btn_refresh.setProperty('class', 'btn_primary')
        btn_refresh.clicked.connect(self.load_stats)
        layout.addWidget(btn_refresh)

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

    def make_card(self, label, value):
        card = QFrame()
        card.setProperty('class', 'statCard')
        c_layout = QVBoxLayout(card)
        c_layout.setSpacing(4)
        lbl = QLabel(label)
        lbl.setProperty('class', 'statLabel')
        val = QLabel(value)
        val.setObjectName('statValue')
        val.setProperty('class', 'statValue')
        c_layout.addWidget(lbl)
        c_layout.addWidget(val)

        card.setStyleSheet('.statCard { background: #ffffff; border-radius: 12px; border: 1px solid #e6e6e6; }')

        return card

    def show_profit_dialog(self):
        if self.profit_full_df is not None and not self.profit_full_df.empty:
            cols = ['客户ID', '昵称', '总消费金额', '总成本金额', '盈利金额']
            labels = ['客户ID', '昵称', '总消费(元)', '总成本(元)', '盈利']
            dlg = TableDialog('客户盈利排行', cols, labels, self.profit_full_df, self)
            dlg.exec()

    def show_sales_dialog(self):
        if self.sales_full_df is not None and not self.sales_full_df.empty:
            cols = ['消费商品编号', '商品名', '价格', '成本每件', '总销量', '总销售额', '总利润']
            labels = ['商品编号', '商品名', '单价(元)', '成本(元)', '总销量', '总销售额(元)', '总利润(元)']
            dlg = TableDialog('商品销售排行', cols, labels, self.sales_full_df, self)
            dlg.exec()

    def load_stats(self):
        customers = db.get_all_customers()
        products = db.get_all_products()
        orders = db.get_all_orders()
        profit = db.get_profit_view()
        sales = db.get_product_sales_summary()

        total_revenue = profit['总消费金额'].sum() if not profit.empty else 0
        total_profit = profit['盈利金额'].sum() if not profit.empty else 0

        card_values = {
            self.card_customers: str(len(customers)),
            self.card_products: str(len(products)),
            self.card_orders: str(len(orders)),
            self.card_revenue: f'¥{total_revenue:,.2f}',
            self.card_profit: f'¥{total_profit:,.2f}',
        }
        for card, val in card_values.items():
            for lbl in card.findChildren(QLabel):
                if lbl.objectName() == 'statValue':
                    lbl.setText(val)
                    break

        self.profit_full_df = profit
        self.sales_full_df = sales

        self.profit_view_btn.setVisible(False)
        self.sales_view_btn.setVisible(False)

        if not profit.empty:
            self.profit_view_btn.setVisible(len(profit) > 5)
            self.update_profit_table(profit)
        else:
            self.profit_table.setRowCount(0)
            self.profit_table.setColumnCount(0)

        if not sales.empty:
            self.sales_view_btn.setVisible(len(sales) > 5)
            self.update_sales_table(sales)
        else:
            self.sales_table.setRowCount(0)
            self.sales_table.setColumnCount(0)

    def update_profit_table(self, df):
        self.profit_table.setSortingEnabled(False)
        self.profit_table.clear()
        display_df = df.head(5)

        cols = ['客户ID', '昵称', '总消费金额', '总成本金额', '盈利金额']
        labels = ['客户ID', '昵称', '总消费(元)', '总成本(元)', '盈利']
        self.profit_table.setColumnCount(len(cols))
        self.profit_table.setHorizontalHeaderLabels(labels)
        self.profit_table.setRowCount(len(display_df))

        for i, (_, row) in enumerate(display_df.iterrows()):
            self.profit_table.setItem(i, 0, QTableWidgetItem(safe_str(row['客户ID'])))
            self.profit_table.setItem(i, 1, QTableWidgetItem(safe_str(row['昵称'])))
            self.profit_table.setItem(i, 2, make_number_item(row['总消费金额']))
            self.profit_table.setItem(i, 3, make_number_item(row['总成本金额']))
            profit_val = float(row['盈利金额'])
            item = make_number_item(profit_val)
            if profit_val > 0:
                item.setForeground(QColor('#1ea64a'))
            elif profit_val < 0:
                item.setForeground(QColor('#cc3333'))
            self.profit_table.setItem(i, 4, item)

        self.profit_table.setSortingEnabled(True)
        self.profit_table.horizontalHeader().setStretchLastSection(True)
        self.profit_table.resizeColumnsToContents()

    def update_sales_table(self, df):
        self.sales_table.setSortingEnabled(False)
        self.sales_table.clear()
        display_df = df.head(5)

        cols = ['消费商品编号', '商品名', '价格', '成本每件', '总销量', '总销售额', '总利润']
        labels = ['商品编号', '商品名', '单价(元)', '成本(元)', '总销量', '总销售额(元)', '总利润(元)']
        self.sales_table.setColumnCount(len(cols))
        self.sales_table.setHorizontalHeaderLabels(labels)
        self.sales_table.setRowCount(len(display_df))

        for i, (_, row) in enumerate(display_df.iterrows()):
            self.sales_table.setItem(i, 0, QTableWidgetItem(safe_str(row['消费商品编号'])))
            self.sales_table.setItem(i, 1, QTableWidgetItem(safe_str(row['商品名'])))
            self.sales_table.setItem(i, 2, make_number_item(row['价格']))
            self.sales_table.setItem(i, 3, make_number_item(row['成本每件']))
            self.sales_table.setItem(i, 4, make_int_item(row['总销量']))
            self.sales_table.setItem(i, 5, make_number_item(row['总销售额']))
            profit_val = float(row['总利润'])
            item = make_number_item(profit_val)
            if profit_val > 0:
                item.setForeground(QColor('#1ea64a'))
            elif profit_val < 0:
                item.setForeground(QColor('#cc3333'))
            self.sales_table.setItem(i, 6, item)

        self.sales_table.setSortingEnabled(True)
        self.sales_table.horizontalHeader().setStretchLastSection(True)
        self.sales_table.resizeColumnsToContents()


# ===================================================================
# 盈利视图页
# ===================================================================
class CreateViewPage(QWidget):
    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window
        self.setup_ui()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        c = PAGE_COLORS['view']
        banner = PageBanner(
            f'{c["icon"]} 客户盈利分析',
            '基于消费记录自动计算每位客户的消费、成本和盈利',
            c['banner']
        )
        main_layout.addWidget(banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(16)

        chart_layout = QHBoxLayout()
        chart_layout.setSpacing(16)

        self.bar_fig = Figure(figsize=(5, 3), dpi=100)
        self.bar_fig.patch.set_facecolor('#ffffff')
        self.bar_canvas = FigureCanvas(self.bar_fig)
        self.bar_canvas.setMinimumHeight(300)
        bar_card = QFrame()
        bar_card.setObjectName('dataCard')
        bar_card_layout = QVBoxLayout(bar_card)
        bar_card_layout.setContentsMargins(16, 16, 16, 16)
        bar_card_layout.addWidget(QLabel('盈利排行'))
        bar_card_layout.addWidget(self.bar_canvas)

        self.line_fig = Figure(figsize=(5, 3), dpi=100)
        self.line_fig.patch.set_facecolor('#ffffff')
        self.line_canvas = FigureCanvas(self.line_fig)
        self.line_canvas.setMinimumHeight(300)
        line_card = QFrame()
        line_card.setObjectName('dataCard')
        line_card_layout = QVBoxLayout(line_card)
        line_card_layout.setContentsMargins(16, 16, 16, 16)
        line_card_layout.addWidget(QLabel('月度营业额 & 利润'))
        line_card_layout.addWidget(self.line_canvas)

        chart_layout.addWidget(bar_card)
        chart_layout.addWidget(line_card)
        layout.addLayout(chart_layout)

        # ======= RFM 客户分析 =======
        rfm_title = QLabel('📊 RFM 客户分析')
        rfm_title.setStyleSheet('font-size: 16px; font-weight: 600; color: #2d2d2b; padding: 8px 0 0 0;')
        layout.addWidget(rfm_title)

        rfm_chart_layout = QHBoxLayout()
        rfm_chart_layout.setSpacing(16)

        self.rfm_bar_fig = Figure(figsize=(5, 3), dpi=100)
        self.rfm_bar_fig.patch.set_facecolor('#ffffff')
        self.rfm_bar_canvas = FigureCanvas(self.rfm_bar_fig)
        self.rfm_bar_canvas.setMinimumHeight(280)
        rfm_bar_card = QFrame()
        rfm_bar_card.setObjectName('dataCard')
        rfm_bar_layout = QVBoxLayout(rfm_bar_card)
        rfm_bar_layout.setContentsMargins(16, 16, 16, 16)
        rfm_bar_layout.addWidget(QLabel('客户分类分布'))
        rfm_bar_layout.addWidget(self.rfm_bar_canvas)

        self.rfm_pie_fig = Figure(figsize=(4, 3), dpi=100)
        self.rfm_pie_fig.patch.set_facecolor('#ffffff')
        self.rfm_pie_canvas = FigureCanvas(self.rfm_pie_fig)
        self.rfm_pie_canvas.setMinimumHeight(280)
        rfm_pie_card = QFrame()
        rfm_pie_card.setObjectName('dataCard')
        rfm_pie_layout = QVBoxLayout(rfm_pie_card)
        rfm_pie_layout.setContentsMargins(16, 16, 16, 16)
        rfm_pie_layout.addWidget(QLabel('客户分类占比'))
        rfm_pie_layout.addWidget(self.rfm_pie_canvas)

        rfm_chart_layout.addWidget(rfm_bar_card, 1)
        rfm_chart_layout.addWidget(rfm_pie_card, 1)
        layout.addLayout(rfm_chart_layout)

        self.rfm_table = QTableWidget()
        self.rfm_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.rfm_table.setAlternatingRowColors(True)
        self.rfm_table.setSortingEnabled(True)
        self.rfm_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        setup_row_numbers(self.rfm_table)

        self.rfm_full_df = None
        self.rfm_view_btn = QPushButton('查看全部')
        self.rfm_view_btn.setProperty('class', 'expandBtn')
        self.rfm_view_btn.clicked.connect(self.show_rfm_dialog)
        self.rfm_view_btn.setVisible(False)

        rfm_card = make_data_card(self.rfm_table, buttons=[self.rfm_view_btn])
        layout.addWidget(rfm_card)

        # RFM 分类说明表
        rfm_ref_title = QLabel('📋 客户分类说明')
        rfm_ref_title.setStyleSheet('font-size: 14px; font-weight: 600; color: #2d2d2b; padding: 8px 0 0 0;')
        layout.addWidget(rfm_ref_title)

        rfm_ref_table = QTableWidget()
        rfm_ref_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        rfm_ref_table.setAlternatingRowColors(True)
        rfm_ref_table.setSortingEnabled(False)
        rfm_ref_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rfm_ref_table.verticalHeader().setVisible(False)

        ref_headers = ['分类', '最近消费', '消费频率', '消费金额', '特征', '运营建议']
        rfm_ref_table.setColumnCount(len(ref_headers))
        rfm_ref_table.setHorizontalHeaderLabels(ref_headers)
        ref_data = [
            ('重要价值客户', '近期', '频繁', '高', '忠诚高消费', 'VIP专属维护'),
            ('重要发展客户', '近期', '较少', '高', '高消费潜力大', '推荐复购提频'),
            ('重要保持客户', '较久', '频繁', '高', '曾经常买但沉寂', '召回激活优惠'),
            ('重要挽留客户', '较久', '较少', '高', '花过钱但流失', '重点挽回关怀'),
            ('一般价值客户', '近期', '频繁', '低', '常来但消费低', '提升客单价'),
            ('一般发展客户', '近期', '较少', '低', '新客或偶发', '引导二次消费'),
            ('一般保持客户', '较久', '频繁', '低', '以前常来现在不来', '唤醒召回'),
            ('一般挽留客户', '较久', '较少', '低', '低频低消流失', '低成本触达'),
        ]
        rfm_ref_table.setRowCount(len(ref_data))
        cat_colors = ['#1ea64a', '#5645d4', '#f4a623', '#cc3333',
                      '#78c8f4', '#a0d995', '#d4b0f4', '#cccccc']
        for i, (cat, r, f, m, feat, advice) in enumerate(ref_data):
            cat_item = QTableWidgetItem(cat)
            cat_item.setForeground(QColor(cat_colors[i]))
            cat_item.setData(Qt.ItemDataRole.UserRole, cat_colors[i])
            font = cat_item.font()
            font.setBold(True)
            cat_item.setFont(font)
            rfm_ref_table.setItem(i, 0, cat_item)
            rfm_ref_table.setItem(i, 1, QTableWidgetItem(r))
            rfm_ref_table.setItem(i, 2, QTableWidgetItem(f))
            rfm_ref_table.setItem(i, 3, QTableWidgetItem(m))
            rfm_ref_table.setItem(i, 4, QTableWidgetItem(feat))
            rfm_ref_table.setItem(i, 5, QTableWidgetItem(advice))

        rfm_ref_table.horizontalHeader().setStretchLastSection(True)
        rfm_ref_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        rfm_ref_table.setMinimumHeight(rfm_ref_table.rowCount() * 40 + 40)

        ref_card = QFrame()
        ref_card.setObjectName('dataCard')
        ref_card_layout = QVBoxLayout(ref_card)
        ref_card_layout.setContentsMargins(0, 0, 0, 0)
        ref_card_layout.addWidget(rfm_ref_table)
        layout.addWidget(ref_card)

        # 阈值说明
        self.rfm_threshold_label = QLabel()
        self.rfm_threshold_label.setWordWrap(True)
        self.rfm_threshold_label.setStyleSheet('font-size: 12px; color: #787671; padding: 8px 12px; background: #f7f7f5; border-radius: 8px;')
        layout.addWidget(self.rfm_threshold_label)

        self.table = QTableWidget()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        setup_row_numbers(self.table)

        btn_refresh = QPushButton('🔄 刷新视图')
        btn_refresh.setProperty('class', 'btn_primary')
        btn_refresh.clicked.connect(self.load_data)

        card = make_data_card(self.table, buttons=[btn_refresh])
        layout.addWidget(card)

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

        self.load_data()

    def _fit_table_height(self):
        header_h = self.table.horizontalHeader().height()
        rows_h = sum(self.table.rowHeight(r) for r in range(self.table.rowCount()))
        frame = self.table.frameWidth() * 2
        self.table.setMinimumHeight(header_h + rows_h + frame + 4)

    def load_data(self):
        df = db.get_profit_view()

        self._update_charts(df)

        self.table.setSortingEnabled(False)
        self.table.clear()
        if df.empty:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.table.setSortingEnabled(True)
            return

        cols = ['客户ID', '昵称', '总消费金额', '总成本金额', '盈利金额']
        labels = ['客户ID', '昵称', '总消费(元)', '总成本(元)', '盈利']
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(labels)
        self.table.setRowCount(len(df))

        for i, (_, row) in enumerate(df.iterrows()):
            self.table.setItem(i, 0, QTableWidgetItem(safe_str(row['客户ID'])))
            self.table.setItem(i, 1, QTableWidgetItem(safe_str(row['昵称'])))
            self.table.setItem(i, 2, make_number_item(row['总消费金额']))
            self.table.setItem(i, 3, make_number_item(row['总成本金额']))
            profit_val = float(row['盈利金额'])
            item = make_number_item(profit_val)
            if profit_val > 0:
                item.setForeground(QColor('#1ea64a'))
            elif profit_val < 0:
                item.setForeground(QColor('#cc3333'))
            self.table.setItem(i, 4, item)

        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.resizeColumnsToContents()
        if self.table.columnWidth(0) < 60:
            self.table.setColumnWidth(0, 60)
        self._fit_table_height()
        self.load_rfm()

    RFM_LABELS = {
        (1, 1, 1): '重要价值客户',
        (1, 0, 1): '重要发展客户',
        (0, 1, 1): '重要保持客户',
        (0, 0, 1): '重要挽留客户',
        (1, 1, 0): '一般价值客户',
        (1, 0, 0): '一般发展客户',
        (0, 1, 0): '一般保持客户',
        (0, 0, 0): '一般挽留客户',
    }

    def load_rfm(self):
        rfm_df = db.get_rfm_data()

        self.rfm_bar_fig.clear()
        self.rfm_pie_fig.clear()
        self.rfm_table.setSortingEnabled(False)
        self.rfm_table.clear()

        if rfm_df.empty:
            self.rfm_bar_canvas.draw()
            self.rfm_pie_canvas.draw()
            self.rfm_table.setRowCount(0)
            self.rfm_table.setColumnCount(0)
            self.rfm_view_btn.setVisible(False)
            return

        # 无消费记录的客户 R 设为 9999, F=0, M=0
        rfm_df['R'] = rfm_df['R'].fillna(9999).astype(int)
        rfm_df['F'] = rfm_df['F'].fillna(0).astype(int)
        rfm_df['M'] = rfm_df['M'].fillna(0).astype(float)

        # 按中位数分档（排除无消费客户）
        active = rfm_df[rfm_df['F'] > 0]
        if not active.empty:
            r_med = active['R'].median()
            f_med = active['F'].median()
            m_med = active['M'].median()
        else:
            r_med, f_med, m_med = 30, 1, 0

        # 评分：R越小越好，F越大越好，M越大越好
        rfm_df['R_score'] = (rfm_df['R'] <= r_med).astype(int)
        rfm_df['F_score'] = (rfm_df['F'] >= f_med).astype(int)
        rfm_df['M_score'] = (rfm_df['M'] >= m_med).astype(int)

        # 阈值披露
        self.rfm_threshold_label.setText(
            f'评分阈值（基于有消费记录客户的中位数）：  '
            f'R ≤ {int(r_med)}天 → 高（近期消费）  |  '
            f'F ≥ {int(f_med)}次 → 高（频繁消费）  |  '
            f'M ≥ {m_med:,.0f}元 → 高（高消费）'
        )

        # 无消费的客户全部归为一般挽留
        rfm_df.loc[rfm_df['F'] == 0, ['R_score', 'F_score', 'M_score']] = [0, 0, 0]

        # 分类
        rfm_df['分类'] = rfm_df.apply(
            lambda r: self.RFM_LABELS.get((r['R_score'], r['F_score'], r['M_score']), '未分类'), axis=1
        )

        self.rfm_full_df = rfm_df.rename(columns={
            'R': '最近消费(天前)', 'F': '消费次数', 'M': '消费金额(元)'
        })

        # 分类统计
        cat_order = ['重要价值客户', '重要发展客户', '重要保持客户', '重要挽留客户',
                     '一般价值客户', '一般发展客户', '一般保持客户', '一般挽留客户']
        counts = rfm_df['分类'].value_counts()
        cats = [c for c in cat_order if counts.get(c, 0) > 0]
        vals = [counts[c] for c in cats]
        bar_colors = ['#1ea64a', '#5645d4', '#f4a623', '#cc3333',
                      '#78c8f4', '#a0d995', '#d4b0f4', '#cccccc']
        color_map = dict(zip(cat_order, bar_colors))
        used_colors = [color_map[c] for c in cats]

        # 柱状图
        if cats:
            ax1 = self.rfm_bar_fig.add_subplot(111)
            ax1.set_facecolor('#ffffff')
            bars = ax1.barh(range(len(cats)), vals, color=used_colors, height=0.6, edgecolor='none')
            ax1.set_yticks(range(len(cats)))
            ax1.set_yticklabels(cats, fontsize=9)
            ax1.invert_yaxis()
            for bar, v in zip(bars, vals):
                ax1.text(bar.get_width() + 0.2, bar.get_y() + bar.get_height() / 2,
                         f'{v}人', va='center', fontsize=9, color='#2d2d2b')
            ax1.spines['top'].set_visible(False)
            ax1.spines['right'].set_visible(False)
            ax1.spines['bottom'].set_color('#e6e6e6')
            ax1.spines['left'].set_color('#e6e6e6')
            ax1.tick_params(axis='x', colors='#787671', labelsize=9)
            ax1.tick_params(axis='y', colors='#2d2d2b')
            self.rfm_bar_fig.tight_layout()
            self.rfm_bar_canvas.draw()

        # 饼图
        if cats:
            ax2 = self.rfm_pie_fig.add_subplot(111)
            wedges, texts, autotexts = ax2.pie(
                vals, labels=cats, autopct='%1.0f%%',
                colors=used_colors, startangle=90,
                textprops={'fontsize': 9}, pctdistance=0.75
            )
            for t in autotexts:
                t.set_fontsize(8)
            ax2.set_aspect('equal')
            self.rfm_pie_fig.tight_layout()
            self.rfm_pie_canvas.draw()

        # 明细表（只显示5条）
        self.rfm_view_btn.setVisible(len(rfm_df) > 5)
        display_df = rfm_df.head(5)

        cols = ['客户ID', '昵称', '最近消费(天前)', '消费次数', '消费金额(元)', '分类']
        self.rfm_table.setColumnCount(len(cols))
        self.rfm_table.setHorizontalHeaderLabels(cols)
        self.rfm_table.setRowCount(len(display_df))

        for i, (_, row) in enumerate(display_df.iterrows()):
            self.rfm_table.setItem(i, 0, QTableWidgetItem(safe_str(row['客户ID'])))
            self.rfm_table.setItem(i, 1, QTableWidgetItem(safe_str(row['昵称'])))
            r_val = int(row['R'])
            if r_val < 9999:
                self.rfm_table.setItem(i, 2, make_int_item(r_val))
            else:
                self.rfm_table.setItem(i, 2, QTableWidgetItem('-'))
            self.rfm_table.setItem(i, 3, make_int_item(row['F']))
            self.rfm_table.setItem(i, 4, make_number_item(row['M']))
            self.rfm_table.setItem(i, 5, QTableWidgetItem(safe_str(row['分类'])))

        self.rfm_table.setSortingEnabled(True)
        self.rfm_table.horizontalHeader().setStretchLastSection(True)
        self.rfm_table.resizeColumnsToContents()
        # 自适应高度
        header_h = self.rfm_table.horizontalHeader().height()
        rows_h = sum(self.rfm_table.rowHeight(r) for r in range(self.rfm_table.rowCount()))
        self.rfm_table.setMinimumHeight(header_h + rows_h + 4)

    def show_rfm_dialog(self):
        if self.rfm_full_df is not None and not self.rfm_full_df.empty:
            cols = ['客户ID', '昵称', '最近消费(天前)', '消费次数', '消费金额(元)', '分类']
            labels = ['客户ID', '昵称', '最近消费(天前)', '消费次数', '消费金额(元)', '分类']
            dlg = TableDialog('RFM 客户分析', cols, labels, self.rfm_full_df, self)
            dlg.exec()

    def _update_charts(self, df):
        self.bar_fig.clear()
        self.line_fig.clear()

        if df.empty:
            self.bar_canvas.draw()
            self.line_canvas.draw()
            return

        sorted_df = df.sort_values('盈利金额', ascending=True)
        nicknames = sorted_df['昵称'].tolist()
        profits = sorted_df['盈利金额'].astype(float).tolist()
        colors = ['#1ea64a' if p >= 0 else '#cc3333' for p in profits]

        ax1 = self.bar_fig.add_subplot(111)
        ax1.set_facecolor('#ffffff')
        bars = ax1.barh(range(len(nicknames)), profits, color=colors, height=0.6, edgecolor='none')
        ax1.set_yticks(range(len(nicknames)))
        ax1.set_yticklabels(nicknames, fontsize=9)
        ax1.set_xlabel('')
        ax1.spines['top'].set_visible(False)
        ax1.spines['right'].set_visible(False)
        ax1.spines['bottom'].set_color('#e6e6e6')
        ax1.spines['left'].set_color('#e6e6e6')
        ax1.tick_params(axis='x', colors='#787671', labelsize=9)
        ax1.tick_params(axis='y', colors='#2d2d2b')
        ax1.axvline(x=0, color='#e6e6e6', linewidth=0.8)
        self.bar_fig.tight_layout()
        self.bar_canvas.draw()

        monthly = db.get_monthly_summary()

        ax2 = self.line_fig.add_subplot(111)
        ax2.set_facecolor('#ffffff')

        if monthly.empty:
            ax2.text(0.5, 0.5, '暂无消费数据', ha='center', va='center', fontsize=12, color='#787671', transform=ax2.transAxes)
        else:
            months = monthly['月份'].tolist()
            revenue = monthly['营业额'].astype(float).tolist()
            profit_vals = monthly['利润'].astype(float).tolist()

            ax2.plot(range(len(months)), revenue, color='#5645d4', linewidth=2, marker='o', markersize=5, markerfacecolor='#ffffff', markeredgecolor='#5645d4', markeredgewidth=1.5, label='营业额')
            ax2.fill_between(range(len(months)), revenue, alpha=0.08, color='#5645d4')
            ax2.plot(range(len(months)), profit_vals, color='#1ea64a', linewidth=2, marker='s', markersize=5, markerfacecolor='#ffffff', markeredgecolor='#1ea64a', markeredgewidth=1.5, label='利润')
            ax2.fill_between(range(len(months)), profit_vals, alpha=0.08, color='#1ea64a')
            ax2.set_xticks(range(len(months)))
            ax2.set_xticklabels(months, fontsize=9, rotation=30, ha='right')
            ax2.legend(fontsize=9, loc='upper left', frameon=False)

        ax2.spines['top'].set_visible(False)
        ax2.spines['right'].set_visible(False)
        ax2.spines['bottom'].set_color('#e6e6e6')
        ax2.spines['left'].set_color('#e6e6e6')
        ax2.tick_params(axis='y', colors='#787671', labelsize=9)
        ax2.tick_params(axis='x', colors='#2d2d2b')
        ax2.axhline(y=0, color='#e6e6e6', linewidth=0.8)
        self.line_fig.tight_layout()
        self.line_canvas.draw()


# ===================================================================
# 主窗口 - 顶部 Tab 导航
# ===================================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('客户数据管理工具')
        self.setMinimumSize(1200, 750)
        self.setStyleSheet(STYLESHEET)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        top_nav = QFrame()
        top_nav.setObjectName('topNav')
        nav_layout = QHBoxLayout(top_nav)
        nav_layout.setContentsMargins(16, 0, 16, 0)
        nav_layout.setSpacing(6)

        logo = QLabel('📊 客户管理')
        logo.setObjectName('navLogo')
        nav_layout.addWidget(logo)
        nav_layout.addSpacing(24)

        self.nav_buttons = {}
        nav_items = [
            ('stats', '📊 统计概览'),
            ('customers', '👥 客户管理'),
            ('products', '📦 商品管理'),
            ('orders', '🧾 消费记录'),
            ('view', '🔗 盈利视图'),
        ]

        for key, text in nav_items:
            btn = QPushButton(text)
            btn.setProperty('class', 'topNavBtn')
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, k=key: self.switch_page(k))
            nav_layout.addWidget(btn)
            self.nav_buttons[key] = btn

        nav_layout.addStretch()

        export_btn = QPushButton('📤 导出Excel')
        export_btn.setObjectName('exportBtn')
        export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        export_btn.clicked.connect(self.export_data)
        nav_layout.addWidget(export_btn)

        main_layout.addWidget(top_nav)

        content = QFrame()
        content.setObjectName('contentArea')
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        page_container = QWidget()
        page_layout = QVBoxLayout(page_container)
        page_layout.setContentsMargins(0, 0, 0, 0)

        self.side_panel = SidePanel('', self)

        self.stacked = QStackedWidget()
        self.pages = {
            'stats': StatsPage(),
            'customers': CustomerPage(self),
            'products': ProductPage(self),
            'orders': OrderPage(self),
            'view': CreateViewPage(self),
        }
        for key, page in self.pages.items():
            self.stacked.addWidget(page)

        page_layout.addWidget(self.stacked)
        content_layout.addWidget(page_container, 1)
        content_layout.addWidget(self.side_panel)

        main_layout.addWidget(content, 1)
        self.switch_page('stats')

    def switch_page(self, key):
        self.side_panel.close_panel()
        for k, btn in self.nav_buttons.items():
            btn.setProperty('class', 'topNavBtn')
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if key in self.nav_buttons:
            self.nav_buttons[key].setProperty('class', 'topNavBtn topNavBtn_active')
            self.nav_buttons[key].style().unpolish(self.nav_buttons[key])
            self.nav_buttons[key].style().polish(self.nav_buttons[key])

        if key == 'stats':
            self.pages['stats'].load_stats()
        elif key == 'customers':
            self.pages['customers'].load_data()
        elif key == 'products':
            self.pages['products'].load_data()
        elif key == 'orders':
            self.pages['orders'].load_data()
        elif key == 'view':
            self.pages['view'].load_data()

        idx = list(self.pages.keys()).index(key)
        self.stacked.setCurrentIndex(idx)

    def export_data(self):
        filepath, _ = QFileDialog.getSaveFileName(
            self, '导出Excel', '客户数据导出.xlsx',
            'Excel文件 (*.xlsx)'
        )
        if filepath:
            try:
                db.export_to_excel(filepath)
                QMessageBox.information(self, '成功', f'数据已导出到:\n{filepath}')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'导出失败: {e}')


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    p = app.palette()
    p.setColor(QPalette.ColorRole.Base, QColor('#ffffff'))
    p.setColor(QPalette.ColorRole.Window, QColor('#f7f7f5'))
    p.setColor(QPalette.ColorRole.Highlight, QColor('#f0eeec'))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor('#2d2d2b'))
    p.setColor(QPalette.ColorRole.Text, QColor('#2d2d2b'))
    p.setColor(QPalette.ColorRole.Button, QColor('#ffffff'))
    p.setColor(QPalette.ColorRole.ButtonText, QColor('#2d2d2b'))
    p.setColor(QPalette.ColorRole.WindowText, QColor('#2d2d2b'))
    app.setPalette(p)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == '__main__':
    main()
