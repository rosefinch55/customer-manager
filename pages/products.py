# -*- coding: utf-8 -*-
"""ProductPage：商品管理页"""
import os

import pandas as pd
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QLineEdit, QMessageBox, QFrame, QAbstractItemView, QScrollArea
)
from PyQt6.QtCore import Qt, QSize, QTimer
from PyQt6.QtGui import QColor, QIcon, QPixmap
import database as db
import image_store
from utils import safe_str, setup_row_numbers, make_number_item, make_int_item, show_error
from theme import PAGE_COLORS
from widgets.banner import PageBanner
from widgets.cards import make_data_card
from widgets.image_dialog import ImageDialog

# 商品表格列顺序（下标是 get_selected_row 硬取的位置，改动必须同步）
#   0 图片  1 编号  2 商品名  3 售价  4 成本  5 库存  6 置办时间  7 玉种  8 产地  9 克重  10 备注
PRODUCT_COLUMNS = ['图片', '消费商品编号', '商品名', '价格', '成本每件',
                   '库存', '置办时间', '玉种', '产地', '克重', '备注']
PRODUCT_LABELS = ['图', '编号', '商品名', '售价(元)', '成本(元)',
                  '库存', '置办时间', '玉种', '产地', '克重(g)', '备注']


class ProductPage(QWidget):
    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window
        self.current_data = None
        # 缩略图缓存：(商品编号, 文件名) -> QPixmap 或 None（加载失败），避免重复读盘
        self._thumb_cache = {}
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
        self.search_box.setPlaceholderText('🔍 搜索商品名/编号/备注/玉种/产地...')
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

        btn_images = QPushButton('🖼️ 图片')
        btn_images.setProperty('class', 'btn_outline')
        btn_images.clicked.connect(self.manage_images)

        btn_refresh = QPushButton('🔄 刷新')
        btn_refresh.setProperty('class', 'btn_outline')
        btn_refresh.clicked.connect(self.load_data)

        self.table = QTableWidget()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.setIconSize(QSize(44, 44))
        self.table.verticalHeader().setDefaultSectionSize(52)
        setup_row_numbers(self.table)
        # 缩略图只按需加载视口内的行，避免一次性读全部图片把页面拖卡
        self.table.verticalScrollBar().valueChanged.connect(self._refresh_visible_thumbnails)

        card = make_data_card(self.table, self.search_box, [btn_add, btn_edit, btn_delete, btn_images, btn_refresh])
        layout.addWidget(card, 1)

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

    def load_data(self):
        try:
            self.current_data = db.get_all_products()
        except Exception as e:
            show_error(self, '数据加载失败', e)
            # 置成列结构正确的空表：后续搜索等路径都安全，页面不会因 None 崩溃
            self.current_data = pd.DataFrame(columns=PRODUCT_COLUMNS)
        self.update_table(self.current_data)

    def update_table(self, df):
        self.table.setSortingEnabled(False)
        self.table.clear()
        if df.empty:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.table.setSortingEnabled(True)
            return

        columns = PRODUCT_COLUMNS
        labels = PRODUCT_LABELS
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(labels)
        self.table.setRowCount(len(df))

        for i, (_, row) in enumerate(df.iterrows()):
            # 图片列先放占位格，真正的缩略图由 _refresh_visible_thumbnails 按需填充；
            # UserRole 存文件名列表（逗号分隔，第一个是主图），供选中行与编辑时取回
            images = safe_str(row.get('图片'))
            img_item = QTableWidgetItem('')
            img_item.setData(Qt.ItemDataRole.UserRole, images)
            img_item.setData(Qt.ItemDataRole.UserRole + 1, False)  # 是否已处理过缩略图
            self.table.setItem(i, 0, img_item)

            self.table.setItem(i, 1, QTableWidgetItem(safe_str(row['消费商品编号'])))
            self.table.setItem(i, 2, QTableWidgetItem(safe_str(row['商品名'])))

            price_val = float(row['价格']) if row['价格'] else 0
            cost_val = float(row['成本每件']) if row['成本每件'] else 0

            price_item = make_number_item(price_val)
            price_item.setForeground(QColor('#2d2d2b'))
            self.table.setItem(i, 3, price_item)

            cost_item = make_number_item(cost_val)
            cost_item.setForeground(QColor('#787671'))
            self.table.setItem(i, 4, cost_item)

            stock_val = int(row['库存']) if row['库存'] is not None else 0
            stock_item = make_int_item(stock_val)
            stock_item.setData(Qt.ItemDataRole.UserRole, stock_val)
            self.table.setItem(i, 5, stock_item)

            pdate = safe_str(row['置办时间'])
            self.table.setItem(i, 6, QTableWidgetItem(pdate))
            self.table.setItem(i, 7, QTableWidgetItem(safe_str(row.get('玉种'))))
            self.table.setItem(i, 8, QTableWidgetItem(safe_str(row.get('产地'))))

            weight_val = row.get('克重')
            try:
                weight_val = float(weight_val) if weight_val is not None and weight_val != '' else 0
            except (TypeError, ValueError):
                weight_val = 0
            self.table.setItem(i, 9, make_number_item(weight_val))

            note = safe_str(row['备注'])
            self.table.setItem(i, 10, QTableWidgetItem(note))

        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(0, 56)
        if self.table.columnWidth(1) < 60:
            self.table.setColumnWidth(1, 60)
        # 立即填一屏，并延到事件循环之后再补一次（此时视口几何才最终确定）
        self._refresh_visible_thumbnails()
        QTimer.singleShot(0, self._refresh_visible_thumbnails)

    def _visible_row_range(self):
        """返回当前视口内可见的 (首行, 末行)，空表返回 None。"""
        if self.table.rowCount() == 0:
            return None
        rect = self.table.viewport().rect()
        top = self.table.rowAt(rect.top())
        bottom = self.table.rowAt(rect.bottom())
        if top < 0:
            top = 0
        if bottom < 0:
            bottom = self.table.rowCount() - 1
        return top, bottom

    def _refresh_visible_thumbnails(self):
        """只加载视口内的缩略图；滚动时由 valueChanged 触发补齐。"""
        rng = self._visible_row_range()
        if rng is None:
            return
        for r in range(rng[0], rng[1] + 1):
            self._ensure_thumb(r)

    def _ensure_thumb(self, row_idx):
        item = self.table.item(row_idx, 0)
        if item is None or item.data(Qt.ItemDataRole.UserRole + 1):
            return
        code_item = self.table.item(row_idx, 1)
        code = code_item.text() if code_item else ''
        images = item.data(Qt.ItemDataRole.UserRole) or ''
        first = images.split(',')[0].strip() if images else ''
        pix = self._get_thumb(code, first)
        if pix is not None and not pix.isNull():
            item.setIcon(QIcon(pix))
        # 加载失败也标记为已处理：静默降级为空白格，不反复重试、不让整页崩
        item.setData(Qt.ItemDataRole.UserRole + 1, True)

    def _get_thumb(self, code, name):
        """读取缩略图并缓存；文件缺失/损坏时返回 None（调用方降级处理）。"""
        if not code or not name:
            return None
        key = (code, name)
        if key in self._thumb_cache:
            return self._thumb_cache[key]
        pix = None
        try:
            path = image_store.thumb_path(code, name)
            if os.path.exists(path):
                pm = QPixmap(path)
                if not pm.isNull():
                    pix = pm.scaled(self.table.iconSize(),
                                    Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation)
        except Exception:
            pix = None
        self._thumb_cache[key] = pix
        return pix

    def filter_data(self):
        if self.current_data is None:
            return
        keyword = self.search_box.text().strip()
        if not keyword:
            self.update_table(self.current_data)
            return
        df = self.current_data
        mask = (
            df['商品名'].astype(str).str.contains(keyword, na=False)
            | df['消费商品编号'].astype(str).str.contains(keyword, na=False)
            | df['备注'].astype(str).str.contains(keyword, na=False)
            | df['玉种'].astype(str).str.contains(keyword, na=False)
            | df['产地'].astype(str).str.contains(keyword, na=False)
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

        def cell_data(col, default=0):
            it = self.table.item(row_idx, col)
            return it.data(Qt.ItemDataRole.UserRole) if it else default

        img_item = self.table.item(row_idx, 0)
        return {
            '消费商品编号': cell_text(1),
            '商品名': cell_text(2),
            '价格': cell_data(3),
            '成本每件': cell_data(4),
            '库存': cell_data(5),
            '置办时间': cell_text(6),
            '玉种': cell_text(7),
            '产地': cell_text(8),
            '克重': cell_data(9),
            '备注': cell_text(10),
            '图片': img_item.data(Qt.ItemDataRole.UserRole) if img_item else '',
        }

    def _product_fields(self):
        return [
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

    def _confirm_zero_cost(self, name, cost):
        """绳子/鉴定这类无成本商品豁免；其余成本为 0 会污染毛利统计，需显式确认。"""
        if '绳' in name or '鉴定' in name:
            return True
        try:
            has_cost = bool(float(cost))
        except (TypeError, ValueError):
            has_cost = False
        if has_cost:
            return True
        reply = QMessageBox.question(
            self, '提示', '未填成本将无法统计毛利，是否继续？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        return reply == QMessageBox.StandardButton.Yes

    def add_product(self):
        if not self.main_window:
            return
        fields = self._product_fields()
        self.main_window.side_panel.open_for('新增商品', fields, on_save=self._save_new_product)

    def _save_new_product(self, vals):
        if not vals['商品名'].strip():
            QMessageBox.warning(self, '提示', '商品名不能为空')
            return False
        if not self._confirm_zero_cost(vals['商品名'].strip(), vals['成本每件']):
            return False
        try:
            new_id = db.get_next_id('商品表')
            db.add_product(
                new_id, vals['商品名'].strip(),
                vals['价格'], vals['成本每件'],
                vals['库存'], vals['置办时间'] or None,
                vals['备注'] or None,
                jade_type=vals['玉种'] or None,
                origin=vals['产地'] or None,
                weight=vals['克重'] or None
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
            '玉种': row['玉种'],
            '产地': row['产地'],
            '克重': float(row['克重']) if row['克重'] else 0,
            '备注': row['备注'],
        }
        fields = self._product_fields()
        self.main_window.side_panel.open_for(
            '编辑商品', fields, data,
            on_save=lambda vals: self._save_edit_product(row['消费商品编号'], row.get('图片', ''), vals)
        )

    def _save_edit_product(self, product_id, images, vals):
        if not vals['商品名'].strip():
            QMessageBox.warning(self, '提示', '商品名不能为空')
            return False
        if not self._confirm_zero_cost(vals['商品名'].strip(), vals['成本每件']):
            return False
        try:
            db.update_product(
                product_id, vals['商品名'].strip(),
                vals['价格'], vals['成本每件'],
                vals['库存'], vals['置办时间'] or None,
                vals['备注'] or None,
                jade_type=vals['玉种'] or None,
                origin=vals['产地'] or None,
                weight=vals['克重'] or None,
                # 图片不在这个表单里改，原样带回避免被覆盖
                images=images or None
            )
            self.load_data()
            QMessageBox.information(self, '成功', '商品已更新')
        except Exception as e:
            show_error(self, '更新失败', e)
            return False

    def manage_images(self):
        row = self.get_selected_row()
        if not row:
            return
        dlg = ImageDialog(row['消费商品编号'], row['商品名'], row.get('图片', ''), self)
        dlg.exec()
        # 图片可能增删，缩略图缓存作废后刷新列表
        self._thumb_cache.clear()
        self.load_data()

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
                image_store.delete_product_images(row['消费商品编号'])
                self._thumb_cache.clear()
                self.load_data()
                QMessageBox.information(self, '成功', '商品已删除')
            except Exception as e:
                show_error(self, '删除失败', e)


# ===================================================================
# 消费记录页
# ===================================================================
