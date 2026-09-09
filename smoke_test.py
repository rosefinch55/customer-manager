# -*- coding: utf-8 -*-
"""离屏启动冒烟测试：验证拆分后的程序能完整启动、页面数据加载正常。"""
import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QColor, QPalette

app = QApplication(sys.argv)
app.setStyle('Fusion')
p = app.palette()
for role, color in [
    (QPalette.ColorRole.Base, '#ffffff'), (QPalette.ColorRole.Window, '#f7f7f5'),
    (QPalette.ColorRole.Highlight, '#f0eeec'), (QPalette.ColorRole.HighlightedText, '#2d2d2b'),
    (QPalette.ColorRole.Text, '#2d2d2b'), (QPalette.ColorRole.Button, '#ffffff'),
    (QPalette.ColorRole.ButtonText, '#2d2d2b'), (QPalette.ColorRole.WindowText, '#2d2d2b'),
]:
    p.setColor(role, QColor(color))
app.setPalette(p)

from main_window import MainWindow
from pages.stats import StatsPage
from pages.customers import CustomerPage
from pages.products import ProductPage
from pages.orders import OrderPage
from pages.profit_view import CreateViewPage
from widgets.side_panel import SidePanel

window = MainWindow()

# 1. 页面实例齐全且类型正确
pages = window.pages
assert set(pages.keys()) == {'stats', 'customers', 'products', 'orders', 'view'}, pages.keys()
assert isinstance(pages['stats'], StatsPage)
assert isinstance(pages['customers'], CustomerPage)
assert isinstance(pages['products'], ProductPage)
assert isinstance(pages['orders'], OrderPage)
assert isinstance(pages['view'], CreateViewPage)
assert isinstance(window.side_panel, SidePanel)
print('[OK] 主窗口与 5 个页面实例化成功')

# 2. 页面切换
for key in ['customers', 'products', 'orders', 'view', 'stats']:
    window.switch_page(key)
print('[OK] 五个页面切换正常')

# 3. 数据加载（真实 customer.db，只读）
import database as db
customers = db.get_all_customers()
products = db.get_all_products()
orders = db.get_all_orders()
profit = db.get_profit_view()
monthly = db.get_monthly_summary()
rfm = db.get_rfm_data()
print(f'[OK] 数据库读取: 客户 {len(customers)} 条, 商品 {len(products)} 条, 消费 {len(orders)} 条')
print(f'[OK] 统计查询: 盈利视图 {len(profit)} 行, 月度汇总 {len(monthly)} 行, RFM {len(rfm)} 行')

# 4. 各页面表格行数与数据一致
assert pages['customers'].table.rowCount() == len(customers), \
    (pages['customers'].table.rowCount(), len(customers))
assert pages['products'].table.rowCount() == len(products), \
    (pages['products'].table.rowCount(), len(products))
assert pages['orders'].table.rowCount() == len(orders), \
    (pages['orders'].table.rowCount(), len(orders))
print('[OK] 客户/商品/消费三页表格行数与数据库一致')

# 5. 编号生成逻辑（只读事务，不写入）
next_id = db.get_next_id('客户表')
next_seq = db.get_next_seq()
print(f'[OK] 编号生成: 下一客户编号 {next_id}, 下一消费序号 {next_seq}')

# 6. 盈利视图页 RFM 分类计算（中位数分档）
pages['view'].load_data()
print('[OK] 盈利视图页刷新（含 RFM 计算）正常')

# 7. 统计页刷新
pages['stats'].load_stats()
print('[OK] 统计概览页刷新正常')

window.close()
app.quit()
print('\n=== 冒烟测试全部通过 ===')
