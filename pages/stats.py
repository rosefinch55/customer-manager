# -*- coding: utf-8 -*-
"""StatsPage：统计概览页"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QLabel, QFrame, QAbstractItemView, QScrollArea
)
from PyQt6.QtGui import QColor
import database as db
from utils import safe_str, setup_row_numbers, make_number_item, make_int_item, show_error
from theme import PAGE_COLORS
from widgets.dialogs import TableDialog
from widgets.banner import PageBanner
from widgets.cards import make_data_card
from widgets.charts import make_canvas, make_chart_card, draw_monthly_trend, draw_sales_barh


class StatsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.profit_full_df = None
        self.sales_full_df = None
        self.setup_ui()
        self.load_stats()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        c = PAGE_COLORS['stats']
        banner = PageBanner(f'{c["icon"]} 统计概览', '总览客户数量、商品库存、销售和盈利数据', c['banner'])
        main_layout.addWidget(banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(16)

        card_layout = QHBoxLayout()
        card_layout.setSpacing(12)

        self.card_customers = self.make_card('👥 客户总数', '0')
        self.card_products = self.make_card('📦 商品总数', '0')
        self.card_orders = self.make_card('🧾 消费总次数', '0')
        self.card_revenue = self.make_card('💰 总营业额', '¥0')
        self.card_profit = self.make_card('📈 总利润', '¥0')

        card_layout.addWidget(self.card_customers)
        card_layout.addWidget(self.card_products)
        card_layout.addWidget(self.card_orders)
        card_layout.addWidget(self.card_revenue)
        card_layout.addWidget(self.card_profit)
        layout.addLayout(card_layout)

        # ======= 可视化图表 =======
        chart_layout = QHBoxLayout()
        chart_layout.setSpacing(16)

        self.month_fig, self.month_canvas = make_canvas((5, 3), 260)
        chart_layout.addWidget(make_chart_card('📈 月度营业额 & 利润', self.month_canvas), 1)

        self.sales_fig, self.sales_canvas = make_canvas((5, 3), 260)
        chart_layout.addWidget(make_chart_card('🏆 商品销售额 Top 5', self.sales_canvas), 1)

        layout.addLayout(chart_layout)

        profit_label = QLabel('📋 客户盈利排行')
        profit_label.setStyleSheet('font-size: 16px; font-weight: 600; color: #000000; padding: 4px 0 0 0;')
        layout.addWidget(profit_label)

        self.profit_table = QTableWidget()
        self.profit_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.profit_table.setAlternatingRowColors(True)
        self.profit_table.setSortingEnabled(True)
        self.profit_table.setMinimumHeight(200)
        setup_row_numbers(self.profit_table)

        self.profit_view_btn = QPushButton('查看全部')
        self.profit_view_btn.setProperty('class', 'expandBtn')
        self.profit_view_btn.clicked.connect(self.show_profit_dialog)
        self.profit_view_btn.setVisible(False)

        profit_card = make_data_card(self.profit_table, buttons=[self.profit_view_btn])
        layout.addWidget(profit_card)

        sales_label = QLabel('📋 商品销售排行')
        sales_label.setStyleSheet('font-size: 16px; font-weight: 600; color: #000000; padding: 4px 0 0 0;')
        layout.addWidget(sales_label)

        self.sales_table = QTableWidget()
        self.sales_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.sales_table.setAlternatingRowColors(True)
        self.sales_table.setSortingEnabled(True)
        self.sales_table.setMinimumHeight(200)
        setup_row_numbers(self.sales_table)

        self.sales_view_btn = QPushButton('查看全部')
        self.sales_view_btn.setProperty('class', 'expandBtn')
        self.sales_view_btn.clicked.connect(self.show_sales_dialog)
        self.sales_view_btn.setVisible(False)

        sales_card = make_data_card(self.sales_table, buttons=[self.sales_view_btn])
        layout.addWidget(sales_card)

        btn_refresh = QPushButton('🔄 刷新数据')
        btn_refresh.setProperty('class', 'btn_primary')
        btn_refresh.clicked.connect(self.load_stats)
        layout.addWidget(btn_refresh)

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

    def make_card(self, label, value):
        card = QFrame()
        card.setProperty('class', 'statCard')
        c_layout = QVBoxLayout(card)
        c_layout.setSpacing(4)
        lbl = QLabel(label)
        lbl.setProperty('class', 'statLabel')
        val = QLabel(value)
        val.setObjectName('statValue')
        val.setProperty('class', 'statValue')
        c_layout.addWidget(lbl)
        c_layout.addWidget(val)

        card.setStyleSheet('.statCard { background: #ffffff; border-radius: 12px; border: 1px solid #e6e6e6; }')

        return card

    def show_profit_dialog(self):
        if self.profit_full_df is not None and not self.profit_full_df.empty:
            cols = ['客户ID', '昵称', '总消费金额', '总成本金额', '盈利金额']
            labels = ['客户ID', '昵称', '总消费(元)', '总成本(元)', '盈利']
            dlg = TableDialog('客户盈利排行', cols, labels, self.profit_full_df, self)
            dlg.exec()

    def show_sales_dialog(self):
        if self.sales_full_df is not None and not self.sales_full_df.empty:
            cols = ['消费商品编号', '商品名', '价格', '成本每件', '总销量', '总销售额', '总利润']
            labels = ['商品编号', '商品名', '单价(元)', '成本(元)', '总销量', '总销售额(元)', '总利润(元)']
            dlg = TableDialog('商品销售排行', cols, labels, self.sales_full_df, self)
            dlg.exec()

    def load_stats(self):
        try:
            customers = db.get_all_customers()
            products = db.get_all_products()
            orders = db.get_all_orders()
            profit = db.get_profit_view()
            sales = db.get_product_sales_summary()
            monthly = db.get_monthly_summary()
        except Exception as e:
            show_error(self, '数据加载失败', e)
            return

        # 图表
        draw_monthly_trend(self.month_fig, monthly)
        self.month_canvas.draw()
        draw_sales_barh(self.sales_fig, sales)
        self.sales_canvas.draw()

        total_revenue = profit['总消费金额'].sum() if not profit.empty else 0
        total_profit = profit['盈利金额'].sum() if not profit.empty else 0

        card_values = {
            self.card_customers: str(len(customers)),
            self.card_products: str(len(products)),
            self.card_orders: str(len(orders)),
            self.card_revenue: f'¥{total_revenue:,.2f}',
            self.card_profit: f'¥{total_profit:,.2f}',
        }
        for card, val in card_values.items():
            for lbl in card.findChildren(QLabel):
                if lbl.objectName() == 'statValue':
                    lbl.setText(val)
                    break

        self.profit_full_df = profit
        self.sales_full_df = sales

        self.profit_view_btn.setVisible(False)
        self.sales_view_btn.setVisible(False)

        if not profit.empty:
            self.profit_view_btn.setVisible(len(profit) > 5)
            self.update_profit_table(profit)
        else:
            self.profit_table.setRowCount(0)
            self.profit_table.setColumnCount(0)

        if not sales.empty:
            self.sales_view_btn.setVisible(len(sales) > 5)
            self.update_sales_table(sales)
        else:
            self.sales_table.setRowCount(0)
            self.sales_table.setColumnCount(0)

    def update_profit_table(self, df):
        self.profit_table.setSortingEnabled(False)
        self.profit_table.clear()
        display_df = df.head(5)

        cols = ['客户ID', '昵称', '总消费金额', '总成本金额', '盈利金额']
        labels = ['客户ID', '昵称', '总消费(元)', '总成本(元)', '盈利']
        self.profit_table.setColumnCount(len(cols))
        self.profit_table.setHorizontalHeaderLabels(labels)
        self.profit_table.setRowCount(len(display_df))

        for i, (_, row) in enumerate(display_df.iterrows()):
            self.profit_table.setItem(i, 0, QTableWidgetItem(safe_str(row['客户ID'])))
            self.profit_table.setItem(i, 1, QTableWidgetItem(safe_str(row['昵称'])))
            self.profit_table.setItem(i, 2, make_number_item(row['总消费金额']))
            self.profit_table.setItem(i, 3, make_number_item(row['总成本金额']))
            profit_val = float(row['盈利金额'])
            item = make_number_item(profit_val)
            if profit_val > 0:
                item.setForeground(QColor('#1ea64a'))
            elif profit_val < 0:
                item.setForeground(QColor('#cc3333'))
            self.profit_table.setItem(i, 4, item)

        self.profit_table.setSortingEnabled(True)
        self.profit_table.horizontalHeader().setStretchLastSection(True)
        self.profit_table.resizeColumnsToContents()

    def update_sales_table(self, df):
        self.sales_table.setSortingEnabled(False)
        self.sales_table.clear()
        display_df = df.head(5)

        cols = ['消费商品编号', '商品名', '价格', '成本每件', '总销量', '总销售额', '总利润']
        labels = ['商品编号', '商品名', '单价(元)', '成本(元)', '总销量', '总销售额(元)', '总利润(元)']
        self.sales_table.setColumnCount(len(cols))
        self.sales_table.setHorizontalHeaderLabels(labels)
        self.sales_table.setRowCount(len(display_df))

        for i, (_, row) in enumerate(display_df.iterrows()):
            self.sales_table.setItem(i, 0, QTableWidgetItem(safe_str(row['消费商品编号'])))
            self.sales_table.setItem(i, 1, QTableWidgetItem(safe_str(row['商品名'])))
            self.sales_table.setItem(i, 2, make_number_item(row['价格']))
            self.sales_table.setItem(i, 3, make_number_item(row['成本每件']))
            self.sales_table.setItem(i, 4, make_int_item(row['总销量']))
            self.sales_table.setItem(i, 5, make_number_item(row['总销售额']))
            profit_val = float(row['总利润'])
            item = make_number_item(profit_val)
            if profit_val > 0:
                item.setForeground(QColor('#1ea64a'))
            elif profit_val < 0:
                item.setForeground(QColor('#cc3333'))
            self.sales_table.setItem(i, 6, item)

        self.sales_table.setSortingEnabled(True)
        self.sales_table.horizontalHeader().setStretchLastSection(True)
        self.sales_table.resizeColumnsToContents()


# ===================================================================
# 盈利视图页
# ===================================================================
