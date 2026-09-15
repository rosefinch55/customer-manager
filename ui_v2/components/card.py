# -*- coding: utf-8 -*-
"""Card：通用卡片容器（标题 + 副标题 + 内容区），对应设计稿的 .card。"""
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout, QHBoxLayout, QWidget


class Card(QFrame):
    """卡片。`body` 是内容区的 QVBoxLayout；variant 决定底色/边框（card/cardTight/cardCore）。"""

    def __init__(self, title='', subtitle='', variant='card', parent=None):
        super().__init__(parent)
        self.setProperty('class', variant)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.setSpacing(14)

        self.title_label = None
        self.sub_label = None
        self.header_layout = None
        if title:
            header = QWidget()
            hl = QHBoxLayout(header)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setSpacing(10)
            self.title_label = QLabel(title)
            self.title_label.setProperty('class', 'cardTitle')
            hl.addWidget(self.title_label)
            hl.addStretch()
            self.sub_label = QLabel(subtitle)
            self.sub_label.setProperty('class', 'cardSub')
            hl.addWidget(self.sub_label)
            self.header_layout = hl
            outer.addWidget(header)

        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(12)
        outer.addLayout(self.body)

    def add_header_widget(self, widget):
        """把按钮等加到标题行右侧（在副标题之后）。"""
        if self.header_layout is not None:
            self.header_layout.addWidget(widget)

    def set_subtitle(self, text):
        if self.sub_label is not None:
            self.sub_label.setText(text)

    def add(self, widget, stretch=0):
        self.body.addWidget(widget, stretch)

    def add_layout(self, layout):
        self.body.addLayout(layout)
