# -*- coding: utf-8 -*-
"""OrderPage：消费记录页"""
import math

import pandas as pd
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QLineEdit, QMessageBox, QFrame, QAbstractItemView, QScrollArea
)
from PyQt6.QtCore import Qt
import database as db
from utils import safe_str, setup_row_numbers, make_number_item, make_int_item, show_error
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
        try:
            self.current_data = db.get_all_orders()
            customers = db.get_all_customers()
            products = db.get_all_products()
        except Exception as e:
            show_error(self, '数据加载失败', e)
            # 置成列结构正确的空表：后续搜索等路径都安全，页面不会因 None 崩溃
            self.current_data = pd.DataFrame(columns=[
                'id', '消费商品编号', '消费商品个数', '备注', '序号', '消费时间', '成交单价', '成交成本'])
            self.customer_cache = {}
            self.product_cache = {}
            self.product_stock_cache = {}
            self.product_price_cache = {}
            self.product_cost_cache = {}
            self.update_table(self.current_data)
            return

        self.customer_cache = {}
        for _, r in customers.iterrows():
            self.customer_cache[str(r['id'])] = str(r['昵称'])

        self.product_cache = {}
        self.product_stock_cache = {}
        # 价格/成本缓存用于保存前做亏损单强提示（与下单时取快照的口径一致）
        self.product_price_cache = {}
        self.product_cost_cache = {}
        for _, r in products.iterrows():
            pid = str(r['消费商品编号'])
            self.product_cache[pid] = str(r['商品名']) if r['商品名'] else ''
            self.product_stock_cache[pid] = int(r['库存']) if r['库存'] is not None else 0
            self.product_price_cache[pid] = float(r['价格']) if r['价格'] else 0.0
            self.product_cost_cache[pid] = float(r['成本每件']) if r['成本每件'] else 0.0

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

            # 小计按下单时的成交价快照计算，改价不影响历史
            deal_price = row.get('成交单价', None)
            try:
                unit_price = float(deal_price)
                if math.isnan(unit_price):
                    unit_price = 0.0
            except (TypeError, ValueError):
                unit_price = 0.0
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
        if self.current_data is None:
            return
        keyword = self.search_box.text().strip()
        if not keyword:
            self.update_table(self.current_data)
            return
        # 按客户ID或昵称匹配（昵称命中其全部消费记录）
        match_ids = {cid for cid, nick in self.customer_cache.items() if keyword in nick}
        ids = self.current_data['id'].astype(str)
        mask = ids.str.contains(keyword, na=False) | ids.isin(match_ids)
        self.update_table(self.current_data[mask])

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

    def _make_fields(self, customers, products):
        """组合框选项带 userData（编号），显示文本仅用于展示，
        避免昵称/商品名里含 ' - ' 时按文本切分解析出错"""
        return [
            ('id', 'combo', [(f"{r['id']} - {r['昵称']}", str(r['id'])) for _, r in customers.iterrows()]),
            ('消费商品编号', 'combo', [(f"{r['消费商品编号']} - {r['商品名']}", str(r['消费商品编号'])) for _, r in products.iterrows()]),
            ('消费商品个数', 'int', '数量'),
            ('消费时间', 'date', '消费时间'),
            ('备注', 'textarea', '备注'),
        ]

    def _wire_qty_limit(self, extra_stock=0):
        """数量下限 1，上限跟随所选商品库存（编辑时加上本单已占的数量）"""
        panel = self.main_window.side_panel
        combo = panel.widgets.get('消费商品编号')
        qty_spin = panel.widgets.get('消费商品个数')
        if combo is None or qty_spin is None:
            return
        qty_spin.setMinimum(1)

        def sync_max(*_):
            stock = self.product_stock_cache.get(combo.currentData(), 0)
            qty_spin.setMaximum(max(stock + extra_stock, 1))
            if qty_spin.value() > stock + extra_stock and stock + extra_stock > 0:
                qty_spin.setValue(stock + extra_stock)

        combo.currentIndexChanged.connect(sync_max)
        sync_max()

    def add_order(self):
        if not self.main_window:
            return
        customers = db.get_all_customers()
        products = db.get_all_products()
        if customers.empty or products.empty:
            QMessageBox.warning(self, '提示', '请先添加客户和商品')
            return

        fields = self._make_fields(customers, products)
        self.main_window.side_panel.open_for('新增消费记录', fields, on_save=self._save_new_order)
        self._wire_qty_limit()

    def _orig_snapshot(self, seq, col):
        """从当前数据里取某条历史记录的成交价/成本快照，取不到返回 None。"""
        try:
            m = self.current_data[self.current_data['序号'].astype(str) == str(seq)]
            if m.empty:
                return None
            val = m.iloc[0][col]
            if val is None:
                return None
            fv = float(val)
            return None if math.isnan(fv) else fv
        except (KeyError, ValueError, TypeError):
            return None

    def _confirm_loss(self, unit_price, unit_cost, qty):
        """成交单价低于成交成本时弹强提示；清货属正常业务，确认后仍允许保存。"""
        if unit_cost > unit_price:
            loss = (unit_cost - unit_price) * qty
            reply = QMessageBox.question(
                self, '亏损提示', f'此单预计亏损 ¥{loss:.2f}，确认保存？',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            return reply == QMessageBox.StandardButton.Yes
        return True

    def _save_new_order(self, vals):
        cid = vals['id']
        pcode = vals['消费商品编号']
        if vals['消费商品个数'] < 1:
            QMessageBox.warning(self, '提示', '数量至少为 1')
            return False
        # 新单按商品当前价/成本取快照，据此判断是否亏损
        unit_price = self.product_price_cache.get(pcode, 0.0)
        unit_cost = self.product_cost_cache.get(pcode, 0.0)
        if not self._confirm_loss(unit_price, unit_cost, vals['消费商品个数']):
            return False
        try:
            seq = db.get_next_seq()
            db.add_order(cid, pcode, vals['消费商品个数'], seq,
                        vals['消费时间'] or None, vals['备注'] or None)
            self.load_data()
            QMessageBox.information(self, '成功', f'消费记录已添加，序号: {seq}')
        except Exception as e:
            show_error(self, '添加失败', e)
            return False

    def edit_order(self):
        row = self.get_selected_row()
        if not row or not self.main_window:
            return

        customers = db.get_all_customers()
        products = db.get_all_products()

        orig_pid = row['消费商品编号']
        orig_qty = int(row['消费商品个数']) if row['消费商品个数'] else 0

        data = {
            'id': row['id'],
            '消费商品编号': orig_pid,
            '消费商品个数': orig_qty,
            '消费时间': row['消费时间'] if row['消费时间'] else None,
            '备注': row['备注'],
        }
        fields = self._make_fields(customers, products)
        self.main_window.side_panel.open_for(
            '编辑消费记录', fields, data,
            on_save=lambda vals: self._save_edit_order(row['id'], row['序号'], orig_pid, orig_qty, vals)
        )
        self._wire_qty_limit(extra_stock=orig_qty)

    def _save_edit_order(self, customer_id, seq, orig_pid, orig_qty, vals):
        cid = vals['id']
        pcode = vals['消费商品编号']
        if vals['消费商品个数'] < 1:
            QMessageBox.warning(self, '提示', '数量至少为 1')
            return False
        # 同商品时库存上限要算上本单已占的数量
        if pcode == orig_pid and vals['消费商品个数'] - orig_qty > self.product_stock_cache.get(pcode, 0):
            QMessageBox.warning(self, '提示', f'库存不足：该商品当前仅剩 {self.product_stock_cache.get(pcode, 0)} 件')
            return False
        # 未换商品时快照不变，用历史快照判断；换商品则按当前价/成本重新取快照
        if pcode == orig_pid:
            unit_price = self._orig_snapshot(seq, '成交单价')
            unit_cost = self._orig_snapshot(seq, '成交成本')
            if unit_price is None or unit_cost is None:
                unit_price = self.product_price_cache.get(pcode, 0.0)
                unit_cost = self.product_cost_cache.get(pcode, 0.0)
        else:
            unit_price = self.product_price_cache.get(pcode, 0.0)
            unit_cost = self.product_cost_cache.get(pcode, 0.0)
        if not self._confirm_loss(unit_price, unit_cost, vals['消费商品个数']):
            return False
        try:
            db.update_order(customer_id, seq, pcode,
                           vals['消费商品个数'],
                           vals['消费时间'] or None, vals['备注'] or None,
                           new_customer_id=cid)
            self.load_data()
            QMessageBox.information(self, '成功', '消费记录已更新')
        except Exception as e:
            show_error(self, '更新失败', e)
            return False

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
                QMessageBox.information(self, '成功', '消费记录已删除，库存已回补')
            except Exception as e:
                show_error(self, '删除失败', e)


# ===================================================================
# 统计概览页
# ===================================================================
