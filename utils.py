# -*- coding: utf-8 -*-
"""通用工具函数：字符串、行号、数值排序单元格、统一错误处理"""
import math
import os
import traceback
from datetime import datetime
from PyQt6.QtWidgets import (
    QTableWidgetItem, QMessageBox
)
from PyQt6.QtCore import Qt


def safe_str(val):
    if val is None:
        return ''
    s = str(val)
    return '' if s == 'nan' or s == 'None' else s


def log_error(title, detail):
    """追加写 logs/error.log（打包版在 exe 同级目录），日志本身不能再抛异常"""
    try:
        from database import get_base_dir
        log_dir = os.path.join(get_base_dir(), 'logs')
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, 'error.log'), 'a', encoding='utf-8') as f:
            f.write(f'[{datetime.now():%Y-%m-%d %H:%M:%S}] {title}\n{detail}\n\n')
    except OSError:
        pass


def show_error(parent, title, exc):
    """统一错误处理：写日志 + 弹窗。在 except 块里调用能记录完整堆栈"""
    stack = traceback.format_exc()
    detail = stack if 'NoneType: None' not in stack else repr(exc)
    log_error(title, detail)
    QMessageBox.critical(parent, title, str(exc))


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
