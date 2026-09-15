# -*- coding: utf-8 -*-
"""ProductPage：货品页 —— 左列表（筛选 chips + 表格）+ 右货品档案（含成交记录）。

成本 0 = 没有成本（自有货/赠品/鉴定），不打任何警告，只在详情里显示「无成本」并把单件毛利按全额算。
"""
import pandas as pd
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QHeaderView, QAbstractItemView
)
from PyQt6.QtCore import Qt

import database as db
import image_store
from utils import show_error
from ui_v2 import theme
from ui_v2 import data_api
from ui_v2.pages.base import BasePage
from ui_v2.components.card import Card
from ui_v2.components.chip_bar import ChipBar
from ui_v2.components.detail_panel import DetailPanel
from ui_v2.components.section import fmt_money, fmt_gram, TagLabel, clean_text

PRODUCT_FIELDS = [
    ('商品名', 'text', '商品名'),
    ('价格', 'float', '售价(元)'),
    ('成本每件', 'float', '成本(元)'),
    ('库存', 'int', '库存数量'),
    ('置办时间', 'date', '置办时间'),
    ('玉种', 'text', '玉种'),
    ('产地', 'text', '产地'),
    ('克重', 'float', '克重(g)'),
    ('备注', 'textarea', '备注'),
]


class ProductPage(BasePage):
    PAGE_KEY = 'products'

    def __init__(self, state, app_window=None, parent=None):
        super().__init__(state, app_window, parent)
        self._rows = pd.DataFrame()
        self._row_ids = []
        self._build()
        self._connect_state(search=True)
        self.refresh()

    # ------------------------------------------------------------------
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        duo = QHBoxLayout()
        duo.setSpacing(16)

        left = Card('货品档案', '', variant='cardTight')
        left.setObjectName('card_product_list')
        self.left_card = left
        self.add_btn = QPushButton('＋ 新增货品')
        self.add_btn.setProperty('class', 'btn_primary')
        self.add_btn.clicked.connect(self.open_add_form)
        left.add_header_widget(self.add_btn)

        self.chips = ChipBar('products')
        self.chips.changed.connect(self.apply_filter)
        left.add(self.chips)

        self.table = QTableWidget()
        self.table.setObjectName('table_products')
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setColumnCount(7)
        # 商品名放第一列且弹性拉伸（历史教训：它曾是 Stretch 但排在 6 个固定列后面，
        # 在 1152 宽窗口下被挤到 ~30px，名字等于看不见）。编号退居第二列压到 56px。
        self.table.setHorizontalHeaderLabels(['商品名', '编号', '玉种', '产地', '克重', '售价', '状态'])
        self.table.verticalHeader().setDefaultSectionSize(40)
        hdr = self.table.horizontalHeader()
        # 玉种/产地按**内容自适应**（固定像素会把「金丝玉」挤成「金丝…」）；
        # 编号/克重/售价/状态按 13px 微软雅黑实测「表头 vs 内容最宽」+ 单元格 padding 24
        # 定死：编号 '000001' 42+24=66 · 克重 表头 26+24=50→56 · 售价 '¥9,999' 40+24=64→68
        # · 状态 '在库 15' 44+24=68→74。剩下的全给商品名（实测 129px；11 字超长名
        # 「和田玉白玉修型磨光籽料」需 167px，只能省略号 + 悬停 tooltip，全名在详情面板）。
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)  # 玉种
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # 产地
        for c in (1, 4, 5, 6):
            hdr.setSectionResizeMode(c, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 66)
        self.table.setColumnWidth(4, 56)
        self.table.setColumnWidth(5, 68)
        self.table.setColumnWidth(6, 74)
        self.table.cellClicked.connect(self._on_cell_clicked)
        left.add(self.table, 1)

        self.empty = QLabel('没有匹配的货品')
        self.empty.setObjectName('empty_products')
        self.empty.setProperty('class', 'emptyHint')
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left.add(self.empty)

        # 表格列多（7 列），左卡要比重一点的份额才装得下商品名；详情面板最小宽 320 有兜底
        duo.addWidget(left, 175)

        self.detail = DetailPanel('product')
        self.img_btn = QPushButton('图片')
        self.img_btn.setProperty('class', 'btn_outline')
        self.img_btn.clicked.connect(self.open_images)
        self.edit_btn = QPushButton('编辑')
        self.edit_btn.setProperty('class', 'btn_outline')
        self.edit_btn.clicked.connect(self.open_edit_form)
        self.del_btn = QPushButton('删除')
        self.del_btn.setProperty('class', 'btn_danger')
        self.del_btn.clicked.connect(lambda: self.delete_product())
        self.detail.add_actions([self.img_btn, self.edit_btn, self.del_btn])
        duo.addWidget(self.detail, 100)

        root.addLayout(duo)

    # ------------------------------------------------------------------
    def refresh(self):
        ps = data_api.product_stats()
        counts = data_api.product_chip_counts(ps)
        chips = [('all', f"全部 {counts['all']}"),
                 ('stock', f"在库 {counts['stock']}"),
                 ('sold', f"已售 {counts['sold']}"),
                 ('nojade', f"未标玉种 {counts['nojade']}"),
                 ('noorigin', f"未标产地 {counts['noorigin']}")]
        self.chips.set_current(self.state.product_filter)
        self.chips.set_chips(chips)

        rows = data_api.product_rows(ps, self.state.search, self.state.product_filter)
        self._rows = rows
        self._fill_table(rows)

        self.left_card.set_subtitle(f'{len(rows)} / {counts["all"]} 件 · 点任意一行看货品档案')
        self.empty.setVisible(rows.empty)
        ids = rows['编号'].astype(str).tolist()
        if self.state.selected_product_id not in ids:
            self.state.selected_product_id = ids[0] if ids else None
        self._render_detail()
        self._highlight_selected()

    def _fill_table(self, rows):
        self.table.setRowCount(0)
        self.table.setRowCount(len(rows))
        self._row_ids = []
        for i, (_, r) in enumerate(rows.iterrows()):
            pid = str(r['编号'])
            self._row_ids.append(pid)
            name = clean_text(r['商品名'])
            name_item = QTableWidgetItem(name)
            # 超长名在表格里省略号截断，悬停可看全名（详情面板始终显示全名）
            name_item.setToolTip(name)
            self.table.setItem(i, 0, name_item)
            id_item = QTableWidgetItem(pid)
            id_item.setForeground(Qt.GlobalColor.gray)
            self.table.setItem(i, 1, id_item)

            jade = clean_text(r['玉种']).strip()
            origin = clean_text(r['产地']).strip()
            self.table.setItem(i, 2, QTableWidgetItem(jade if jade else '—'))
            self.table.setItem(i, 3, QTableWidgetItem(origin if origin else '—'))

            gram_item = QTableWidgetItem(fmt_gram(r['克重']))
            gram_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 4, gram_item)

            price_item = QTableWidgetItem(fmt_money(r['价格']))
            price_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 5, price_item)

            stock = r['库存']
            try:
                stock_i = int(stock) if stock is not None and stock == stock else 0
            except (TypeError, ValueError):
                stock_i = 0
            status_w = QWidget()
            sl = QHBoxLayout(status_w)
            sl.setContentsMargins(4, 0, 4, 0)
            if stock_i > 0:
                sl.addWidget(TagLabel(f'在库 {stock_i}', 'stock'))
            else:
                sl.addWidget(TagLabel('已售', 'sold'))
            sl.addStretch()
            status_w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self.table.setCellWidget(i, 6, status_w)

    def _highlight_selected(self):
        if self.state.selected_product_id in self._row_ids:
            self.table.selectRow(self._row_ids.index(self.state.selected_product_id))
        else:
            self.table.clearSelection()

    def _on_cell_clicked(self, row, _col):
        if 0 <= row < len(self._row_ids):
            self.select_product(self._row_ids[row])

    # ------------------------------------------------------------------
    def _render_detail(self):
        pid = self.state.selected_product_id
        if not pid:
            self.detail.clear()
            return
        match = self._rows[self._rows['编号'].astype(str) == str(pid)]
        if match.empty:
            ps = data_api.product_stats()
            match = ps[ps['编号'].astype(str) == str(pid)]
        if match.empty:
            self.detail.clear()
            return
        row = match.iloc[0].to_dict()
        orders = self._product_orders(str(pid))
        self.detail.render_product(row, orders)

    def _product_orders(self, pid):
        od = data_api.orders_detail(product_id=pid)
        result = []
        if od.empty:
            return result
        for _, o in od.iterrows():
            qty = int(o['数量'] or 0)
            result.append({
                'date': str(o['消费时间'] or '—'),
                'name': str(o['客户昵称'] or ''),
                'amount_text': fmt_money(o['小计']),
                'loss': float(o['毛利'] or 0) < 0,
                'qty': qty,
            })
        return result

    # ------------------------------------------------------------------
    # 可编程接口
    # ------------------------------------------------------------------
    def apply_filter(self, key):
        self.state.product_filter = key
        self.refresh()

    def select_product(self, pid):
        self.state.selected_product_id = str(pid)
        self._render_detail()
        self._highlight_selected()

    def row_count(self):
        return self.table.rowCount()

    def current_filter(self):
        return self.state.product_filter

    def selected_id(self):
        return self.state.selected_product_id

    def visible_ids(self):
        return list(self._row_ids)

    def current_detail(self):
        return self.detail.current()

    # ------------------------------------------------------------------
    # 增删改 + 图片
    # ------------------------------------------------------------------
    def _images_of(self, pid):
        ps = data_api.product_stats()
        m = ps[ps['编号'].astype(str) == str(pid)]
        if m.empty:
            return []
        raw = m.iloc[0].get('图片')
        if raw is None or (isinstance(raw, float) and raw != raw):
            return []
        return [n.strip() for n in str(raw).split(',') if n.strip()]

    def open_add_form(self):
        self.open_panel('新增货品', PRODUCT_FIELDS, None, self.save_new_product)

    def open_edit_form(self):
        d = self.detail.current()
        if not d:
            self.notify('提示', '请先选择一件货品')
            return
        data = {
            '商品名': d.get('商品名', ''),
            '价格': float(d.get('价格', 0) or 0),
            '成本每件': float(d.get('成本', 0) or 0),
            '库存': int(d.get('库存', 0) or 0),
            '置办时间': d.get('置办时间') or None,
            '玉种': d.get('玉种', '') or '',
            '产地': d.get('产地', '') or '',
            '克重': float(d.get('克重', 0) or 0),
            '备注': '',
        }
        self.open_panel('编辑货品', PRODUCT_FIELDS, data,
                        lambda vals: self.save_edit_product(str(d['编号']), vals))

    def save_new_product(self, vals):
        name = (vals.get('商品名') or '').strip()
        if not name:
            self.notify('提示', '商品名不能为空')
            return False
        try:
            new_id = db.get_next_id('商品表')
            db.add_product(
                new_id, name, vals['价格'], vals['成本每件'], vals['库存'],
                vals['置办时间'] or None, vals['备注'] or None,
                jade_type=vals['玉种'] or None, origin=vals['产地'] or None,
                weight=vals['克重'] or None)
            self.refresh()
            self.notify('成功', f'货品已添加，编号: {new_id}')
            return True
        except Exception as e:
            show_error(self, '添加失败', e)
            return False

    def save_edit_product(self, pid, vals):
        name = (vals.get('商品名') or '').strip()
        if not name:
            self.notify('提示', '商品名不能为空')
            return False
        try:
            images = self._images_of(pid)
            db.update_product(
                pid, name, vals['价格'], vals['成本每件'], vals['库存'],
                vals['置办时间'] or None, vals['备注'] or None,
                jade_type=vals['玉种'] or None, origin=vals['产地'] or None,
                weight=vals['克重'] or None,
                images=','.join(images) if images else None)
            self.refresh()
            self.notify('成功', '货品已更新')
            return True
        except Exception as e:
            show_error(self, '更新失败', e)
            return False

    def delete_product(self, pid=None, confirm=None):
        pid = str(pid if pid is not None else self.state.selected_product_id or '')
        if not pid:
            self.notify('提示', '请先选择一件货品')
            return False
        confirm = confirm or self.confirm
        name = pid
        ps = data_api.product_stats()
        m = ps[ps['编号'].astype(str) == pid]
        if not m.empty:
            name = str(m.iloc[0]['商品名'])
        cnt = db.get_product_order_count(pid)
        if cnt > 0:
            msg = (f'货品 [{name}] 有 {cnt} 条消费记录。\n'
                   f'删除货品将同时删除这些消费流水，历史营业额和利润报表会随之改变，\n'
                   f'此操作不可恢复！\n\n确定要继续吗？')
        else:
            msg = f'确定要删除货品 [{name}] 吗？'
        if not confirm('确认删除', msg):
            return False
        try:
            db.delete_product(pid)
            image_store.delete_product_images(pid)
            if self.state.selected_product_id == pid:
                self.state.selected_product_id = None
            self.refresh()
            self.notify('成功', '货品已删除')
            return True
        except Exception as e:
            show_error(self, '删除失败', e)
            return False

    def attach_image(self, path, pid=None):
        """无鼠标挂载图片：直接 add_image + update_product_images，不经 QFileDialog。"""
        pid = str(pid if pid is not None else self.state.selected_product_id or '')
        if not pid:
            self.notify('提示', '请先选择一件货品')
            return False
        if not path:
            self.notify('提示', '未提供图片路径')
            return False
        try:
            name, _main_b, _thumb_b, _orig_b = image_store.add_image(pid, path)
            imgs = self._images_of(pid)
            imgs.append(name)
            db.update_product_images(pid, ','.join(imgs))
            self.refresh()
            self.notify('成功', f'已挂载图片 {name}')
            return True
        except Exception as e:
            show_error(self, '图片处理失败', e)
            return False

    def open_images(self):
        """走共享的 widgets/image_dialog.py（加 style 参数复用，不复制副本）。"""
        from widgets.image_dialog import ImageDialog
        from ui_v2.theme import V2_DIALOG_STYLE
        d = self.detail.current()
        if not d:
            self.notify('提示', '请先选择一件货品')
            return
        pid = str(d['编号'])
        imgs = ','.join(self._images_of(pid))
        dlg = ImageDialog(pid, str(d.get('商品名', '')), imgs, self, style=V2_DIALOG_STYLE)
        dlg.exec()
        self.refresh()
