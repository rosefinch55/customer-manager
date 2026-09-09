# -*- coding: utf-8 -*-
"""make_data_card：数据卡片容器"""
from PyQt6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QFrame
)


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
