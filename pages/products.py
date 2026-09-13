# -*- coding: utf-8 -*-
"""ProductPage：商品管理页"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QLineEdit, QMessageBox, QFrame, QAbstractItemView, QScrollArea
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
import database as db
from utils import safe_str, setup_row_numbers, make_number_item, make_int_item, show_error
from theme import PAGE_COLORS
from widgets.banner import PageBanner
from widgets.cards import make_data_card


class ProductPage(QWidget):
    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window
        self.current_data = None
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        c = PAGE_COLORS['products']
        banner = PageBanner(f'{c["icon"]} 商品管理', '管理商品信息、价格、成本和库存', c['banner'])
        main_layout.addWidget(banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(16)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText('🔍 搜索商品名...')
        self.search_box.setProperty('class', 'searchBox')
        self.search_box.textChanged.connect(self.filter_data)

        btn_add = QPushButton('＋ 新增')
        btn_add.setProperty('class', 'btn_success')
        btn_add.clicked.connect(self.add_product)

        btn_edit = QPushButton('✏️ 编辑')
        btn_edit.setProperty('class', 'btn_warning')
        btn_edit.clicked.connect(self.edit_product)

        btn_delete = QPushButton('🗑️ 删除')
        btn_delete.setProperty('class', 'btn_danger')
        btn_delete.clicked.connect(self.delete_product)

        btn_refresh = QPushButton('🔄 刷新')
        btn_refresh.setProperty('class', 'btn_outline')
        btn_refresh.clicked.connect(self.load_data)

        self.table = QTableWidget()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        setup_row_numbers(self.table)

        card = make_data_card(self.table, self.search_box, [btn_add, btn_edit, btn_delete, btn_refresh])
        layout.addWidget(card, 1)

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

    def load_data(self):
        try:
            self.current_data = db.get_all_products()
        except Exception as e:
            show_error(self, '数据加载失败', e)
            return
        self.update_table(self.current_data)

    def update_table(self, df):
        self.table.setSortingEnabled(False)
        self.table.clear()
        if df.empty:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.table.setSortingEnabled(True)
            return

        columns = ['消费商品编号', '商品名', '价格', '成本每件', '库存', '置办时间', '备注']
        labels = ['编号', '商品名', '售价(元)', '成本(元)', '库存', '置办时间', '备注']
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(labels)
        self.table.setRowCount(len(df))

        for i, (_, row) in enumerate(df.iterrows()):
            self.table.setItem(i, 0, QTableWidgetItem(safe_str(row['消费商品编号'])))
            self.table.setItem(i, 1, QTableWidgetItem(safe_str(row['商品名'])))

            price_val = float(row['价格']) if row['价格'] else 0
            cost_val = float(row['成本每件']) if row['成本每件'] else 0

            price_item = make_number_item(price_val)
            price_item.setForeground(QColor('#2d2d2b'))
            self.table.setItem(i, 2, price_item)

            cost_item = make_number_item(cost_val)
            cost_item.setForeground(QColor('#787671'))
            self.table.setItem(i, 3, cost_item)

            stock_val = int(row['库存']) if row['库存'] is not None else 0
            stock_item = make_int_item(stock_val)
            stock_item.setData(Qt.ItemDataRole.UserRole, stock_val)
            self.table.setItem(i, 4, stock_item)
            pdate = safe_str(row['置办时间'])
            self.table.setItem(i, 5, QTableWidgetItem(pdate))
            note = safe_str(row['备注'])
            self.table.setItem(i, 6, QTableWidgetItem(note))

        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.resizeColumnsToContents()
        if self.table.columnWidth(0) < 60:
            self.table.setColumnWidth(0, 60)

    def filter_data(self):
        keyword = self.search_box.text().strip()
        if not keyword:
            self.update_table(self.current_data)
            return
        filtered = self.current_data[
            self.current_data['商品名'].str.contains(keyword, na=False)
        ]
        self.update_table(filtered)

    def get_selected_row(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.warning(self, '提示', '请先选择一行数据')
            return None
        row_idx = rows[0].row()
        price_item = self.table.item(row_idx, 2)
        cost_item = self.table.item(row_idx, 3)
        stock_item = self.table.item(row_idx, 4)
        return {
            '消费商品编号': self.table.item(row_idx, 0).text(),
            '商品名': self.table.item(row_idx, 1).text(),
            '价格': price_item.data(Qt.ItemDataRole.UserRole) if price_item else 0,
            '成本每件': cost_item.data(Qt.ItemDataRole.UserRole) if cost_item else 0,
            '库存': stock_item.data(Qt.ItemDataRole.UserRole) if stock_item else 0,
            '置办时间': self.table.item(row_idx, 5).text(),
            '备注': self.table.item(row_idx, 6).text(),
        }

    def add_product(self):
        if not self.main_window:
            return
        fields = [
            ('商品名', 'text', '商品名'),
            ('价格', 'float', '售价(元)'),
            ('成本每件', 'float', '成本(元)'),
            ('库存', 'int', '库存数量'),
            ('置办时间', 'date', '置办时间'),
            ('备注', 'textarea', '备注'),
        ]
        self.main_window.side_panel.open_for('新增商品', fields, on_save=self._save_new_product)

    def _save_new_product(self, vals):
        if not vals['商品名'].strip():
            QMessageBox.warning(self, '提示', '商品名不能为空')
            return False
        try:
            new_id = db.get_next_id('商品表')
            db.add_product(
                new_id, vals['商品名'].strip(),
                vals['价格'], vals['成本每件'],
                vals['库存'], vals['置办时间'] or None,
                vals['备注'] or None
            )
            self.load_data()
            QMessageBox.information(self, '成功', f'商品已添加，编号: {new_id}')
        except Exception as e:
            show_error(self, '添加失败', e)
            return False

    def edit_product(self):
        row = self.get_selected_row()
        if not row or not self.main_window:
            return

        data = {
            '商品名': row['商品名'],
            '价格': float(row['价格']) if row['价格'] else 0,
            '成本每件': float(row['成本每件']) if row['成本每件'] else 0,
            '库存': int(row['库存']) if row['库存'] else 0,
            '置办时间': row['置办时间'] if row['置办时间'] else None,
            '备注': row['备注'],
        }
        fields = [
            ('商品名', 'text', '商品名'),
            ('价格', 'float', '售价(元)'),
            ('成本每件', 'float', '成本(元)'),
            ('库存', 'int', '库存数量'),
            ('置办时间', 'date', '置办时间'),
            ('备注', 'textarea', '备注'),
        ]
        self.main_window.side_panel.open_for(
            '编辑商品', fields, data,
            on_save=lambda vals: self._save_edit_product(row['消费商品编号'], vals)
        )

    def _save_edit_product(self, product_id, vals):
        if not vals['商品名'].strip():
            QMessageBox.warning(self, '提示', '商品名不能为空')
            return False
        try:
            db.update_product(
                product_id, vals['商品名'].strip(),
                vals['价格'], vals['成本每件'],
                vals['库存'], vals['置办时间'] or None,
                vals['备注'] or None
            )
            self.load_data()
            QMessageBox.information(self, '成功', '商品已更新')
        except Exception as e:
            show_error(self, '更新失败', e)
            return False

    def delete_product(self):
        row = self.get_selected_row()
        if not row:
            return
        order_count = db.get_product_order_count(row['消费商品编号'])
        if order_count > 0:
            msg = (f'商品 [{row["商品名"]}] 有 {order_count} 条消费记录。\n'
                   f'删除商品将同时删除这些消费流水，历史营业额和利润报表会随之改变，\n'
                   f'此操作不可恢复！\n\n'
                   f'确定要继续吗？')
        else:
            msg = f'确定要删除商品 [{row["商品名"]}] 吗？'
        reply = QMessageBox.question(
            self, '确认删除', msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                db.delete_product(row['消费商品编号'])
                self.load_data()
                QMessageBox.information(self, '成功', '商品已删除')
            except Exception as e:
                show_error(self, '删除失败', e)


# ===================================================================
# 消费记录页
# ===================================================================
