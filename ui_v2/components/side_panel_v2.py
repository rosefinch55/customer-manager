# -*- coding: utf-8 -*-
"""SidePanelV2：新界面专用表单面板，继承共享的 widgets/side_panel.py。

WHY 要子类而不是直接改父类：`widgets/side_panel.py` 是**经典版核心文件**（被
tests/test_hygiene.py 的 test_old_interface_files_untouched 守护，要求 git diff 零改动），
同时它也被经典版 pages/*.py 复用。因此新界面需要的新字段能力只能在这里增量扩展，
父类一个字节不动 —— 经典版行为零风险。

新增字段类型：
  · `float_opt` —— 可留空的数值（如「克重」）。用「填写」勾选框控制启用，
    勾上才取值、不勾一律 None。规避 QDoubleSpinBox 的 0 被误读成「无」，
    也避免未填字段在库里落成 0。

其余字段类型（text/combo/int/float/date/textarea/bool）与父类逐行一致，
以保证新旧界面表单长得一模一样。
"""

from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QCheckBox, QDoubleSpinBox,
    QLineEdit, QComboBox, QDateEdit, QTextEdit, QSpinBox,
)
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QColor, QPalette

from widgets.combo import LimitedCombo
from widgets.side_panel import SidePanel


class SidePanelV2(SidePanel):
    """在父类基础上增加 float_opt 字段；其余行为逐行照搬父类。"""

    # ------------------------------------------------------------------
    def open_for(self, title, fields, data=None, on_save=None):
        # 不含 float_opt 时直接走父类，保证既有页面（客户/流水/新增货品）行为零变化
        if not any(f[1] == 'float_opt' for f in fields):
            return super().open_for(title, fields, data, on_save=on_save)

        self.title_label.setText(title)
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
            elif field_type == 'float_opt':
                # 可留空数值：勾选框控制启用，未勾一律 None（不进库、不显示 nan）
                container = QWidget()
                cl = QHBoxLayout(container)
                cl.setContentsMargins(0, 0, 0, 0)
                cl.setSpacing(8)

                raw = data.get(field_name, None) if data else None
                try:
                    num = float(raw)
                except (TypeError, ValueError):
                    num = 0.0
                if num != num:           # NaN 显式判掉（NaN or 0 仍是 NaN）
                    num = 0.0
                has_val = num > 0

                cb = QCheckBox('填写')
                cb.setChecked(has_val)
                cb.setStyleSheet('font-size: 13px; color: #2d2d2b; '
                                 'background: #f7f7f5; padding: 2px 4px; border-radius: 3px;')

                sp = QDoubleSpinBox()
                sp.setRange(0, 999999.99)
                sp.setDecimals(2)
                sp.setSuffix(' g')
                sp.setValue(num if has_val else 0)
                sp.setEnabled(has_val)
                cb.toggled.connect(sp.setEnabled)

                cl.addWidget(cb)
                cl.addWidget(sp, 1)
                self.widgets[field_name] = (sp, cb)
                self.form_layout.addWidget(label)
                self.form_layout.addWidget(container)
                continue
            elif field_type == 'date':
                date_container = QWidget()
                date_layout = QHBoxLayout(date_container)
                date_layout.setContentsMargins(0, 0, 0, 0)
                date_layout.setSpacing(8)

                has_date = bool(data and data.get(field_name))
                cb = QCheckBox('设置日期')
                cb.setChecked(has_date)
                cb.setStyleSheet('font-size: 13px; color: #2d2d2b; '
                                 'background: #f7f7f5; padding: 2px 4px; border-radius: 3px;')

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
        return None

    # ------------------------------------------------------------------
    def _collect_values(self):
        """父类把 (widget, checkbox) 元组一律按日期控件解析（调 .date()）。

        这里先把 float_opt 的 (QDoubleSpinBox, QCheckBox) 摘出来自己取值，
        再把剩余字段交回父类，避免误调 .date() 抛异常。
        """
        float_keys = [k for k, w in self.widgets.items()
                      if isinstance(w, tuple) and isinstance(w[0], QDoubleSpinBox)]
        if not float_keys:
            return super()._collect_values()

        saved = {k: self.widgets.pop(k) for k in float_keys}
        try:
            result = super()._collect_values()
        finally:
            self.widgets.update(saved)

        for k in float_keys:
            sp, cb = saved[k]
            result[k] = (sp.value() or None) if cb.isChecked() else None
        return result
