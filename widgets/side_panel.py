# -*- coding: utf-8 -*-
"""SidePanel：右侧详情/图表面板"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit, QComboBox, QDateEdit, QTextEdit, QFrame, QSpinBox, QDoubleSpinBox, QCheckBox, QScrollArea
)
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QColor, QPalette
from widgets.combo import LimitedCombo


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
                # 选项支持两种形式：'显示文本' 或 ('显示文本', userData)
                for item in (field_opts or []):
                    if isinstance(item, tuple):
                        w.addItem(str(item[0]), item[1])
                    else:
                        w.addItem(str(item))
                if data:
                    target = data.get(field_name, '')
                    idx = w.findData(target)
                    if idx < 0:
                        idx = w.findText(str(target))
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
                data = w.currentData()
                result[name] = data if data is not None else w.currentText().strip()
            elif isinstance(w, QSpinBox):
                result[name] = w.value()
            elif isinstance(w, QDoubleSpinBox):
                result[name] = w.value()
            elif isinstance(w, QTextEdit):
                result[name] = w.toPlainText().strip()
        return result

    def _on_save(self):
        if self._save_callback:
            # 回调返回 False 表示校验/保存失败，保持面板打开让用户修正
            keep_open = self._save_callback(self._collect_values())
            if keep_open is False:
                return
        self.close_panel()

    def get_values(self):
        return self._collect_values()
