# -*- coding: utf-8 -*-
"""OrderPage：消费记录页"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QLineEdit, QMessageBox, QFrame, QAbstractItemView, QScrollArea
)
from PyQt6.QtCore import Qt
import database as db
from utils import safe_str, setup_row_numbers, make_number_item, make_int_item
from theme import PAGE_COLORS
from widgets.banner import PageBanner
from widgets.cards import make_data_card


class OrderPage(QWidget):
    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window
        self.current_data = None
        self.customer_cache = {}
        self.product_cache = {}
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        c = PAGE_COLORS['orders']
        banner = PageBanner(f'{c["icon"]} 消费记录', '查看和管理所有客户的消费流水', c['banner'])
        main_layout.addWidget(banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(16)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText('🔍 搜索客户ID或昵称...')
        self.search_box.setProperty('class', 'searchBox')
        self.search_box.textChanged.connect(self.filter_data)

        btn_add = QPushButton('＋ 新增')
        btn_add.setProperty('class', 'btn_success')
        btn_add.clicked.connect(self.add_order)

        btn_edit = QPushButton('✏️ 编辑')
        btn_edit.setProperty('class', 'btn_warning')
        btn_edit.clicked.connect(self.edit_order)

        btn_delete = QPushButton('🗑️ 删除')
        btn_delete.setProperty('class', 'btn_danger')
        btn_delete.clicked.connect(self.delete_order)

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
        self.current_data = db.get_all_orders()
        customers = db.get_all_customers()
        products = db.get_all_products()

        self.customer_cache = {}
        for _, r in customers.iterrows():
            self.customer_cache[str(r['id'])] = str(r['昵称'])

        self.product_cache = {}
        self.product_price_cache = {}
        for _, r in products.iterrows():
            pid = str(r['消费商品编号'])
            self.product_cache[pid] = str(r['商品名']) if r['商品名'] else ''
            self.product_price_cache[pid] = float(r['价格']) if r['价格'] else 0

        self.update_table(self.current_data)

    def update_table(self, df):
        self.table.setSortingEnabled(False)
        self.table.clear()
        if df.empty:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.table.setSortingEnabled(True)
            return

        columns = ['客户ID', '客户昵称', '商品名', '数量', '消费时间', '小计(元)', '备注']
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(columns)
        self.table.setRowCount(len(df))

        for i, (_, row) in enumerate(df.iterrows()):
            cid = safe_str(row['id'])
            pid = safe_str(row['消费商品编号'])
            seq = safe_str(row['序号'])

            cid_item = QTableWidgetItem(cid)
            cid_item.setData(Qt.ItemDataRole.UserRole, seq)
            self.table.setItem(i, 0, cid_item)
            nickname = self.customer_cache.get(cid, cid)
            self.table.setItem(i, 1, QTableWidgetItem(nickname))
            pname = self.product_cache.get(pid, pid)
            pname_item = QTableWidgetItem(pname)
            pname_item.setData(Qt.ItemDataRole.UserRole, pid)
            self.table.setItem(i, 2, pname_item)

            qty = int(row['消费商品个数']) if row['消费商品个数'] else 0
            self.table.setItem(i, 3, make_int_item(qty))

            cdate = safe_str(row['消费时间'])
            self.table.setItem(i, 4, QTableWidgetItem(cdate))

            unit_price = self.product_price_cache.get(pid, 0)
            subtotal = qty * unit_price
            self.table.setItem(i, 5, make_number_item(subtotal))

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
            self.current_data['id'].str.contains(keyword, na=False)
        ]
        self.update_table(filtered)

    def get_selected_row(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.warning(self, '提示', '请先选择一行数据')
            return None
        row_idx = rows[0].row()
        cid_item = self.table.item(row_idx, 0)
        seq = cid_item.data(Qt.ItemDataRole.UserRole) if cid_item else None
        pid_item = self.table.item(row_idx, 2)
        pid = pid_item.data(Qt.ItemDataRole.UserRole) if pid_item else None
        return {
            '序号': seq,
            'id': cid_item.text() if cid_item else '',
            '消费商品编号': pid,
            '消费商品个数': self.table.item(row_idx, 3).text() if self.table.item(row_idx, 3) else '0',
            '消费时间': self.table.item(row_idx, 4).text() if self.table.item(row_idx, 4) else '',
            '备注': self.table.item(row_idx, 6).text() if self.table.item(row_idx, 6) else '',
        }

    def add_order(self):
        if not self.main_window:
            return
        customers = db.get_all_customers()
        products = db.get_all_products()
        if customers.empty or products.empty:
            QMessageBox.warning(self, '提示', '请先添加客户和商品')
            return

        fields = [
            ('id', 'combo', [f"{r['id']} - {r['昵称']}" for _, r in customers.iterrows()]),
            ('消费商品编号', 'combo', [f"{r['消费商品编号']} - {r['商品名']}" for _, r in products.iterrows()]),
            ('消费商品个数', 'int', '数量'),
            ('消费时间', 'date', '消费时间'),
            ('备注', 'textarea', '备注'),
        ]
        self.main_window.side_panel.open_for('新增消费记录', fields, on_save=self._save_new_order)

    def _save_new_order(self, vals):
        cid = vals['id'].split(' - ')[0]
        pcode = vals['消费商品编号'].split(' - ')[0]
        seq = db.get_next_seq()
        try:
            db.add_order(cid, pcode, vals['消费商品个数'], seq,
                        vals['消费时间'] or None, vals['备注'] or None)
            self.load_data()
            QMessageBox.information(self, '成功', f'消费记录已添加，序号: {seq}')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'添加失败: {e}')

    def edit_order(self):
        row = self.get_selected_row()
        if not row or not self.main_window:
            return

        customers = db.get_all_customers()
        products = db.get_all_products()

        cid_text = row['id']
        nickname = self.customer_cache.get(cid_text, cid_text)
        cid_combo_text = f"{cid_text} - {nickname}"

        orig_pid = row['消费商品编号']
        pname = self.product_cache.get(orig_pid, '')
        pcode_combo_text = f"{orig_pid} - {pname}" if orig_pid else ''

        data = {
            'id': cid_combo_text,
            '消费商品编号': pcode_combo_text,
            '消费商品个数': int(row['消费商品个数']) if row['消费商品个数'] else 0,
            '消费时间': row['消费时间'] if row['消费时间'] else None,
            '备注': row['备注'],
        }
        fields = [
            ('id', 'combo', [f"{r['id']} - {r['昵称']}" for _, r in customers.iterrows()]),
            ('消费商品编号', 'combo', [f"{r['消费商品编号']} - {r['商品名']}" for _, r in products.iterrows()]),
            ('消费商品个数', 'int', '数量'),
            ('消费时间', 'date', '消费时间'),
            ('备注', 'textarea', '备注'),
        ]
        self.main_window.side_panel.open_for(
            '编辑消费记录', fields, data,
            on_save=lambda vals: self._save_edit_order(row['id'], row['序号'], vals)
        )

    def _save_edit_order(self, customer_id, seq, vals):
        cid = vals['id'].split(' - ')[0]
        pcode = vals['消费商品编号'].split(' - ')[0]
        try:
            db.update_order(cid, seq, pcode,
                           vals['消费商品个数'],
                           vals['消费时间'] or None, vals['备注'] or None)
            self.load_data()
            QMessageBox.information(self, '成功', '消费记录已更新')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'更新失败: {e}')

    def delete_order(self):
        row = self.get_selected_row()
        if not row:
            return
        reply = QMessageBox.question(
            self, '确认删除',
            f'确定要删除序号为 [{row["序号"]}] 的消费记录吗？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                db.delete_order(row['id'], row['序号'])
                self.load_data()
                QMessageBox.information(self, '成功', '消费记录已删除')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'删除失败: {e}')


# ===================================================================
# 统计概览页
# ===================================================================
