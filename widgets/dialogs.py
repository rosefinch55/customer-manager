# -*- coding: utf-8 -*-
"""TableDialog：通用表格弹窗"""
from PyQt6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QLabel, QDialog, QAbstractItemView
)
from PyQt6.QtGui import QColor
from utils import safe_str, setup_row_numbers, make_number_item, make_int_item
from theme import DIALOG_STYLE


class TableDialog(QDialog):
    def __init__(self, title, columns, labels, data_df, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(900, 600)
        self.setStyleSheet(DIALOG_STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title_label = QLabel(title)
        title_label.setObjectName('dialogTitle')
        layout.addWidget(title_label)

        table = QTableWidget()
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setAlternatingRowColors(True)
        table.setSortingEnabled(True)
        table.setColumnCount(len(columns))
        table.setHorizontalHeaderLabels(labels)
        table.setRowCount(len(data_df))

        for i, (_, row) in enumerate(data_df.iterrows()):
            for j, col in enumerate(columns):
                val = row.get(col)
                if val is None:
                    table.setItem(i, j, QTableWidgetItem(''))
                elif col in ('总消费金额', '总成本金额', '盈利金额', '价格', '成本每件', '总销售额', '总利润'):
                    item = make_number_item(val)
                    if col == '盈利金额' or col == '总利润':
                        fv = float(val)
                        if fv > 0:
                            item.setForeground(QColor('#1ea64a'))
                        elif fv < 0:
                            item.setForeground(QColor('#cc3333'))
                    table.setItem(i, j, item)
                elif col in ('总销量', '消费次数'):
                    table.setItem(i, j, make_int_item(val))
                elif col in ('消费金额(元)',):
                    table.setItem(i, j, make_number_item(val))
                elif col == '最近消费(天前)':
                    v = int(float(val)) if val is not None and val != '' else 0
                    table.setItem(i, j, QTableWidgetItem('-' if v >= 9999 else str(v)))
                else:
                    table.setItem(i, j, QTableWidgetItem(safe_str(val)))

        table.setSortingEnabled(True)
        table.horizontalHeader().setStretchLastSection(True)
        table.resizeColumnsToContents()
        # 客户ID和昵称列扩宽100%
        for j, col in enumerate(columns):
            if col in ('客户ID', '昵称'):
                table.setColumnWidth(j, table.columnWidth(j) * 2)
        setup_row_numbers(table)
        layout.addWidget(table, 1)

        close_btn = QPushButton('关闭')
        close_btn.setProperty('class', 'btn_primary')
        close_btn.setFixedWidth(100)
        close_btn.clicked.connect(self.accept)
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)
