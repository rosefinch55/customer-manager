# -*- coding: utf-8 -*-
"""OrderPage：流水页 —— 成交流水表，亏损单整行淡红 + 「亏损」标签，可按亏损筛选。"""
import pandas as pd
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QHeaderView, QAbstractItemView
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor

import database as db
from utils import show_error
from ui_v2 import theme
from ui_v2 import data_api
from ui_v2.pages.base import BasePage
from ui_v2.components.card import Card
from ui_v2.components.chip_bar import ChipBar
from ui_v2.components.section import fmt_money, TagLabel, repolish

LOSS_BG = QColor('#f9ece9')


class OrderPage(BasePage):
    PAGE_KEY = 'orders'

    def __init__(self, state, app_window=None, parent=None):
        super().__init__(state, app_window, parent)
        self._rows = pd.DataFrame()
        self._row_seqs = []
        self._build()
        self._connect_state(search=True, months=True)
        self.refresh()

    # ------------------------------------------------------------------
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        card = Card('成交流水', '', variant='cardTight')
        self.card = card
        self.edit_btn = QPushButton('编辑')
        self.edit_btn.setProperty('class', 'btn_outline')
        self.edit_btn.clicked.connect(self.open_edit_form)
        self.del_btn = QPushButton('删除')
        self.del_btn.setProperty('class', 'btn_danger')
        self.del_btn.clicked.connect(lambda: self.delete_order())
        card.add_header_widget(self.edit_btn)
        card.add_header_widget(self.del_btn)

        self.chips = ChipBar('orders')
        self.chips.changed.connect(self.apply_filter)
        card.add(self.chips)

        self.table = QTableWidget()
        self.table.setObjectName('table_orders')
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(['序号', '客户', '货品', '数量', '小计', '成交时间'])
        self.table.verticalHeader().setDefaultSectionSize(40)
        hdr = self.table.horizontalHeader()
        # 货品列：原 Stretch 让 1280 基准下变成 552px、内容最长 167px，
        # 名称左对齐后右侧**385px 全空**（用户反馈「列宽依然不合适」）。
        # 改 Fixed 280px：最长「和田玉白玉修型磨光籽料」需 167+24=191，280 给 89px 裕量，
        # 表格右沿留 ~186px 空白卡内边距，比中间死区舒服得多。
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(2, 280)
        # 客户列 108→150：「客户E」需 102+24=126（108 已卡边），加长名字更宽松
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 150)
        # 成交时间 110→130：'2026-09-15' 需 66+24=90，130 给 40px 裕量避免被切
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(5, 130)
        # 序号 78→90：'000022' 需 42+24=66，90 给 24px 裕量
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 90)
        # 数量/小计 改 Fixed 避免 ResizeToContents 漏算 padding 截断
        # '156' 需 31+24=55 → 给 58；'¥1,200' 需 38+24=62 → 给 74
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(3, 58)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 74)
        self.table.cellClicked.connect(self._on_cell_clicked)
        card.add(self.table, 1)

        self.empty = QLabel('没有匹配的成交记录')
        self.empty.setObjectName('empty_orders')
        self.empty.setProperty('class', 'emptyHint')
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card.add(self.empty)

        root.addWidget(card, 1)

    # ------------------------------------------------------------------
    def refresh(self):
        chips = [('all', '全部'), ('loss', '仅亏损')]
        self.chips.set_current('loss' if self.state.order_loss_only else 'all')
        self.chips.set_chips(chips)

        rows = data_api.orders_detail(
            months=self.state.months,
            loss_only=self.state.order_loss_only,
            keyword=self.state.search)
        all_rows = data_api.orders_detail(months=self.state.months)
        self._rows = rows
        self._fill_table(rows)

        prefix = f'近 {self.state.months} 个月 · ' if self.state.months else ''
        self.card.set_subtitle(f'{prefix}{len(rows)} / {len(all_rows)} 条 · 按成交时间倒序')
        self.empty.setVisible(rows.empty)

        seqs = rows['序号'].astype(str).tolist()
        if self.state.selected_order_seq not in seqs:
            self.state.selected_order_seq = seqs[0] if seqs else None
        self._highlight_selected()

    def _fill_table(self, rows):
        self.table.setRowCount(0)
        self.table.setRowCount(len(rows))
        self._row_seqs = []
        for i, (_, r) in enumerate(rows.iterrows()):
            seq = str(r['序号'])
            self._row_seqs.append(seq)
            loss = float(r['毛利'] or 0) < 0

            seq_item = QTableWidgetItem(seq)
            seq_item.setForeground(Qt.GlobalColor.gray)
            self._place(i, 0, seq_item, loss)

            # 客户列：昵称 + 已停用小标签。用 cellWidget 而非 QTableWidgetItem，
            # 是因为「已停用」需要跟着昵称一起显示成标签，纯文本做不到；
            # WA_TransparentForMouseEvents 保证点击仍落到表格上（选中行不受影响）。
            cname_w = QWidget()
            cl = QHBoxLayout(cname_w)
            cl.setContentsMargins(12, 0, 0, 0)
            cl.setSpacing(6)
            cname = QLabel(str(r['客户昵称'] or ''))
            if loss:
                cname.setStyleSheet(f'color:{theme.DOWN};')
            cl.addWidget(cname)
            if int(r.get('客户已停用', 0) or 0) == 1:
                cl.addWidget(TagLabel('已停用', 'cold'))
            cl.addStretch()
            cname_w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self.table.setCellWidget(i, 1, cname_w)

            pname_w = QWidget()
            pl = QHBoxLayout(pname_w)
            pl.setContentsMargins(12, 0, 0, 0)
            pl.setSpacing(6)
            pname = QLabel(str(r['商品名'] or ''))
            if loss:
                pname.setStyleSheet(f'color:{theme.DOWN};')
            pl.addWidget(pname)
            if loss:
                pl.addWidget(TagLabel('亏损', 'loss'))
            pl.addStretch()
            pname_w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self.table.setCellWidget(i, 2, pname_w)

            qty_item = QTableWidgetItem(str(int(r['数量'] or 0)))
            qty_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._place(i, 3, qty_item, loss)

            sub_item = QTableWidgetItem(fmt_money(r['小计']))
            sub_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._place(i, 4, sub_item, loss)

            date_item = QTableWidgetItem(str(r['消费时间'] or '—'))
            date_item.setForeground(Qt.GlobalColor.gray)
            date_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._place(i, 5, date_item, loss)

    def _place(self, row, col, item, loss):
        if loss:
            item.setBackground(LOSS_BG)
        self.table.setItem(row, col, item)

    def _highlight_selected(self):
        if self.state.selected_order_seq in self._row_seqs:
            self.table.selectRow(self._row_seqs.index(self.state.selected_order_seq))
        else:
            self.table.clearSelection()

    def _on_cell_clicked(self, row, _col):
        if 0 <= row < len(self._row_seqs):
            # 点左侧列表换流水时，右侧若正开着编辑表单则自动收起（避免改错单）
            self.close_panel()
            self.state.selected_order_seq = self._row_seqs[row]

    # ------------------------------------------------------------------
    # 可编程接口
    # ------------------------------------------------------------------
    def apply_filter(self, key):
        self.set_loss_only(key == 'loss')

    def set_loss_only(self, flag):
        self.state.order_loss_only = bool(flag)
        self.refresh()

    def search(self, text):
        self.apply_search(text)

    def row_count(self):
        return self.table.rowCount()

    def visible_seqs(self):
        return list(self._row_seqs)

    def loss_only(self):
        return self.state.order_loss_only

    def current_filter(self):
        return 'loss' if self.state.order_loss_only else 'all'

    def selected_id(self):
        return self.state.selected_order_seq

    # ------------------------------------------------------------------
    # 增删改
    # ------------------------------------------------------------------
    def _order_fields(self, keep_customer_id=None):
        """下单表单字段。客户下拉默认排除停用客户（Q3：已停用的客户不该再记新账）。

        编辑既有流水时若原客户已停用，临时把该客户补进选项并标注「已停用」，
        避免改单时丢失客户（侧边面板按 userData 回选，补进后能正确选中）。
        """
        customers = db.get_all_customers(include_disabled=False)
        options = [(f"{r['id']} - {r['昵称']}", str(r['id']))
                   for _, r in customers.iterrows()]
        if keep_customer_id is not None and str(keep_customer_id) not in {v for _, v in options}:
            all_customers = db.get_all_customers()
            m = all_customers[all_customers['id'].astype(str) == str(keep_customer_id)]
            if not m.empty:
                r = m.iloc[0]
                options.append((f"{r['id']} - {r['昵称']}（已停用）", str(r['id'])))
        products = db.get_all_products()
        return [
            ('id', 'combo', options),
            ('消费商品编号', 'combo', [(f"{r['消费商品编号']} - {r['商品名']}", str(r['消费商品编号']))
                                       for _, r in products.iterrows()]),
            ('消费商品个数', 'int', '数量'),
            ('消费时间', 'date', '消费时间'),
            ('备注', 'textarea', '备注'),
        ]

    def _product_cache(self):
        ps = data_api.product_stats()
        cache = {}
        for _, r in ps.iterrows():
            pid = str(r['编号'])
            cache[pid] = {
                'stock': int(r['库存']) if r['库存'] == r['库存'] else 0,
                'price': float(r['价格']) if r['价格'] == r['价格'] else 0.0,
                'cost': float(r['成本']) if r['成本'] == r['成本'] else 0.0,
                'name': str(r['商品名'] or ''),
            }
        return cache

    def _confirm_loss(self, unit_price, unit_cost, qty):
        if unit_cost > unit_price:
            loss = (unit_cost - unit_price) * qty
            return bool(self.confirm('亏损提示', f'此单预计亏损 ¥{loss:.2f}，确认保存？'))
        return True

    def open_add_form(self):
        customers = db.get_all_customers(include_disabled=False)
        products = db.get_all_products()
        if customers.empty or products.empty:
            self.notify('提示', '请先添加客户和货品')
            return
        self.open_panel('记一笔 · 新增消费记录', self._order_fields(), None, self.save_new_order)

    def save_new_order(self, vals):
        cid = vals.get('id')
        pcode = vals.get('消费商品编号')
        qty = int(vals.get('消费商品个数') or 0)
        if not cid or not pcode:
            self.notify('提示', '请先选择客户与货品')
            return False
        if qty < 1:
            self.notify('提示', '数量至少为 1')
            return False
        cache = self._product_cache()
        if pcode not in cache:
            self.notify('提示', f'货品不存在：{pcode}')
            return False
        up = cache[pcode]['price']
        uc = cache[pcode]['cost']
        stock = cache[pcode]['stock']
        if qty > stock:
            self.notify('提示', f'库存不足：该货品当前仅剩 {stock} 件')
            return False
        if not self._confirm_loss(up, uc, qty):
            return False
        try:
            seq = db.get_next_seq()
            db.add_order(cid, pcode, qty, seq, vals.get('消费时间') or None,
                         vals.get('备注') or None)
            self.refresh()
            self.notify('成功', f'消费记录已添加，序号: {seq}')
            return True
        except Exception as e:
            show_error(self, '添加失败', e)
            return False

    def open_edit_form(self):
        seq = self.state.selected_order_seq
        if not seq:
            self.notify('提示', '请先选择一条流水')
            return
        row = self._row_by_seq(seq)
        if row is None:
            self.notify('提示', '未找到该流水')
            return
        data = {
            'id': str(row['客户ID']),
            '消费商品编号': str(row['商品编号']),
            '消费商品个数': int(row['数量'] or 0),
            '消费时间': str(row['消费时间']) if row['消费时间'] else None,
            '备注': '',
        }
        self.open_panel('编辑消费记录',
                        self._order_fields(keep_customer_id=str(row['客户ID'])), data,
                        lambda vals: self.save_edit_order(seq, row, vals))

    def _row_by_seq(self, seq):
        m = self._rows[self._rows['序号'].astype(str) == str(seq)]
        if m.empty:
            od = data_api.orders_detail()
            m = od[od['序号'].astype(str) == str(seq)]
        return None if m.empty else m.iloc[0]

    def save_edit_order(self, seq, orig_row, vals):
        cid = vals.get('id')
        pcode = vals.get('消费商品编号')
        qty = int(vals.get('消费商品个数') or 0)
        if not cid or not pcode:
            self.notify('提示', '请先选择客户与货品')
            return False
        if qty < 1:
            self.notify('提示', '数量至少为 1')
            return False
        orig_pid = str(orig_row['商品编号'])
        orig_qty = int(orig_row['数量'] or 0)
        cache = self._product_cache()
        if pcode not in cache:
            self.notify('提示', f'货品不存在：{pcode}')
            return False
        # 同货品：库存上限要算上本单已占的数量；换货品：按当前价/成本
        if pcode == orig_pid:
            if qty - orig_qty > cache[pcode]['stock']:
                self.notify('提示', f"库存不足：该货品当前仅剩 {cache[pcode]['stock']} 件")
                return False
            up = float(orig_row['成交单价'] or 0)
            uc = float(orig_row['成本小计'] or 0) / orig_qty if orig_qty else 0.0
        else:
            if qty > cache[pcode]['stock']:
                self.notify('提示', f"库存不足：该货品当前仅剩 {cache[pcode]['stock']} 件")
                return False
            up = cache[pcode]['price']
            uc = cache[pcode]['cost']
        if not self._confirm_loss(up, uc, qty):
            return False
        try:
            db.update_order(str(orig_row['客户ID']), str(seq), pcode, qty,
                            vals.get('消费时间') or None, vals.get('备注') or None,
                            new_customer_id=cid)
            self.refresh()
            self.notify('成功', '消费记录已更新')
            return True
        except Exception as e:
            show_error(self, '更新失败', e)
            return False

    def delete_order(self, seq=None, confirm=None):
        seq = str(seq if seq is not None else self.state.selected_order_seq or '')
        if not seq:
            self.notify('提示', '请先选择一条流水')
            return False
        confirm = confirm or self.confirm
        row = self._row_by_seq(seq)
        if row is None:
            self.notify('提示', '未找到该流水')
            return False
        if not confirm('确认删除', f'确定要删除序号为 [{seq}] 的消费记录吗？'):
            return False
        try:
            db.delete_order(str(row['客户ID']), seq)
            if self.state.selected_order_seq == seq:
                self.state.selected_order_seq = None
            self.refresh()
            self.notify('成功', '消费记录已删除，库存已回补')
            return True
        except Exception as e:
            show_error(self, '删除失败', e)
            return False
