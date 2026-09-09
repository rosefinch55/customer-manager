# -*- coding: utf-8 -*-
"""LimitedCombo：限制下拉可见行数的组合框"""
from PyQt6.QtWidgets import (
    QComboBox
)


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
