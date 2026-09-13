# -*- coding: utf-8 -*-
"""离屏启动冒烟测试：验证程序能完整启动、页面数据加载正常；
另用临时数据库副本验证迁移幂等、成交价快照、库存联动（不动真库）。"""
import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
import sys
import shutil
import tempfile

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

import database as db

# 启动钩子：先备份再迁移（与 main.py 顺序一致）
db.backup_database()
db.ensure_schema()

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

# 8. 消费页按昵称搜索
order_page = pages['orders']
if len(customers) > 0 and len(orders) > 0:
    nick = str(customers.iloc[0]['昵称'])
    order_page.search_box.setText(nick)
    order_page.filter_data()
    hit = order_page.table.rowCount()
    expected = int((orders['id'].astype(str) == str(customers.iloc[0]['id'])).sum())
    assert hit == expected, (nick, hit, expected)
    order_page.search_box.setText('')
    order_page.filter_data()
    print(f'[OK] 消费页按昵称 "{nick}" 搜索命中 {hit} 条，与预期一致')
else:
    print('[SKIP] 数据为空，跳过昵称搜索验证')

window.close()

# ===================================================================
# 以下为写路径测试：全部在临时 DB 副本上进行，不动真实 customer.db
# ===================================================================
import pandas as pd

tmp = tempfile.mkdtemp(prefix='dbtest_')
tmp_db = os.path.join(tmp, 'customer.db')
shutil.copyfile(db.DB_PATH, tmp_db)
orig_path = db.DB_PATH
db.DB_PATH = tmp_db

try:
    # 9. 迁移幂等：连跑两次不报错、版本号正确、快照列存在且无 NULL
    db.ensure_schema()
    db.ensure_schema()
    conn = db.get_connection()
    ver = conn.execute("PRAGMA user_version").fetchone()[0]
    cols = [r[1] for r in conn.execute("PRAGMA table_info(消费表)").fetchall()]
    null_snap = conn.execute("SELECT COUNT(*) FROM 消费表 WHERE 成交单价 IS NULL OR 成交成本 IS NULL").fetchone()[0]
    idx = [r[1] for r in conn.execute("PRAGMA index_list(消费表)").fetchall()]
    conn.close()
    assert ver == db.SCHEMA_VERSION, ver
    assert '成交单价' in cols and '成交成本' in cols, cols
    assert null_snap == 0, f'{null_snap} 行快照未回填'
    assert {'idx_消费表_客户', 'idx_消费表_商品', 'idx_消费表_时间'} <= set(idx), idx
    print(f'[OK] 迁移幂等：user_version={db.SCHEMA_VERSION}，快照列无 NULL，3 个索引就位')

    # 10. 快照回填值 = 当前商品价（升级前后报表数字不变）
    conn = db.get_connection()
    bad = conn.execute("""
        SELECT COUNT(*) FROM 消费表 o JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
        WHERE o.成交单价 != p.价格
    """).fetchone()[0]
    conn.close()
    assert bad == 0, f'{bad} 行快照与商品现价不一致'
    print('[OK] 历史快照回填值与商品现价一致，升级前后报表数字不变')

    # 11. 备份文件生成
    bak = db.backup_database(backup_dir=tmp)
    assert bak and os.path.exists(bak)
    print('[OK] 数据库备份生成正常')

    # 12. 库存联动
    db.add_customer('T90001', '测试客户', 1, None, '')
    db.add_product('T90001', '测试商品A', 100, 60, 10, None, '')
    db.add_product('T90002', '测试商品B', 50, 20, 5, None, '')

    def stock(code):
        conn = db.get_connection()
        v = conn.execute("SELECT 库存 FROM 商品表 WHERE 消费商品编号=?", (code,)).fetchone()[0]
        conn.close()
        return int(v)

    # 下单扣库存 + 快照写入
    db.add_order('T90001', 'T90001', 2, 'T00001', '2026-09-10', '')
    assert stock('T90001') == 8, stock('T90001')
    conn = db.get_connection()
    snap = conn.execute("SELECT 成交单价, 成交成本 FROM 消费表 WHERE 序号='T00001'").fetchone()
    conn.close()
    assert float(snap[0]) == 100 and float(snap[1]) == 60, snap

    # 库存不足被拒绝
    try:
        db.add_order('T90001', 'T90002', 99, 'T00002', '2026-09-10', '')
        assert False, '库存不足应当抛 ValueError'
    except ValueError as e:
        assert '库存不足' in str(e)
    assert stock('T90002') == 5

    # 同商品编辑：差额调整
    db.update_order('T90001', 'T00001', 'T90001', 4, '2026-09-10', '', )
    assert stock('T90001') == 6, stock('T90001')

    # 换商品编辑：旧回补 + 新扣减 + 重取快照
    db.update_order('T90001', 'T00001', 'T90002', 3, '2026-09-10', '')
    assert stock('T90001') == 10, stock('T90001')
    assert stock('T90002') == 2, stock('T90002')
    conn = db.get_connection()
    snap = conn.execute("SELECT 成交单价, 成交成本 FROM 消费表 WHERE 序号='T00001'").fetchone()
    conn.close()
    assert float(snap[0]) == 50 and float(snap[1]) == 20, snap

    # 删单回补
    db.delete_order('T90001', 'T00001')
    assert stock('T90002') == 5, stock('T90002')
    print('[OK] 库存联动：下单扣减/不足拒绝/编辑差额/换商品重取快照/删单回补 全部正确')
finally:
    db.DB_PATH = orig_path
    shutil.rmtree(tmp, ignore_errors=True)

app.quit()
print('\n=== 冒烟测试全部通过 ===')
