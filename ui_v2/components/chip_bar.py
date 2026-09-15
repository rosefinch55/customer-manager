# -*- coding: utf-8 -*-
"""ChipBar：可点击、带计数、单选高亮的筛选 chips 条。

objectName 规范：容器 `chips_<page>`，单个 chip `chip_<page>_<filter>`，
测试可 findChild('chip_customers_sleep') 精确定位并 .click()。
"""
from PyQt6.QtWidgets import QWidget, QPushButton, QHBoxLayout
from PyQt6.QtCore import Qt, pyqtSignal

from ui_v2.components.section import repolish


class ChipBar(QWidget):
    changed = pyqtSignal(str)

    def __init__(self, page_key, parent=None):
        super().__init__(parent)
        self.page_key = page_key
        self.setObjectName(f'chips_{page_key}')
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)
        self._layout.addStretch()
        self._buttons = {}
        self._current = 'all'

    def set_chips(self, items):
        """items: [(key, text), ...]，重建全部 chip。"""
        # 清空旧的（保留末尾 stretch）
        for btn in self._buttons.values():
            self._layout.removeWidget(btn)
            btn.setParent(None)   # 立即移出可视树，防止旧 chip 与新 chip 叠影
            btn.deleteLater()
        self._buttons = {}
        for key, text in items:
            btn = QPushButton(text)
            btn.setObjectName(f'chip_{self.page_key}_{key}')
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty('class', 'chip_on' if key == self._current else 'chip')
            btn.clicked.connect(lambda _checked=False, k=key: self._activate(k))
            self._layout.insertWidget(self._layout.count() - 1, btn)
            self._buttons[key] = btn

    def _activate(self, key):
        self.set_current(key)
        self.changed.emit(key)

    def set_current(self, key):
        """仅切高亮，不触发 changed（供程序化注入筛选，避免重复刷新）。"""
        self._current = key
        for k, btn in self._buttons.items():
            btn.setProperty('class', 'chip_on' if k == key else 'chip')
            repolish(btn)

    def current(self):
        return self._current

    def has(self, key):
        return key in self._buttons
