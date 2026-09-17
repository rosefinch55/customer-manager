# -*- coding: utf-8 -*-
"""CustomerPage：客户页 —— 左列表（筛选 chips + 表格）+ 右详情（含成交历史）。"""
import pandas as pd
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QHeaderView, QAbstractItemView, QSizePolicy
)
from PyQt6.QtCore import Qt

import database as db
from utils import show_error
from ui_v2 import theme
from ui_v2 import data_api
from ui_v2.pages.base import BasePage
from ui_v2.components.card import Card
from ui_v2.components.chip_bar import ChipBar
from ui_v2.components.detail_panel import DetailPanel
from ui_v2.columns import fit_width, fill_viewport, widget_width
from ui_v2.components.section import (
    fmt_money, MiniBar, TagLabel, repolish, clean_text, ElidedLabel,
)

CUSTOMER_FIELDS = [
    ('昵称', 'text', '昵称'),
    ('性别', 'bool', '性别'),
    ('出生时间', 'date', '出生时间'),
    ('备注', 'textarea', '备注'),
]


def _cust_tag(row, index):
    share = float(row.get('占比', 0) or 0)
    days = row.get('距今天数')
    days = None if days is None or (isinstance(days, float) and days != days) else int(days)
    if index == 0 and share > 50:
        return '核心', 'core'
    if days is not None and days > 300:
        return '沉睡', 'cold'
    if days is not None and days < 30:
        return '活跃', 'new'
    if int(row.get('单数', 0) or 0) == 0:
        return '未成交', 'cold'
    return None


class CustomerPage(BasePage):
    PAGE_KEY = 'customers'

    def __init__(self, state, app_window=None, parent=None):
        super().__init__(state, app_window, parent)
        self._rows = pd.DataFrame()
        self._row_ids = []
        self._build()
        self._connect_state(search=True, months=True)
        self.refresh()

    # ------------------------------------------------------------------
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        duo = QHBoxLayout()
        duo.setSpacing(16)

        left = Card('客户档案', '', variant='cardTight')
        left.setObjectName('card_customer_list')
        self.left_card = left
        self.add_btn = QPushButton('＋ 新增客户')
        self.add_btn.setProperty('class', 'btn_primary')
        self.add_btn.clicked.connect(self.open_add_form)
        left.add_header_widget(self.add_btn)

        self.chips = ChipBar('customers')
        self.chips.changed.connect(self.apply_filter)
        left.add(self.chips)

        self.table = QTableWidget()
        self.table.setObjectName('table_customers')
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(['编号', '昵称', '单数', '累计消费', '占比', '最近成交'])
        self.table.verticalHeader().setDefaultSectionSize(40)
        hdr = self.table.horizontalHeader()
        # 昵称是唯一弹性列，其余固定。固定列合计必须给昵称留够位置：原先
        # 80+56+92+120+88=436 在 506px 可视宽里只给昵称剩 70px（单元格实宽 46px），
        # 14 行里 13 行名字被**硬切**（「Alicia」→「Sh」）。
        # 列宽一律运行时量（_fill_table 末尾调 _fit_columns），这里只定模式 + 兜底宽度。
        # 昵称列（c1）原为 Stretch：余量被它独占，其它列挤在左侧，而长昵称在窄窗口下
        # 仍被 ElidedLabel 截断（'Sher...'）。统一改 Fixed，由量测决定、余量按比例铺满。
        for c in range(6):
            hdr.setSectionResizeMode(c, QHeaderView.ResizeMode.Fixed)
        for c, w in ((0, 84), (1, 180), (2, 56), (3, 88), (4, 84), (5, 92)):
            self.table.setColumnWidth(c, w)
        self.table.cellClicked.connect(self._on_cell_clicked)
        left.add(self.table, 1)

        self.empty = QLabel('没有匹配的客户')
        self.empty.setObjectName('empty_customers')
        self.empty.setProperty('class', 'emptyHint')
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left.add(self.empty)

        duo.addWidget(left, 150)

        # 最小宽 300（默认 320）：给左列表多让 20px；详情排版在 300 下已验证无挤压
        self.detail = DetailPanel('customer', min_width=300)
        self.edit_btn = QPushButton('编辑')
        self.edit_btn.setProperty('class', 'btn_outline')
        self.edit_btn.clicked.connect(self.open_edit_form)
        # 停用（软删除）：中性 outline（Q5）——可恢复动作不用 danger 红；流水永久保留
        self.disable_btn = QPushButton('停用')
        self.disable_btn.setObjectName('btn_disable_customer')
        self.disable_btn.setProperty('class', 'btn_outline')
        self.disable_btn.clicked.connect(lambda: self.disable_customer())
        # 恢复：仅当选中客户为「已停用」才可见
        self.enable_btn = QPushButton('恢复')
        self.enable_btn.setObjectName('btn_enable_customer')
        self.enable_btn.setProperty('class', 'btn_primary')
        self.enable_btn.clicked.connect(lambda: self.enable_customer())
        self.enable_btn.setVisible(False)
        # Q9：不再提供任何「真删」入口，只留停用/恢复
        self.detail.add_actions([self.edit_btn, self.disable_btn, self.enable_btn])
        duo.addWidget(self.detail, 100)

        root.addLayout(duo)

    # ------------------------------------------------------------------
    def refresh(self):
        if self.state.months and self.state.customer_filter == 'never':
            # 时间范围下「从没成交」与当前视图矛盾，自动退回「全部」
            self.state.customer_filter = 'all'

        stats = data_api.customer_stats(self.state.months)
        counts = data_api.customer_chip_counts(stats, self.state.months)
        chips = [('all', f"全部 {counts['all']}"),
                 ('core', f"核心 {counts['core']}"),
                 ('active', f"近 30 天活跃 {counts['active']}"),
                 ('sleep', f"沉睡 {counts['sleep']}")]
        if not self.state.months:
            chips.append(('never', f"从没成交 {counts.get('never', 0)}"))
        # 「已停用」chip 始终显示（Q6）：位置稳定、本身就是信息；停用的客户从这里找回
        chips.append(('disabled', f"已停用 {counts.get('disabled', 0)}"))
        self.chips.set_current(self.state.customer_filter)
        self.chips.set_chips(chips)

        rows = data_api.customer_rows(stats, self.state.months,
                                      self.state.search, self.state.customer_filter,
                                      show_disabled=self.state.show_disabled_customers)
        self._rows = rows
        self._fill_table(rows)

        # 副标题口径（Rule 1）：客户计数看当前客户，不含停用；停用数在提示里单独说明
        enabled_stats = stats[~(stats['已停用'] == 1)] if not stats.empty else stats
        with_deals = int((enabled_stats['单数'] > 0).sum()) if not enabled_stats.empty else 0
        disabled_n = counts.get('disabled', 0)
        if self.state.months:
            self.left_card.set_subtitle(
                f"近 {self.state.months} 个月内有成交的 {with_deals} 位"
                f"（共 {len(enabled_stats)} 位，另有 {disabled_n} 位已停用）"
                f"· 点任意一行看成交历史")
        else:
            self.left_card.set_subtitle(
                f"{with_deals} 位有成交 · 另有 {disabled_n} 位已停用 · 点任意一行看成交历史")

        self.empty.setVisible(rows.empty)

        ids = rows['客户ID'].astype(str).tolist()
        if self.state.selected_customer_id not in ids:
            self.state.selected_customer_id = ids[0] if ids else None
        self._render_detail()
        self._highlight_selected()

    def _fill_table(self, rows):
        self._refit_rounds = 0
        self.table.setRowCount(0)
        self.table.setRowCount(len(rows))
        self._row_ids = []
        for i, (_, r) in enumerate(rows.iterrows()):
            cid = str(r['客户ID'])
            self._row_ids.append(cid)
            id_item = QTableWidgetItem(cid)
            id_item.setForeground(Qt.GlobalColor.gray)
            self.table.setItem(i, 0, id_item)

            name_w = QWidget()
            nl = QHBoxLayout(name_w)
            nl.setContentsMargins(12, 0, 8, 0)
            nl.setSpacing(6)
            # ElidedLabel 而非 QLabel：单元格里的自绘控件不会自动省略，窄了就把名字硬切
            name_lbl = ElidedLabel(clean_text(r['昵称']))
            if int(r.get('已停用', 0) or 0) == 1:
                name_lbl.setStyleSheet(f'color:{theme.MUTED};')
            nl.addWidget(name_lbl)
            tag = _cust_tag(r, i)
            if tag:
                tag_lbl = TagLabel(tag[0], tag[1])
                # 标签占的宽度是固定的，空间不够时只让名字（ElidedLabel）缩，标签不许被压变形
                tag_lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
                nl.addWidget(tag_lbl)
            nl.addStretch()
            name_w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self.table.setCellWidget(i, 1, name_w)

            orders_item = QTableWidgetItem(str(int(r['单数'])))
            orders_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 2, orders_item)

            amount = float(r['累计消费'] or 0)
            amt_item = QTableWidgetItem(fmt_money(amount) if amount else '—')
            amt_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 3, amt_item)

            share = float(r['占比'] or 0)
            share_w = QWidget()
            sl = QVBoxLayout(share_w)
            sl.setContentsMargins(10, 4, 10, 2)
            sl.setSpacing(2)
            sl.addWidget(MiniBar(share))
            pct = QLabel(f'{share:.1f}%')
            pct.setStyleSheet(f'font-size:11.5px; color:{theme.MUTED};')
            sl.addWidget(pct)
            share_w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self.table.setCellWidget(i, 4, share_w)

            days = r['距今天数']
            days_txt = '—' if days is None or (isinstance(days, float) and days != days) else f'{int(days)} 天前'
            days_item = QTableWidgetItem(days_txt)
            days_item.setForeground(Qt.GlobalColor.gray)
            days_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 5, days_item)
        self._fit_columns()

    def _fit_columns(self):
        """按当前字体 + 当前数据重算列宽，再把余量铺满可视宽。

        教训：这里原本是手调死的 84/50/76/76/82，全部按「左右 padding 24px」推的。
        现在宽度判据见 ``ui_v2.columns``：扣除量从 QSS 解析、宽度用 elidedText 闭环
        回验；昵称列（c1）是 cellWidget，走 ``widget_width`` 量控件自身 sizeHint。
        """
        try:
            self.table.ensurePolished()
        except RuntimeError:
            return
        rows = self._rows
        t = self.table
        if rows is None or rows.empty:
            ids, names, cnts, amts, days = ['000000'], ['昵称'], ['0'], ['¥0'], ['—']
        else:
            ids = [str(v) for v in rows['客户ID']]
            names = [clean_text(v) for v in rows['昵称']]
            cnts = [str(int(v or 0)) for v in rows['单数']]
            amts = [fmt_money(float(v)) if v else '—' for v in rows['累计消费']]
            days = []
            for v in rows['距今天数']:
                days.append('—' if v is None or (isinstance(v, float) and v != v)
                            else f'{int(v)} 天前')
        pref, mins = {}, {}
        for c, hdr, samples, cap in (
            (0, '编号', ids, 200),
            (2, '单数', cnts, 140),
            (3, '累计消费', amts, 200),
            (5, '最近成交', days, 180),
        ):
            pref[c] = fit_width(t, hdr, samples, extra=2, cap=cap)
            mins[c] = fit_width(t, hdr, samples, extra=0, cap=cap)

        # 昵称列是 cellWidget（ElidedLabel + 行内标签），不走 delegate：
        # 直接量控件 sizeHint —— ElidedLabel 的 sizeHint 就是完整文本宽，
        # 所以这样量出来的宽能保证名字不被省略。
        ws = widget_width(t, 1, extra=8, minimum=120, cap=460)
        pref[1] = ws if ws else 160
        mins[1] = max(120, pref[1] - 8) if ws else 120

        pref[4] = 84      # 占比列：MiniBar + 百分比（含 10px 内边距），固定给 84
        mins[4] = 84

        fill_viewport(t, pref,
                      weights={1: 3, 0: 1, 3: 1, 5: 1, 2: 1, 4: 1},
                      shrink_order=[1, 0, 3, 5], min_widths=mins, floor=80)
        for c, w in pref.items():
            t.setColumnWidth(c, int(w))
        # cellWidget 的 sizeHint 要等 Qt polish + 布局一次后才准，补一轮延迟重算
        if getattr(self, '_refit_rounds', 0) < 1:
            self._refit_rounds = getattr(self, '_refit_rounds', 0) + 1
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(0, self._fit_columns)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        try:
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(0, self._fit_columns)
        except RuntimeError:
            pass

    def _highlight_selected(self):
        if self.state.selected_customer_id in self._row_ids:
            self.table.selectRow(self._row_ids.index(self.state.selected_customer_id))
        else:
            self.table.clearSelection()

    def _on_cell_clicked(self, row, _col):
        if 0 <= row < len(self._row_ids):
            # 点左侧列表换客户时，右侧若正开着编辑表单则自动收起（避免改错对象）
            self.close_panel()
            self.select_customer(self._row_ids[row])

    # ------------------------------------------------------------------
    def _render_detail(self):
        cid = self.state.selected_customer_id
        if not cid:
            self.detail.clear()
            return
        match = self._rows[self._rows['客户ID'].astype(str) == str(cid)]
        if match.empty:
            # 选中项不在当前筛选内，回退用全量统计里找
            allstats = data_api.customer_stats(self.state.months)
            match = allstats[allstats['客户ID'].astype(str) == str(cid)]
        if match.empty:
            self.detail.clear()
            return
        row = match.iloc[0].to_dict()
        orders = self._customer_orders(str(cid))
        self.detail.render_customer(row, orders)

    def _customer_orders(self, cid):
        od = data_api.orders_detail(customer_id=cid)
        result = []
        if od.empty:
            return result
        for _, o in od.iterrows():
            result.append({
                'date': str(o['消费时间'] or '—')[:7],
                'name': str(o['商品名'] or ''),
                'amount_text': fmt_money(o['小计']),
                'loss': float(o['毛利'] or 0) < 0,
            })
        return result

    # ------------------------------------------------------------------
    # 可编程接口
    # ------------------------------------------------------------------
    def apply_filter(self, key):
        self.state.customer_filter = key
        self.refresh()

    def select_customer(self, cid):
        self.state.selected_customer_id = str(cid)
        self._render_detail()
        self._highlight_selected()

    def row_count(self):
        return self.table.rowCount()

    def current_filter(self):
        return self.state.customer_filter

    def selected_id(self):
        return self.state.selected_customer_id

    def visible_ids(self):
        return list(self._row_ids)

    def current_detail(self):
        return self.detail.current()

    # ------------------------------------------------------------------
    # 增删改
    # ------------------------------------------------------------------
    def open_add_form(self):
        self.open_panel('新增客户', CUSTOMER_FIELDS, None, self.save_new_customer)

    def open_edit_form(self):
        d = self.detail.current()
        if not d:
            self.notify('提示', '请先选择一位客户')
            return
        data = {
            '昵称': d.get('昵称', ''),
            '性别': int(d.get('性别', 1) or 0),
            '出生时间': None,
            '备注': d.get('备注', ''),
        }
        self.open_panel('编辑客户', CUSTOMER_FIELDS, data,
                        lambda vals: self.save_edit_customer(str(d['客户ID']), vals))

    def save_new_customer(self, vals):
        name = (vals.get('昵称') or '').strip()
        if not name:
            self.notify('提示', '昵称不能为空')
            return False
        gender = 1 if vals.get('性别') == '男' else 0
        birth = vals.get('出生时间') or None
        note = vals.get('备注') or None
        try:
            new_id = db.get_next_id('客户表')
            db.add_customer(new_id, name, gender, birth, note)
            self.refresh()
            self.notify('成功', f'客户已添加，ID: {new_id}')
            return True
        except Exception as e:
            show_error(self, '添加失败', e)
            return False

    def save_edit_customer(self, cid, vals):
        name = (vals.get('昵称') or '').strip()
        if not name:
            self.notify('提示', '昵称不能为空')
            return False
        gender = 1 if vals.get('性别') == '男' else 0
        birth = vals.get('出生时间') or None
        note = vals.get('备注') or None
        try:
            db.update_customer(str(cid), name, gender, birth, note)
            self.refresh()
            self.notify('成功', '客户已更新')
            return True
        except Exception as e:
            show_error(self, '更新失败', e)
            return False

    def disable_customer(self, cid=None, confirm=None):
        """停用客户（软删除）：流水全部保留，可随时从「已停用」恢复。"""
        cid = str(cid if cid is not None else self.state.selected_customer_id or '')
        if not cid:
            self.notify('提示', '请先选择一位客户')
            return False
        confirm = confirm or self.confirm
        allstats = data_api.customer_stats(0)
        m = allstats[allstats['客户ID'].astype(str) == cid]
        name = str(m.iloc[0]['昵称']) if not m.empty else cid
        cnt = db.get_customer_order_count(cid)
        msg = (f'停用后该客户从列表消失，但其 {cnt} 条成交流水全部保留，'
               f'可在「已停用」里恢复。\n\n确定停用 [{name}] 吗？')
        if not confirm('确认停用', msg):
            return False
        try:
            db.disable_customer(cid)
            self.refresh()
            self.notify('成功', '客户已停用，流水已保留')
            return True
        except Exception as e:
            show_error(self, '停用失败', e)
            return False

    def enable_customer(self, cid=None, confirm=None):
        """恢复已停用客户：回到默认视图。"""
        cid = str(cid if cid is not None else self.state.selected_customer_id or '')
        if not cid:
            self.notify('提示', '请先选择一位客户')
            return False
        try:
            db.enable_customer(cid)
            self.refresh()
            self.notify('成功', '客户已恢复')
            return True
        except Exception as e:
            show_error(self, '恢复失败', e)
            return False

    def set_show_disabled(self, flag):
        """让「全部/各筛」视图是否包含停用客户。"""
        self.state.show_disabled_customers = bool(flag)
        self.refresh()

    def show_disabled(self):
        return bool(self.state.show_disabled_customers)

    def disabled_ids(self):
        """当前所有已停用客户的 id 列表。"""
        stats = data_api.customer_stats(0)
        if stats.empty:
            return []
        m = stats[stats['已停用'] == 1]
        return m['客户ID'].astype(str).tolist()
