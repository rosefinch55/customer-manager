# -*- coding: utf-8 -*-
"""PageBanner：页面顶部横幅"""
from PyQt6.QtWidgets import (
    QVBoxLayout, QLabel, QFrame
)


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
