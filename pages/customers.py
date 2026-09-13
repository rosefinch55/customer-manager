# -*- coding: utf-8 -*-
"""CustomerPage：客户管理页"""
import pandas as pd
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QLineEdit, QMessageBox, QFrame, QAbstractItemView, QScrollArea
)
from PyQt6.QtCore import Qt
import database as db
from utils import safe_str, setup_row_numbers, show_error
from theme import PAGE_COLORS
from widgets.banner import PageBanner
from widgets.cards import make_data_card


class CustomerPage(QWidget):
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

        c = PAGE_COLORS['customers']
        banner = PageBanner(f'{c["icon"]} 客户管理', '管理所有客户的基本信息、性别和备注', c['banner'])
        main_layout.addWidget(banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(16)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText('🔍 搜索昵称/编号/备注...')
        self.search_box.setProperty('class', 'searchBox')
        self.search_box.textChanged.connect(self.filter_data)

        btn_add = QPushButton('＋ 新增')
        btn_add.setProperty('class', 'btn_success')
        btn_add.clicked.connect(self.add_customer)

        btn_edit = QPushButton('✏️ 编辑')
        btn_edit.setProperty('class', 'btn_warning')
        btn_edit.clicked.connect(self.edit_customer)

        btn_delete = QPushButton('🗑️ 删除')
        btn_delete.setProperty('class', 'btn_danger')
        btn_delete.clicked.connect(self.delete_customer)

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
            self.current_data = db.get_all_customers()
        except Exception as e:
            show_error(self, '数据加载失败', e)
            # 置成列结构正确的空表：后续搜索等路径都安全，页面不会因 None 崩溃
            self.current_data = pd.DataFrame(columns=['id', '昵称', '性别', '出生时间', '备注'])
        self.update_table(self.current_data)

    def update_table(self, df):
        self.table.setSortingEnabled(False)
        self.table.clear()
        if df.empty:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.table.setSortingEnabled(True)
            return

        columns = ['id', '昵称', '性别', '出生时间', '备注']
        labels = ['编号', '昵称', '性别', '出生日期', '备注']
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(labels)
        self.table.setRowCount(len(df))

        for i, (_, row) in enumerate(df.iterrows()):
            self.table.setItem(i, 0, QTableWidgetItem(safe_str(row['id'])))
            self.table.setItem(i, 1, QTableWidgetItem(safe_str(row['昵称'])))
            gender_item = QTableWidgetItem()
            gender_item.setText('男' if row['性别'] == 1 or row['性别'] == '1' else '女')
            gender_item.setData(Qt.ItemDataRole.UserRole, 1 if row['性别'] == 1 or row['性别'] == '1' else 0)
            self.table.setItem(i, 2, gender_item)

            birth = safe_str(row['出生时间'])
            self.table.setItem(i, 3, QTableWidgetItem(birth))
            note = safe_str(row['备注'])
            self.table.setItem(i, 4, QTableWidgetItem(note))

        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.resizeColumnsToContents()
        if self.table.columnWidth(0) < 60:
            self.table.setColumnWidth(0, 60)

    def filter_data(self):
        if self.current_data is None:
            return
        keyword = self.search_box.text().strip()
        if not keyword:
            self.update_table(self.current_data)
            return
        df = self.current_data
        mask = (
            df['昵称'].astype(str).str.contains(keyword, na=False)
            | df['id'].astype(str).str.contains(keyword, na=False)
            | df['备注'].astype(str).str.contains(keyword, na=False)
        )
        self.update_table(df[mask])

    def get_selected_row(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.warning(self, '提示', '请先选择一行数据')
            return None
        row_idx = rows[0].row()

        def cell_text(col):
            it = self.table.item(row_idx, col)
            return it.text() if it else ''

        return {
            'id': cell_text(0),
            '昵称': cell_text(1),
            '性别': cell_text(2),
            '出生时间': cell_text(3),
            '备注': cell_text(4),
        }

    def add_customer(self):
        if not self.main_window:
            return
        panel = self.main_window.side_panel
        fields = [
            ('昵称', 'text', '昵称'),
            ('性别', 'bool', '性别'),
            ('出生时间', 'date', '出生时间'),
            ('备注', 'textarea', '备注'),
        ]
        panel.open_for('新增客户', fields, on_save=self._save_new_customer)

    def _save_new_customer(self, vals):
        if not vals['昵称'].strip():
            QMessageBox.warning(self, '提示', '昵称不能为空')
            return False
        gender = 1 if vals['性别'] == '男' else 0
        birth = vals['出生时间'] if vals['出生时间'] else None
        note = vals['备注'] if vals['备注'] else None
        try:
            new_id = db.get_next_id('客户表')
            db.add_customer(new_id, vals['昵称'].strip(), gender, birth, note)
            self.load_data()
            QMessageBox.information(self, '成功', f'客户已添加，ID: {new_id}')
        except Exception as e:
            show_error(self, '添加失败', e)
            return False

    def edit_customer(self):
        row = self.get_selected_row()
        if not row or not self.main_window:
            return

        gender_val = 1 if row['性别'] == '男' else 0
        data = {
            '昵称': row['昵称'],
            '性别': gender_val,
            '出生时间': row['出生时间'] if row['出生时间'] else None,
            '备注': row['备注'],
        }
        fields = [
            ('昵称', 'text', '昵称'),
            ('性别', 'bool', '性别'),
            ('出生时间', 'date', '出生时间'),
            ('备注', 'textarea', '备注'),
        ]
        panel = self.main_window.side_panel
        panel.open_for('编辑客户', fields, data, on_save=lambda vals: self._save_edit_customer(row['id'], vals))

    def _save_edit_customer(self, customer_id, vals):
        if not vals['昵称'].strip():
            QMessageBox.warning(self, '提示', '昵称不能为空')
            return False
        gender = 1 if vals['性别'] == '男' else 0
        birth = vals['出生时间'] if vals['出生时间'] else None
        note = vals['备注'] if vals['备注'] else None
        try:
            db.update_customer(customer_id, vals['昵称'].strip(), gender, birth, note)
            self.load_data()
            QMessageBox.information(self, '成功', '客户已更新')
        except Exception as e:
            show_error(self, '更新失败', e)
            return False

    def delete_customer(self):
        row = self.get_selected_row()
        if not row:
            return
        order_count = db.get_customer_order_count(row['id'])
        if order_count > 0:
            msg = (f'客户 [{row["昵称"]}] 有 {order_count} 条消费记录。\n'
                   f'删除客户将同时删除所有消费记录，此操作不可恢复！\n\n'
                   f'确定要继续吗？')
        else:
            msg = f'确定要删除客户 [{row["昵称"]}] 吗？'
        reply = QMessageBox.question(
            self, '确认删除', msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                db.delete_customer(row['id'])
                self.load_data()
                QMessageBox.information(self, '成功', '客户已删除')
            except Exception as e:
                show_error(self, '删除失败', e)


# ===================================================================
# 商品管理页
# ===================================================================
