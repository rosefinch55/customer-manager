# -*- coding: utf-8 -*-
"""OverviewPage：概览页 —— 先看人（核心客户 / 待办），再看数（月度趋势 / 玉种结构）。"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QFrame, QLabel, QGridLayout, QSizePolicy
)
from PyQt6.QtCore import Qt

from ui_v2 import theme
from ui_v2 import data_api
from ui_v2.pages.base import BasePage
from ui_v2.components.card import Card
from ui_v2.components.kpi_card import KpiCard
from ui_v2.components.todo_card import TodoCard
from ui_v2.components.trail import TrailRow
from ui_v2.components.section import (fmt_money, make_avatar, InsightBox, TagLabel,
                                      forward_wheel)
from widgets.charts import make_canvas, draw_monthly_combo, draw_jade_donut


class OverviewPage(BasePage):
    PAGE_KEY = 'overview'

    def __init__(self, state, app_window=None, parent=None):
        super().__init__(state, app_window, parent)
        self._todo_items = []
        self._build()
        self.refresh()

    # ------------------------------------------------------------------
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll = scroll        # 供 _build_*_card 里给图表画布装滚轮转发用
        container = QWidget()
        lay = QVBoxLayout(container)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(24)

        # ---- KPI 行（刻意不等宽：1 个主色大卡 + 3 个小卡）----
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(16)
        self.kpi_revenue = KpiCard('revenue', '累计营业额', '—', '', hero=True)
        self.kpi_customers = KpiCard('customers', '成交客户', '—', '')
        self.kpi_products = KpiCard('products', '货品档案', '—', '')
        self.kpi_recent = KpiCard('recent', '近两月营业额', '—', '')
        kpi_row.addWidget(self.kpi_revenue, 15)
        kpi_row.addWidget(self.kpi_customers, 10)
        kpi_row.addWidget(self.kpi_products, 10)
        kpi_row.addWidget(self.kpi_recent, 10)
        lay.addLayout(kpi_row)

        # ---- 核心客户 + 待处理 ----
        split1 = QHBoxLayout()
        split1.setSpacing(16)
        split1.addWidget(self._build_core_card(), 155)
        self.todo_card = TodoCard()
        self.todo_card.triggered.connect(self.trigger_todo)
        split1.addWidget(self.todo_card, 100)
        lay.addLayout(split1)

        # ---- 月度组合图 + 玉种环形图 ----
        split2 = QHBoxLayout()
        split2.setSpacing(16)
        split2.addWidget(self._build_monthly_card(), 155)
        split2.addWidget(self._build_jade_card(), 100)
        lay.addLayout(split2)

        scroll.setWidget(container)
        root.addWidget(scroll)

    def _build_core_card(self):
        card = Card('核心客户', '按累计消费金额', variant='cardCore')
        card.setObjectName('card_core')
        self.core_body = QVBoxLayout()
        self.core_body.setContentsMargins(0, 0, 0, 0)
        self.core_body.setSpacing(0)
        card.add_layout(self.core_body)
        return card

    def _build_monthly_card(self):
        card = Card('月度营业额与利润', '', variant='card')
        card.setObjectName('card_monthly')
        self.month_fig, self.month_canvas = make_canvas((6.4, 3.2), 300)
        self.month_canvas.setObjectName('canvas_monthly')
        self.month_canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        card.add(self.month_canvas)
        forward_wheel(self.month_canvas, self._scroll)

        key = QWidget()
        kl = QHBoxLayout(key)
        kl.setContentsMargins(0, 0, 0, 0)
        kl.setSpacing(18)
        for color, text, sq in (('rgba(47,122,99,.35)', '营业额', True),
                                (theme.UP, '利润', False)):
            item = QWidget()
            il = QHBoxLayout(item)
            il.setContentsMargins(0, 0, 0, 0)
            il.setSpacing(7)
            sw = QLabel()
            sw.setFixedSize(11, 11)
            sw.setStyleSheet(f'background:{color}; border-radius:3px;')
            il.addWidget(sw)
            tl = QLabel(text)
            tl.setStyleSheet(f'font-size:12px; color:{theme.MUTED};')
            il.addWidget(tl)
            kl.addWidget(item)
        note = QLabel('空白月份 = 当月无成交')
        note.setStyleSheet(f'font-size:12px; color:{theme.FAINT};')
        kl.addWidget(note)
        kl.addStretch()
        card.add(key)

        self.month_insight = InsightBox('')
        card.add(self.month_insight)

        self.mini_stats = QGridLayout()
        self.mini_stats.setContentsMargins(0, 8, 0, 0)
        self.mini_stats.setHorizontalSpacing(16)
        self._mini_labels = {}
        for i, key_name in enumerate(('单月最高', '月均营业额', '零成交月份')):
            box = QWidget()
            bl = QVBoxLayout(box)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.setSpacing(2)
            k = QLabel(key_name)
            k.setStyleSheet(f'font-size:11.5px; color:{theme.FAINT};')
            v = QLabel('—')
            v.setStyleSheet(f'font-size:17px; font-weight:700; color:{theme.TEXT};')
            f = QLabel('')
            f.setStyleSheet(f'font-size:11px; color:{theme.FAINT};')
            bl.addWidget(k)
            bl.addWidget(v)
            bl.addWidget(f)
            self.mini_stats.addWidget(box, 0, i)
            self._mini_labels[key_name] = (v, f)
        card.add_layout(self.mini_stats)
        return card

    def _build_jade_card(self):
        card = Card('玉种结构', '按货品件数', variant='card')
        card.setObjectName('card_jade')
        self.jade_fig, self.jade_canvas = make_canvas((3.0, 3.0), 240)
        self.jade_canvas.setObjectName('canvas_jade')
        self.jade_canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        card.add(self.jade_canvas)
        forward_wheel(self.jade_canvas, self._scroll)

        self.jade_legend = QGridLayout()
        self.jade_legend.setContentsMargins(0, 8, 0, 0)
        self.jade_legend.setHorizontalSpacing(14)
        self.jade_legend.setVerticalSpacing(8)
        # 两列等宽，避免某一列被内容顶宽后把另一列的图例挤到重叠
        self.jade_legend.setColumnStretch(0, 1)
        self.jade_legend.setColumnStretch(1, 1)
        card.add_layout(self.jade_legend)
        return card

    # ------------------------------------------------------------------
    # 渲染
    # ------------------------------------------------------------------
    def refresh(self):
        self._render_kpis()
        self._render_core()
        self._render_todos()
        self._render_monthly()
        self._render_jade()

    def _render_kpis(self):
        k = data_api.overview_kpis()
        self.kpi_revenue.set_value(fmt_money(k['revenue']))
        self.kpi_revenue.set_foot(
            f"共 {k['orders']} 笔成交 · 毛利 {fmt_money(k['profit'])}（{k['margin_rate']:.1f}%）")
        self.kpi_customers.set_value(f"{k['customers']} 位")
        self.kpi_customers.set_foot(f"近 30 天活跃 {k['active30']} 位")
        self.kpi_products.set_value(f"{k['products']} 件")
        self.kpi_products.set_foot(f"其中在库 {k['in_stock']} 件")
        self.kpi_recent.set_value(fmt_money(k['recent_revenue']))
        self.kpi_recent.set_foot(f"沉睡客户 {k['dormant']} 位待唤醒")

    def _render_core(self):
        # setParent(None) 立即摘除旧控件；只用 deleteLater() 时，旧控件在删除事件被处理前
        # 仍会按上一次的几何位置绘制 —— 概览重复渲染就会出现预警文字/轨迹条叠在一起。
        while self.core_body.count():
            item = self.core_body.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        core = data_api.core_customer()
        if core is None:
            lbl = QLabel('暂无客户数据')
            lbl.setProperty('class', 'emptyHint')
            self.core_body.addWidget(lbl)
            return

        row1 = QWidget()
        rl = QHBoxLayout(row1)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(14)
        rl.addWidget(make_avatar(core['name'][:2] or '客'))
        meta_box = QWidget()
        ml = QVBoxLayout(meta_box)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(2)
        nm = QLabel(core['name'])
        nm.setStyleSheet(f'font-size:17px; font-weight:700; color:{theme.TEXT};')
        mt = QLabel(f"· {core['orders']} 笔成交 · 累计 {fmt_money(core['amount'])}")
        mt.setStyleSheet(f'font-size:12px; color:{theme.MUTED};')
        ml.addWidget(nm)
        # 补充点 A / Q7：核心客户被停用时照旧显示、数字一个不变，只补「已停用」标记
        if int(core.get('已停用', 0) or 0) == 1:
            tag = TagLabel('已停用', 'cold')
            tag.setObjectName('tag_core_disabled')
            ml.addWidget(tag)
        ml.addWidget(mt)
        rl.addWidget(meta_box)
        rl.addStretch()

        share_box = QWidget()
        sl = QVBoxLayout(share_box)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(0)
        sl.setAlignment(Qt.AlignmentFlag.AlignRight)
        big = QLabel(f"{core['share']:.1f}%")
        big.setProperty('class', 'shareBig')
        big.setAlignment(Qt.AlignmentFlag.AlignRight)
        sl.addWidget(big)
        cap = QLabel('占全部营业额')
        cap.setProperty('class', 'shareBigLabel')
        cap.setAlignment(Qt.AlignmentFlag.AlignRight)
        sl.addWidget(cap)
        rl.addWidget(share_box)
        self.core_body.addWidget(row1)

        # 红色预警条
        alert = QFrame()
        alert.setProperty('class', 'alertBar')
        al = QHBoxLayout(alert)
        al.setContentsMargins(14, 12, 14, 12)
        al.setSpacing(10)
        ic = QLabel('▲')
        ic.setStyleSheet(f'color:{theme.DOWN}; font-size:14px;')
        al.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        days = core['days'] if core['days'] is not None else '—'
        # 只陈述数据（天数 / 占比），不带任何建议性措辞 —— 用户要求删掉写死的建议
        txt = QLabel(
            f"<b>已 {days} 天没有成交</b>。这一位占全部营业额的 {core['share']:.1f}%。")
        txt.setTextFormat(Qt.TextFormat.RichText)
        txt.setWordWrap(True)
        al.addWidget(txt, 1)
        self.core_body.addWidget(alert)

        trail = TrailRow()
        trail.set_points(core['trail'], gap_days=core['days'])
        self.core_body.addWidget(trail)

    def _render_todos(self):
        self._todo_items = data_api.todo_items()
        self.todo_card.set_items(self._todo_items)

    def _render_monthly(self):
        ms = data_api.monthly_series()
        draw_monthly_combo(self.month_fig, ms)
        self.month_canvas.draw()

        if ms.empty:
            self.month_insight.setText('暂无成交数据。')
            for key in self._mini_labels:
                self._mini_labels[key][0].setText('—')
                self._mini_labels[key][1].setText('')
            return

        n = len(ms)
        total = float(ms['营业额'].sum())
        zero = int((ms['营业额'] == 0).sum())
        top = ms.sort_values('营业额', ascending=False).head(2)
        top2 = float(top['营业额'].sum())
        pct = (top2 / total * 100) if total else 0
        months_txt = '、'.join(str(m) for m in top['月份'].tolist())
        self.month_insight.setText(
            f"{months_txt} 两个月合计 <b>{fmt_money(top2)}</b>，占全部营业额的 {pct:.0f}%；"
            f"而 {n} 个月里有 <b>{zero} 个月完全没有成交</b>。")

        best_month = ms.loc[ms['营业额'].idxmax()]
        avg = total / n if n else 0
        v0, f0 = self._mini_labels['单月最高']
        v0.setText(fmt_money(best_month['营业额']))
        f0.setText(str(best_month['月份']))
        v1, f1 = self._mini_labels['月均营业额']
        v1.setText(fmt_money(avg))
        f1.setText(f'{n} 个月摊平')
        v2, f2 = self._mini_labels['零成交月份']
        v2.setText(f'{zero} 个月')
        f2.setText(f'占 {round(zero / n * 100) if n else 0}%')

    def _render_jade(self):
        items = data_api.jade_distribution()
        colors = data_api.jade_colors(items)
        labels = [it['label'] for it in items]
        vals = [it['count'] for it in items]
        draw_jade_donut(self.jade_fig, labels, vals, colors)
        self.jade_canvas.draw()

        while self.jade_legend.count():
            item = self.jade_legend.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)   # 先摘除再删，避免旧图例残留叠影
                w.deleteLater()

        for i, it in enumerate(items):
            cell = QWidget()
            cl = QHBoxLayout(cell)
            cl.setContentsMargins(0, 0, 0, 0)
            cl.setSpacing(8)
            sw = QLabel()
            sw.setFixedSize(9, 9)
            sw.setStyleSheet(f'background:{colors[i]}; border-radius:3px;')
            cl.addWidget(sw)
            nm = QLabel(str(it['label']))
            nm.setStyleSheet(f'font-size:12.5px; color:{theme.MUTED};')
            cl.addWidget(nm)
            cl.addStretch()
            cnt = QLabel(str(it['count']))
            cnt.setStyleSheet(f'font-size:12.5px; font-weight:600; color:{theme.TEXT};')
            cl.addWidget(cnt)
            self.jade_legend.addWidget(cell, i // 2, i % 2)

    # ------------------------------------------------------------------
    # 可编程接口
    # ------------------------------------------------------------------
    def kpis(self):
        return data_api.overview_kpis()

    def todo_items(self):
        return list(self._todo_items)

    def core_customer(self):
        return data_api.core_customer()

    def monthly_series(self):
        return data_api.monthly_series().to_dict('records')

    def jade_distribution(self):
        return data_api.jade_distribution()

    def trigger_todo(self, index):
        items = self._todo_items
        if not (0 <= index < len(items)):
            return
        it = items[index]
        go = it.get('go')
        filt = it.get('filter')
        kwargs = {}
        if go == 'customers':
            kwargs['customer_filter'] = filt
        elif go == 'orders' and filt == 'loss':
            kwargs['order_loss_only'] = True
        self.state.set_search('')
        if self.app_window is not None:
            self.app_window.goto(go, **kwargs)

    def row_count(self):
        return len(self._todo_items)
