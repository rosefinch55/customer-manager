# -*- coding: utf-8 -*-
"""AnalysisPage：分析页 —— 客户消费占比 + 复购分布 + 产地分布。

客户占比横条按**真实 0–100%** 绘制，绝不归一化（归一化会让 74.7% 画满整条、看着像 100%）。
"""
from PyQt6.QtWidgets import QVBoxLayout, QHBoxLayout, QScrollArea, QFrame, QWidget, QSizePolicy
from PyQt6.QtCore import Qt

from ui_v2 import data_api
from ui_v2.pages.base import BasePage
from ui_v2.components.card import Card
from ui_v2.components.section import InsightBox, forward_wheel
from widgets.charts import (
    make_canvas, draw_customer_share_barh, draw_repurchase_bars, draw_origin_bars,
)


class AnalysisPage(BasePage):
    PAGE_KEY = 'analysis'

    def __init__(self, state, app_window=None, parent=None):
        super().__init__(state, app_window, parent)
        self._build()
        self._connect_state(months=True)
        self.refresh()

    # ------------------------------------------------------------------
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        container = QWidget()
        lay = QVBoxLayout(container)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(24)

        share_card = Card('客户消费占比', '', variant='card')
        self.share_card = share_card
        self.share_fig, self.share_canvas = make_canvas((6.0, 3.2), 300)
        self.share_canvas.setObjectName('canvas_share')
        self.share_canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        share_card.add(self.share_canvas)
        forward_wheel(self.share_canvas, scroll)
        lay.addWidget(share_card)

        split = QHBoxLayout()
        split.setSpacing(16)

        rep_card = Card('复购次数分布', '按客户人数', variant='card')
        self.rep_fig, self.rep_canvas = make_canvas((3.6, 2.4), 240)
        self.rep_canvas.setObjectName('canvas_repurchase')
        self.rep_canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        rep_card.add(self.rep_canvas)
        forward_wheel(self.rep_canvas, scroll)
        self.rep_insight = InsightBox('')
        rep_card.add(self.rep_insight)
        split.addWidget(rep_card, 1)

        origin_card = Card('产地分布', '按货品件数', variant='card')
        self.origin_fig, self.origin_canvas = make_canvas((3.6, 2.4), 240)
        self.origin_canvas.setObjectName('canvas_origin')
        self.origin_canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        origin_card.add(self.origin_canvas)
        forward_wheel(self.origin_canvas, scroll)
        self.origin_insight = InsightBox('')
        origin_card.add(self.origin_insight)
        split.addWidget(origin_card, 1)

        lay.addLayout(split)
        scroll.setWidget(container)
        root.addWidget(scroll)

    # ------------------------------------------------------------------
    def refresh(self):
        # 客户消费占比
        stats = data_api.customer_stats(self.state.months)
        share_df = stats[stats['累计消费'] > 0][['昵称', '占比']].head(8).reset_index(drop=True)
        draw_customer_share_barh(self.share_fig, share_df, top_n=8)
        self.share_canvas.draw()
        top_share = float(share_df.iloc[0]['占比']) if not share_df.empty else 0.0
        self.share_card.set_subtitle(f'前 8 位 · 一人独占 {top_share:.1f}%')

        # 复购分布
        rep = data_api.repurchase_distribution()
        draw_repurchase_bars(self.rep_fig, [r['label'] for r in rep], [r['count'] for r in rep])
        self.rep_canvas.draw()
        n1 = next((r['count'] for r in rep if r['label'] == '1次'), 0)
        n4 = next((r['count'] for r in rep if r['label'] == '≥4次'), 0)
        self.rep_insight.setText(
            f'<b>{n1} 位客户只买过 1 次</b>，只有 {n4} 位买过 4 次以上。')

        # 产地分布
        origin = data_api.origin_distribution()
        colors = data_api.origin_colors(origin)
        draw_origin_bars(self.origin_fig, [o['label'] for o in origin],
                         [o['count'] for o in origin], colors)
        self.origin_canvas.draw()
        total = sum(o['count'] for o in origin)
        labeled = sum(o['count'] for o in origin if o['kind'] != 'unlabeled')
        self.origin_insight.setText(
            f'{total} 件里只有 <b>{labeled} 件</b>标了产地。')

    # ------------------------------------------------------------------
    # 可编程接口
    # ------------------------------------------------------------------
    def share_data(self):
        stats = data_api.customer_stats(self.state.months)
        rows = stats[stats['累计消费'] > 0].head(8)
        return [{'name': str(r['昵称']), 'share': float(r['占比'])} for _, r in rows.iterrows()]

    def repurchase_data(self):
        return data_api.repurchase_distribution()

    def origin_data(self):
        return data_api.origin_distribution()
