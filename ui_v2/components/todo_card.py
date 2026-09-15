# -*- coding: utf-8 -*-
"""TodoCard：概览「待处理」清单，每项可点击并携带跳转条件（go / filter）。"""
from PyQt6.QtWidgets import QFrame, QLabel, QHBoxLayout, QVBoxLayout, QWidget
from PyQt6.QtCore import Qt, pyqtSignal

from ui_v2.components.card import Card
from ui_v2.components.section import repolish


def _clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w:
            # setParent(None) 立刻把旧控件移出可视树；只调 deleteLater() 会留下「幽灵」
            # —— 控件已不在布局里但仍在父级上按旧几何位置绘制，重渲染时和新的叠在一起。
            w.setParent(None)
            w.deleteLater()


class _TodoRow(QFrame):
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty('class', 'todoItem')
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class TodoCard(Card):
    triggered = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(title='待处理', variant='cardTight', parent=parent)
        self.setObjectName('card_todo')
        self._rows = []

    def set_items(self, items):
        _clear_layout(self.body)
        self._rows = []
        self.set_subtitle(f'共 {len(items)} 项')

        for i, it in enumerate(items):
            row = _TodoRow()
            row.setObjectName(f'todo_{i}')
            row.setProperty('go', it.get('go'))
            row.setProperty('filter', it.get('filter'))
            lay = QHBoxLayout(row)
            lay.setContentsMargins(8, 8, 8, 8)
            lay.setSpacing(11)

            badge = QLabel(str(it.get('n', '')))
            badge.setProperty('class', f"todoBadge{(it.get('kind') or 'g').upper()}")
            badge.setFixedSize(22, 22)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(badge)

            text_box = QWidget()
            tl = QVBoxLayout(text_box)
            tl.setContentsMargins(0, 0, 0, 0)
            tl.setSpacing(1)
            t = QLabel(str(it.get('text', '')))
            t.setProperty('class', 'todoTitle')
            s = QLabel(str(it.get('sub', '')))
            s.setProperty('class', 'todoSub')
            tl.addWidget(t)
            tl.addWidget(s)
            lay.addWidget(text_box, 1)

            go = QLabel('›')
            go.setProperty('class', 'todoGo')
            go.setFixedWidth(12)
            lay.addWidget(go)

            row.clicked.connect(lambda idx=i: self.triggered.emit(idx))
            self.body.addWidget(row)
            self._rows.append(row)

    def row_widget(self, index):
        return self._rows[index] if 0 <= index < len(self._rows) else None
