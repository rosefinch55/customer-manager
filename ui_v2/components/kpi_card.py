# -*- coding: utf-8 -*-
"""KpiCard：概览页顶部读数卡（常规 + hero 主色大卡两种形态）。"""
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout
from PyQt6.QtCore import Qt


class KpiCard(QFrame):
    def __init__(self, name, label, value='', foot='', hero=False, parent=None):
        super().__init__(parent)
        self.name = name
        self.setObjectName(f'kpi_{name}')
        self.setProperty('class', 'kpiHero' if hero else 'kpi')

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(4)

        self.label = QLabel(label)
        self.label.setProperty('class', 'kpiLabelHero' if hero else 'kpiLabel')

        self.value = QLabel(value)
        self.value.setObjectName(f'kpiValue_{name}')
        self.value.setProperty('class', 'kpiValueHero' if hero else 'kpiValue')
        self.value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.foot = QLabel(foot)
        self.foot.setProperty('class', 'kpiFootHero' if hero else 'kpiFoot')
        self.foot.setWordWrap(True)

        lay.addWidget(self.label)
        lay.addWidget(self.value)
        lay.addWidget(self.foot)

    def set_value(self, text):
        self.value.setText(str(text))

    def set_foot(self, text):
        self.foot.setText(str(text))

    def value_text(self):
        return self.value.text()
