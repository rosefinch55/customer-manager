# -*- coding: utf-8 -*-
"""TrailRow：核心客户成交轨迹条 —— 把「长期空白」画出来，而不是只写一句话。"""
from PyQt6.QtWidgets import QWidget, QLabel, QVBoxLayout, QHBoxLayout, QFrame
from PyQt6.QtCore import Qt

from ui_v2.components.section import fmt_money, short_text


def _trail_point(month, amount_text, gap=False, is_last=False):
    """一个轨迹点：左侧圆点 + 竖排「月份 / 金额」。"""
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(8)

    dot = QLabel()
    dot.setProperty('class', 'trailDotGap' if gap else 'trailDot')
    dot.setFixedSize(7, 7)
    dot_wrap = QWidget()
    dw = QVBoxLayout(dot_wrap)
    dw.setContentsMargins(0, 4, 0, 0)
    dw.addWidget(dot)
    dw.addStretch()
    lay.addWidget(dot_wrap)

    text = QWidget()
    tl = QVBoxLayout(text)
    tl.setContentsMargins(0, 0, 0, 0)
    tl.setSpacing(1)
    m = QLabel(month)
    m.setProperty('class', 'trailDate')
    a = QLabel(amount_text)
    a.setProperty('class', 'trailAmtGap' if gap else 'trailAmt')
    tl.addWidget(m)
    tl.addWidget(a)
    lay.addWidget(text)
    lay.addStretch()
    return box


class TrailRow(QWidget):
    """points: [{'month': 'YYYY-MM', 'amount': 1234.0}, ...]；gap_days 为末格红色提示。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 14, 0, 0)
        self._layout.setSpacing(6)

    def set_points(self, points, gap_days=None):
        while self._layout.count():
            item = self._layout.takeAt(0)
            w = item.widget()
            if w:
                # setParent(None) 立即移出可视树，避免旧轨迹点残留重影
                w.setParent(None)
                w.deleteLater()
        if not points and gap_days is None:
            lbl = QLabel('暂无成交记录')
            lbl.setProperty('class', 'trailDate')
            self._layout.addWidget(lbl)
            self._layout.addStretch()
            return
        for pt in points:
            self._layout.addWidget(_trail_point(pt.get('month', '—'),
                                                fmt_money(pt.get('amount', 0))), 1)
        if gap_days is not None:
            self._layout.addWidget(
                _trail_point('至今无成交', f'已空 {gap_days} 天', gap=True, is_last=True), 1)
        else:
            self._layout.addStretch()
