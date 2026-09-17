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
from ui_v2.columns import fit_width, fill_viewport, widget_width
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
        # 列宽一律运行时量（_fill_table 末尾调 _fit_columns）：这里只定模式 + 兜底宽度。
        # 历史坑：这些宽度曾硬编码成 90/150/280/58/74/130，全是按「左右 padding 24px」
        # 推出来的；而真实扣除 ≈30px（QSS `::item padding` 之外还有 focus frame
        # margin/边框），少的这 6px 恰好让「¥1,200」(41px) 在 74px 的列里被 ElideRight
        # 吃掉尾巴 —— 判据说够、渲染说不够，就成了「开发机正常、用户机截断」。
        for c in range(6):
            hdr.setSectionResizeMode(c, QHeaderView.ResizeMode.Fixed)
        for c, w in ((0, 90), (1, 150), (2, 280), (3, 58), (4, 78), (5, 130)):
            self.table.setColumnWidth(c, w)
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
        self._refit_rounds = 0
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
        self._fit_columns()

    def _fit_columns(self):
        """按**当前字体 + 当前数据**重算列宽，再把余量铺满可视宽。

        宽度判据见 ``ui_v2.columns``：单元格扣除量由 QStyle 实测（不是猜的 24px）。
        历史教训一：硬编码像素在用户 DPI/字体下偏小 →「¥2,0…」被省略号吃掉。
        历史教训二：把余量全塞给货品列 → 该列内部右侧空 385px，同样被用户判为
        「列宽不合适」。所以余量按权重分摊到每一列，整表铺满。
        """
        try:
            self.table.ensurePolished()
        except RuntimeError:
            return
        t = self.table
        rows = self._rows
        if rows is None or rows.empty:
            seqs, names, goods, qtys, sums, dates = (['000000'], ['客户'], ['货品'],
                                                     ['0'], ['¥0'], ['2026-01-01'])
        else:
            seqs = rows['序号'].astype(str).tolist()
            names = [str(r['客户昵称'] or '') for _, r in rows.iterrows()]
            goods = [str(r['商品名'] or '') for _, r in rows.iterrows()]
            qtys = [str(int(r['数量'] or 0)) for _, r in rows.iterrows()]
            sums = [fmt_money(r['小计']) for _, r in rows.iterrows()]
            dates = [str(r['消费时间'] or '—') for _, r in rows.iterrows()]
        pref, mins = {}, {}
        for c, hdr, samples, cap in (
            (0, '序号', seqs, 160),
            (3, '数量', qtys, 120),
            (4, '小计', sums, 160),
            (5, '成交时间', dates, 220),
        ):
            pref[c] = fit_width(t, hdr, samples, extra=2, cap=cap)
            mins[c] = fit_width(t, hdr, samples, extra=0, cap=cap)

        # 客户 / 货品列是 cellWidget（名字 + 行内小标签），不走 delegate，
        # 直接量控件 sizeHint（ElidedLabel 的 sizeHint = 完整文本宽）。
        for c, mn, cap in ((1, 110, 300), (2, 180, 400)):
            ws = widget_width(t, c, extra=8, minimum=mn, cap=cap)
            if ws is None:
                ws = mn
                mins[c] = mn
            else:
                mins[c] = max(mn, ws - 8)
            pref[c] = ws

        fill_viewport(t, pref,
                      weights={2: 3, 1: 2, 5: 2, 0: 1, 3: 1, 4: 1},
                      shrink_order=[2, 1, 5, 0], min_widths=mins, floor=96)
        for c, w in pref.items():
            t.setColumnWidth(c, int(w))
        # cellWidget 的 sizeHint 要等 Qt polish + 布局一次后才准，补一轮延迟重算
        if getattr(self, '_refit_rounds', 0) < 1:
            self._refit_rounds = getattr(self, '_refit_rounds', 0) + 1
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(0, self._fit_columns)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # 窗口尺寸变化后可视宽变了：异步重算一次，超宽时收缩货品/客户列避免横向滚动
        try:
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(0, self._fit_columns)
        except RuntimeError:
            pass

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
