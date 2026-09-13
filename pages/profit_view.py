# -*- coding: utf-8 -*-
"""CreateViewPage：盈利视图页（含 RFM 分析）"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QLabel, QFrame, QAbstractItemView, QScrollArea
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
import database as db
from utils import safe_str, setup_row_numbers, make_number_item, make_int_item, show_error
from theme import PAGE_COLORS
from widgets.dialogs import TableDialog
from widgets.banner import PageBanner
from widgets.cards import make_data_card
from widgets.charts import (
    make_canvas, make_chart_card,
    draw_profit_barh, draw_monthly_trend, draw_rfm_bars, draw_rfm_donut,
)


class CreateViewPage(QWidget):
    def __init__(self, main_window=None):
        super().__init__()
        self.main_window = main_window
        self.setup_ui()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        c = PAGE_COLORS['view']
        banner = PageBanner(
            f'{c["icon"]} 客户盈利分析',
            '基于消费记录自动计算每位客户的消费、成本和盈利',
            c['banner']
        )
        main_layout.addWidget(banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(16)

        chart_layout = QHBoxLayout()
        chart_layout.setSpacing(16)

        self.bar_fig, self.bar_canvas = make_canvas((5, 3), 300)
        chart_layout.addWidget(make_chart_card('💰 盈利排行 Top 10', self.bar_canvas), 1)

        self.line_fig, self.line_canvas = make_canvas((5, 3), 300)
        chart_layout.addWidget(make_chart_card('📈 月度营业额 & 利润', self.line_canvas), 1)

        layout.addLayout(chart_layout)

        # ======= RFM 客户分析 =======
        rfm_title = QLabel('📊 RFM 客户分析')
        rfm_title.setStyleSheet('font-size: 16px; font-weight: 600; color: #2d2d2b; padding: 8px 0 0 0;')
        layout.addWidget(rfm_title)

        rfm_chart_layout = QHBoxLayout()
        rfm_chart_layout.setSpacing(16)

        self.rfm_bar_fig, self.rfm_bar_canvas = make_canvas((5, 3.2), 280)
        rfm_chart_layout.addWidget(make_chart_card('客户分类分布', self.rfm_bar_canvas), 1)

        self.rfm_pie_fig, self.rfm_pie_canvas = make_canvas((5.2, 3.2), 280)
        rfm_chart_layout.addWidget(make_chart_card('客户分类占比', self.rfm_pie_canvas), 1)

        layout.addLayout(rfm_chart_layout)

        self.rfm_table = QTableWidget()
        self.rfm_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.rfm_table.setAlternatingRowColors(True)
        self.rfm_table.setSortingEnabled(True)
        self.rfm_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        setup_row_numbers(self.rfm_table)

        self.rfm_full_df = None
        self.rfm_view_btn = QPushButton('查看全部')
        self.rfm_view_btn.setProperty('class', 'expandBtn')
        self.rfm_view_btn.clicked.connect(self.show_rfm_dialog)
        self.rfm_view_btn.setVisible(False)

        rfm_card = make_data_card(self.rfm_table, buttons=[self.rfm_view_btn])
        layout.addWidget(rfm_card)

        # RFM 分类说明表
        rfm_ref_title = QLabel('📋 客户分类说明')
        rfm_ref_title.setStyleSheet('font-size: 14px; font-weight: 600; color: #2d2d2b; padding: 8px 0 0 0;')
        layout.addWidget(rfm_ref_title)

        rfm_ref_table = QTableWidget()
        rfm_ref_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        rfm_ref_table.setAlternatingRowColors(True)
        rfm_ref_table.setSortingEnabled(False)
        rfm_ref_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rfm_ref_table.verticalHeader().setVisible(False)

        ref_headers = ['分类', '最近消费', '消费频率', '消费金额', '特征', '运营建议']
        rfm_ref_table.setColumnCount(len(ref_headers))
        rfm_ref_table.setHorizontalHeaderLabels(ref_headers)
        ref_data = [
            ('重要价值客户', '近期', '频繁', '高', '忠诚高消费', 'VIP专属维护'),
            ('重要发展客户', '近期', '较少', '高', '高消费潜力大', '推荐复购提频'),
            ('重要保持客户', '较久', '频繁', '高', '曾经常买但沉寂', '召回激活优惠'),
            ('重要挽留客户', '较久', '较少', '高', '花过钱但流失', '重点挽回关怀'),
            ('一般价值客户', '近期', '频繁', '低', '常来但消费低', '提升客单价'),
            ('一般发展客户', '近期', '较少', '低', '新客或偶发', '引导二次消费'),
            ('一般保持客户', '较久', '频繁', '低', '以前常来现在不来', '唤醒召回'),
            ('一般挽留客户', '较久', '较少', '低', '低频低消流失', '低成本触达'),
        ]
        rfm_ref_table.setRowCount(len(ref_data))
        cat_colors = ['#1ea64a', '#5645d4', '#f4a623', '#cc3333',
                      '#78c8f4', '#a0d995', '#d4b0f4', '#cccccc']
        for i, (cat, r, f, m, feat, advice) in enumerate(ref_data):
            cat_item = QTableWidgetItem(cat)
            cat_item.setForeground(QColor(cat_colors[i]))
            cat_item.setData(Qt.ItemDataRole.UserRole, cat_colors[i])
            font = cat_item.font()
            font.setBold(True)
            cat_item.setFont(font)
            rfm_ref_table.setItem(i, 0, cat_item)
            rfm_ref_table.setItem(i, 1, QTableWidgetItem(r))
            rfm_ref_table.setItem(i, 2, QTableWidgetItem(f))
            rfm_ref_table.setItem(i, 3, QTableWidgetItem(m))
            rfm_ref_table.setItem(i, 4, QTableWidgetItem(feat))
            rfm_ref_table.setItem(i, 5, QTableWidgetItem(advice))

        rfm_ref_table.horizontalHeader().setStretchLastSection(True)
        rfm_ref_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        rfm_ref_table.setMinimumHeight(rfm_ref_table.rowCount() * 40 + 40)

        ref_card = QFrame()
        ref_card.setObjectName('dataCard')
        ref_card_layout = QVBoxLayout(ref_card)
        ref_card_layout.setContentsMargins(0, 0, 0, 0)
        ref_card_layout.addWidget(rfm_ref_table)
        layout.addWidget(ref_card)

        # 阈值说明
        self.rfm_threshold_label = QLabel()
        self.rfm_threshold_label.setWordWrap(True)
        self.rfm_threshold_label.setStyleSheet('font-size: 12px; color: #787671; padding: 8px 12px; background: #f7f7f5; border-radius: 8px;')
        layout.addWidget(self.rfm_threshold_label)

        self.table = QTableWidget()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        setup_row_numbers(self.table)

        btn_refresh = QPushButton('🔄 刷新视图')
        btn_refresh.setProperty('class', 'btn_primary')
        btn_refresh.clicked.connect(self.load_data)

        card = make_data_card(self.table, buttons=[btn_refresh])
        layout.addWidget(card)

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

        self.load_data()

    def _fit_table_height(self):
        header_h = self.table.horizontalHeader().height()
        rows_h = sum(self.table.rowHeight(r) for r in range(self.table.rowCount()))
        frame = self.table.frameWidth() * 2
        self.table.setMinimumHeight(header_h + rows_h + frame + 4)

    def load_data(self):
        try:
            df = db.get_profit_view()
        except Exception as e:
            show_error(self, '数据加载失败', e)
            return

        self._update_charts(df)

        self.table.setSortingEnabled(False)
        self.table.clear()
        if df.empty:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.table.setSortingEnabled(True)
            return

        cols = ['客户ID', '昵称', '总消费金额', '总成本金额', '盈利金额']
        labels = ['客户ID', '昵称', '总消费(元)', '总成本(元)', '盈利']
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(labels)
        self.table.setRowCount(len(df))

        for i, (_, row) in enumerate(df.iterrows()):
            self.table.setItem(i, 0, QTableWidgetItem(safe_str(row['客户ID'])))
            self.table.setItem(i, 1, QTableWidgetItem(safe_str(row['昵称'])))
            self.table.setItem(i, 2, make_number_item(row['总消费金额']))
            self.table.setItem(i, 3, make_number_item(row['总成本金额']))
            profit_val = float(row['盈利金额'])
            item = make_number_item(profit_val)
            if profit_val > 0:
                item.setForeground(QColor('#1ea64a'))
            elif profit_val < 0:
                item.setForeground(QColor('#cc3333'))
            self.table.setItem(i, 4, item)

        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.resizeColumnsToContents()
        if self.table.columnWidth(0) < 60:
            self.table.setColumnWidth(0, 60)
        self._fit_table_height()
        self.load_rfm()

    RFM_LABELS = {
        (1, 1, 1): '重要价值客户',
        (1, 0, 1): '重要发展客户',
        (0, 1, 1): '重要保持客户',
        (0, 0, 1): '重要挽留客户',
        (1, 1, 0): '一般价值客户',
        (1, 0, 0): '一般发展客户',
        (0, 1, 0): '一般保持客户',
        (0, 0, 0): '一般挽留客户',
    }

    def load_rfm(self):
        try:
            rfm_df = db.get_rfm_data()
        except Exception as e:
            show_error(self, 'RFM 数据加载失败', e)
            return

        if rfm_df.empty:
            draw_rfm_bars(self.rfm_bar_fig, [], [], [])
            self.rfm_bar_canvas.draw()
            draw_rfm_donut(self.rfm_pie_fig, [], [], [])
            self.rfm_pie_canvas.draw()
            self.rfm_table.setSortingEnabled(False)
            self.rfm_table.clear()
            self.rfm_table.setRowCount(0)
            self.rfm_table.setColumnCount(0)
            self.rfm_table.setSortingEnabled(True)
            self.rfm_view_btn.setVisible(False)
            self.rfm_threshold_label.setText('暂无客户数据，添加客户和消费记录后将自动生成 RFM 分析')
            return

        self.rfm_table.setSortingEnabled(False)
        self.rfm_table.clear()

        # 无消费记录的客户 R 设为 9999, F=0, M=0
        rfm_df['R'] = rfm_df['R'].fillna(9999).astype(int)
        rfm_df['F'] = rfm_df['F'].fillna(0).astype(int)
        rfm_df['M'] = rfm_df['M'].fillna(0).astype(float)

        # 按中位数分档（排除无消费客户）
        active = rfm_df[rfm_df['F'] > 0]
        if not active.empty:
            r_med = active['R'].median()
            f_med = active['F'].median()
            m_med = active['M'].median()
        else:
            r_med, f_med, m_med = 30, 1, 0

        # 评分：R越小越好，F越大越好，M越大越好
        rfm_df['R_score'] = (rfm_df['R'] <= r_med).astype(int)
        rfm_df['F_score'] = (rfm_df['F'] >= f_med).astype(int)
        rfm_df['M_score'] = (rfm_df['M'] >= m_med).astype(int)

        # 阈值披露
        self.rfm_threshold_label.setText(
            f'评分阈值（基于有消费记录客户的中位数）：  '
            f'R ≤ {int(r_med)}天 → 高（近期消费）  |  '
            f'F ≥ {int(f_med)}次 → 高（频繁消费）  |  '
            f'M ≥ {m_med:,.0f}元 → 高（高消费）'
        )

        # 无消费的客户全部归为一般挽留
        rfm_df.loc[rfm_df['F'] == 0, ['R_score', 'F_score', 'M_score']] = [0, 0, 0]

        # 分类
        rfm_df['分类'] = rfm_df.apply(
            lambda r: self.RFM_LABELS.get((r['R_score'], r['F_score'], r['M_score']), '未分类'), axis=1
        )

        # 按消费金额降序，明细表前 5 名才是"大客户"而不是随机顺序
        rfm_df = rfm_df.sort_values('M', ascending=False).reset_index(drop=True)

        self.rfm_full_df = rfm_df.rename(columns={
            'R': '最近消费(天前)', 'F': '消费次数', 'M': '消费金额(元)'
        })

        # 分类统计
        cat_order = ['重要价值客户', '重要发展客户', '重要保持客户', '重要挽留客户',
                     '一般价值客户', '一般发展客户', '一般保持客户', '一般挽留客户']
        counts = rfm_df['分类'].value_counts()
        cats = [c for c in cat_order if counts.get(c, 0) > 0]
        vals = [int(counts[c]) for c in cats]
        bar_colors = ['#1ea64a', '#5645d4', '#f4a623', '#cc3333',
                      '#78c8f4', '#a0d995', '#d4b0f4', '#cccccc']
        color_map = dict(zip(cat_order, bar_colors))
        used_colors = [color_map[c] for c in cats]

        draw_rfm_bars(self.rfm_bar_fig, cats, vals, used_colors)
        self.rfm_bar_canvas.draw()
        draw_rfm_donut(self.rfm_pie_fig, cats, vals, used_colors)
        self.rfm_pie_canvas.draw()

        # 明细表（只显示5条）
        self.rfm_view_btn.setVisible(len(rfm_df) > 5)
        display_df = rfm_df.head(5)

        cols = ['客户ID', '昵称', '最近消费(天前)', '消费次数', '消费金额(元)', '分类']
        self.rfm_table.setColumnCount(len(cols))
        self.rfm_table.setHorizontalHeaderLabels(cols)
        self.rfm_table.setRowCount(len(display_df))

        for i, (_, row) in enumerate(display_df.iterrows()):
            self.rfm_table.setItem(i, 0, QTableWidgetItem(safe_str(row['客户ID'])))
            self.rfm_table.setItem(i, 1, QTableWidgetItem(safe_str(row['昵称'])))
            r_val = int(row['R'])
            if r_val < 9999:
                self.rfm_table.setItem(i, 2, make_int_item(r_val))
            else:
                self.rfm_table.setItem(i, 2, QTableWidgetItem('-'))
            self.rfm_table.setItem(i, 3, make_int_item(row['F']))
            self.rfm_table.setItem(i, 4, make_number_item(row['M']))
            self.rfm_table.setItem(i, 5, QTableWidgetItem(safe_str(row['分类'])))

        self.rfm_table.setSortingEnabled(True)
        self.rfm_table.horizontalHeader().setStretchLastSection(True)
        self.rfm_table.resizeColumnsToContents()
        # 自适应高度
        header_h = self.rfm_table.horizontalHeader().height()
        rows_h = sum(self.rfm_table.rowHeight(r) for r in range(self.rfm_table.rowCount()))
        self.rfm_table.setMinimumHeight(header_h + rows_h + 4)

    def show_rfm_dialog(self):
        if self.rfm_full_df is not None and not self.rfm_full_df.empty:
            cols = ['客户ID', '昵称', '最近消费(天前)', '消费次数', '消费金额(元)', '分类']
            labels = ['客户ID', '昵称', '最近消费(天前)', '消费次数', '消费金额(元)', '分类']
            dlg = TableDialog('RFM 客户分析', cols, labels, self.rfm_full_df, self)
            dlg.exec()

    def _update_charts(self, df):
        draw_profit_barh(self.bar_fig, df)
        self.bar_canvas.draw()
        draw_monthly_trend(self.line_fig, db.get_monthly_summary())
        self.line_canvas.draw()


# ===================================================================
# 主窗口 - 顶部 Tab 导航
# ===================================================================
