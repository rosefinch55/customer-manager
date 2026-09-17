# -*- coding: utf-8 -*-
"""新界面（ui_v2）离屏冒烟 + 端到端回归。

分两段：
  A. 真实库（**只读**）：启动 → 切 5 页 → KPI / 筛选 chips / 时间范围 / 全局搜索 /
     待办跳转 / 详情渲染 / objectName 契约，全部与 database 查询结果对齐。
  B. 临时库副本（**写**）：客户·货品·流水 的增删改查、库存联动、亏损提示可注入、
     Excel 导出、图片挂载，全程无鼠标、无阻塞模态框。

运行：QT_QPA_PLATFORM=offscreen QT_QPA_FONTDIR="C:\\Windows\\Fonts" python smoke_test_v2.py
"""
import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
# 渲染自查必须看得到真实字体：否则 Qt 一个字体族都加载不到、截图全是方框
_FONTDIR = r'C:\Windows\Fonts'
if os.path.isdir(_FONTDIR):
    os.environ.setdefault('QT_QPA_FONTDIR', _FONTDIR)
import sys
import shutil
import tempfile

from PyQt6.QtCore import Qt, QRect, QPoint
from PyQt6.QtGui import QFontDatabase, QFontMetrics
from PyQt6.QtWidgets import QApplication, QPushButton, QWidget, QLabel

app = QApplication(sys.argv)

import database as db

# 启动钩子：先备份再迁移（与 main.py 顺序一致）
db.backup_database()
db.ensure_schema()

import ui_v2.data_api as api
from ui_v2.app_window import MainWindowV2

window = MainWindowV2()
# 注入：确认恒真、提示静默 —— 全程不弹阻塞模态框
for _page in window.pages.values():
    _page.confirm = lambda title, msg: True
    _page.notify = lambda title, msg: None
window.notify = lambda title, msg: None


def page(key):
    return window.pages[key]


def find(obj, name):
    return obj.findChild(QPushButton, name)


if QFontDatabase.families():
    print(f'[OK] 字体库载入 {len(QFontDatabase.families())} 个字体族（截图不会是方框）')
else:
    print('[WARN] 字体库为空 —— 请设 QT_QPA_FONTDIR 指向系统字体目录（如 C:\\Windows\\Fonts）')


# ===================================================================
# 渲染自查工具：几何断言（v2 的排版缺陷都靠这组断言挡住回归）
# ===================================================================
TOL = 1               # 布局取整容差（像素）
CELL_PAD_X = 24       # QTableWidget::item 左右 padding 之和（见 theme.V2_STYLESHEET）


def _abs_rect(child, container):
    """把 child 的几何换算成相对 container 的绝对矩形。"""
    return QRect(child.mapTo(container, QPoint(0, 0)), child.size())


def _intersect(a, b):
    """两矩形在 x / y 方向的实质重叠量（> TOL 才算重叠）。"""
    ox = min(a.right(), b.right()) - max(a.left(), b.left())
    oy = min(a.bottom(), b.bottom()) - max(a.top(), b.top())
    return ox, oy


def _label(w):
    name = w.objectName()
    return f'{name or type(w).__name__}'


def check_container(container, name):
    """断言 container 的直接子控件两两不重叠、且都不越出 container 边界。"""
    kids = [c for c in container.findChildren(
                QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
            if c.isVisible() and c.width() > 0 and c.height() > 0]
    ok = True
    for c in kids:
        r = _abs_rect(c, container)
        if (r.left() < -TOL or r.top() < -TOL
                or r.right() > container.width() + TOL
                or r.bottom() > container.height() + TOL):
            print(f'  [FAIL] {name}：控件越界 {_label(c)} {r.getRect()} '
                  f'超出容器 {container.width()}x{container.height()}')
            ok = False
    for i in range(len(kids)):
        for j in range(i + 1, len(kids)):
            ra, rb = _abs_rect(kids[i], container), _abs_rect(kids[j], container)
            ox, oy = _intersect(ra, rb)
            if ox > TOL and oy > TOL:
                print(f'  [FAIL] {name}：控件重叠 '
                      f'{_label(kids[i])}{ra.getRect()} × {_label(kids[j])}{rb.getRect()} '
                      f'(x 重叠 {ox}px, y 重叠 {oy}px)')
                ok = False
    status = 'OK ' if ok else 'FAIL'
    print(f'  [{status}] {name}：{len(kids)} 个子控件，越界/重叠检查{"通过" if ok else "失败"}')
    return ok


def assert_table_fits(table, name):
    """断言表格列总宽不超过可视宽度 —— 即不会出现横向滚动条。"""
    cols = [table.columnWidth(c) for c in range(table.columnCount())]
    total = sum(cols)
    vp = table.viewport().width()
    hmax = table.horizontalScrollBar().maximum()
    ok = total <= vp + TOL and hmax == 0
    print(f'  [{"OK " if ok else "FAIL"}] {name}：列宽合计 {total} ≤ 可视 {vp}，'
          f'横向滚动条 max={hmax}（列宽 {cols}）')
    return ok, cols, total, vp


def assert_columns_fit(table, name, skip=()):
    """逐列断言「列宽 ≥ 最长（表头 vs 内容）+ 单元格左右 padding」。

    用户反馈「客户名字显示不全，列宽太小了」——固定列配小了 Qt 不会报错，只是默默把
    文字硬切（「¥2,000」→「¥2…」），肉眼不看截图根本发现不了。所以每一列都要有回归线。
    skip 传弹性列（它的宽度由剩余空间决定，另有专门断言）。
    """
    fm = QFontMetrics(table.font())
    ok = True
    for c in range(table.columnCount()):
        if c in skip:
            continue
        texts = [table.horizontalHeaderItem(c).text()]
        for r in range(table.rowCount()):
            it = table.item(r, c)
            if it is not None and it.text():
                texts.append(it.text())
            cw = table.cellWidget(r, c)
            if cw is not None:
                texts.extend(lb.text() for lb in cw.findChildren(QLabel) if lb.text())
        longest = max(texts, key=lambda x: fm.horizontalAdvance(x))
        need = fm.horizontalAdvance(longest) + CELL_PAD_X
        fit = table.columnWidth(c) + TOL >= need
        ok = ok and fit
        print(f'  [{"OK " if fit else "FAIL"}] {name}-{table.horizontalHeaderItem(c).text()}列：'
              f'列宽 {table.columnWidth(c)} ≥ 最长 {longest!r} {fm.horizontalAdvance(longest)}px '
              f'+ padding {CELL_PAD_X} = {need}')
    return ok


# ===================================================================
# A. 真实库：只读断言
# ===================================================================
assert set(window.pages.keys()) == {'overview', 'customers', 'products', 'orders', 'analysis'}
print('[OK] 主窗口与 5 个页面实例化成功')

# A1. objectName 契约
for name in ('nav_overview', 'nav_customers', 'nav_products', 'nav_orders', 'nav_analysis'):
    assert window.findChild(QPushButton, name) is not None, name
assert window.search_box.objectName() == 'topSearch'
assert window.time_chip.objectName() == 'timeRangeChip'
assert window.export_btn.objectName() == 'exportBtn'
assert window.add_btn.objectName() == 'addRecordBtn'
assert window.findChild(type(window.pages['overview'].month_canvas), 'canvas_monthly') is not None
assert window.findChild(type(window.pages['overview'].jade_canvas), 'canvas_jade') is not None
assert window.findChild(type(window.pages['analysis'].share_canvas), 'canvas_share') is not None
assert window.findChild(type(window.pages['analysis'].rep_canvas), 'canvas_repurchase') is not None
assert window.findChild(type(window.pages['analysis'].origin_canvas), 'canvas_origin') is not None
print('[OK] 顶栏/导航/图表 objectName 契约齐备')

# A2. 页面切换 + 行数一致
for key in ('overview', 'customers', 'products', 'orders', 'analysis'):
    window.goto(key)
n_customers = len(db.get_customer_stats())
n_products = len(db.get_product_stats())
n_orders = len(api.orders_detail())
assert page('customers').row_count() == n_customers, (page('customers').row_count(), n_customers)
assert page('products').row_count() == n_products
assert page('orders').row_count() == n_orders
print(f'[OK] 五页切换正常；客户 {n_customers} / 货品 {n_products} / 流水 {n_orders} 行与数据库一致')

# A3. KPI 与 data_api 一致
from ui_v2.components.section import fmt_money
k = api.overview_kpis()
ov = page('overview')
assert ov.kpi_revenue.value_text() == fmt_money(k['revenue']), ov.kpi_revenue.value_text()
assert ov.kpi_customers.value_text() == f"{k['customers']} 位"
assert ov.kpi_products.value_text() == f"{k['products']} 件"
assert ov.kpis()['revenue'] == k['revenue']
print(f"[OK] 概览 KPI：营业额 {ov.kpi_revenue.value_text()} · 客户 {k['customers']} 位 · "
      f"货品 {k['products']} 件 · 近两月 {fmt_money(k['recent_revenue'])}")

# A4. 核心客户与轨迹
core = ov.core_customer()
assert core is not None
assert core['share'] == max(r['占比'] for _, r in api.customer_stats(0).iterrows())
assert len(core['trail']) == core['orders']
print(f"[OK] 核心客户 {core['name']} 占比 {core['share']:.1f}% · {core['orders']} 笔 · "
      f"距今 {core['days']} 天 · 轨迹 {len(core['trail'])} 点")

# A5. 待办 3 项 + 点击跳转（含筛选注入）
todos = ov.todo_items()
assert len(todos) == 3
window.goto('overview')
assert window.pages['overview'].findChild(type(ov.todo_card), 'card_todo') is not None
# 用真实鼠标点击路径驱动：等价于点击第 2 项（沉睡）
row_widget = ov.todo_card.row_widget(1)
assert row_widget is not None and row_widget.objectName() == 'todo_1'
assert row_widget.property('go') == 'customers' and row_widget.property('filter') == 'sleep'
ov.trigger_todo(1)
assert window._current_key == 'customers'
assert page('customers').current_filter() == 'sleep'
sleep_n = api.customer_chip_counts(api.customer_stats(0))['sleep']
assert page('customers').row_count() == sleep_n, (page('customers').row_count(), sleep_n)
print(f"[OK] 待办第 2 项跳转 → 客户页「沉睡」筛选，命中 {sleep_n} 位（与计算值一致）")
# 第 3 项 → 流水页仅亏损
ov.trigger_todo(2)
assert window._current_key == 'orders' and page('orders').loss_only() is True
loss_n = len(api.orders_detail(loss_only=True))
assert page('orders').row_count() == loss_n, (page('orders').row_count(), loss_n)
print(f"[OK] 待办第 3 项跳转 → 流水页「仅亏损」，命中 {loss_n} 条")

# A6. 筛选 chips 真实改变行数（通过真实按钮 click 驱动）
window.goto('customers')
counts = api.customer_chip_counts(api.customer_stats(0))
find(page('customers').chips, 'chip_customers_sleep').click()
assert page('customers').current_filter() == 'sleep'
assert page('customers').row_count() == counts['sleep']
find(page('customers').chips, 'chip_customers_core').click()
assert page('customers').row_count() == counts['core']
find(page('customers').chips, 'chip_customers_all').click()
assert page('customers').row_count() == n_customers
print(f"[OK] 客户页 chips：全部 {counts['all']} / 核心 {counts['core']} / "
      f"活跃 {counts['active']} / 沉睡 {counts['sleep']} —— 点击真实改变行数")

window.goto('products')
pcounts = api.product_chip_counts(api.product_stats())
find(page('products').chips, 'chip_products_stock').click()
assert page('products').row_count() == pcounts['stock']
find(page('products').chips, 'chip_products_noorigin').click()
assert page('products').row_count() == pcounts['noorigin']
find(page('products').chips, 'chip_products_all').click()
assert page('products').row_count() == n_products
print(f"[OK] 货品页 chips：全部 {pcounts['all']} / 在库 {pcounts['stock']} / 已售 {pcounts['sold']} / "
      f"未标玉种 {pcounts['nojade']} / 未标产地 {pcounts['noorigin']}")

window.goto('orders')
find(page('orders').chips, 'chip_orders_loss').click()
assert page('orders').row_count() == loss_n
find(page('orders').chips, 'chip_orders_all').click()
assert page('orders').row_count() == n_orders
print(f"[OK] 流水页 chips：仅亏损 {loss_n} 条 → 全部 {n_orders} 条")

# A7. 时间范围真实重算
window.goto('customers')
base = page('customers').row_count()
window.time_chip.click()                       # 全部 → 近 12 个月
assert window.state.months == 12
assert window.time_chip.text() == '近 12 个月'
r12 = page('customers').row_count()
expected12 = int((api.customer_stats(12)['单数'] > 0).sum())
assert r12 == expected12, (r12, expected12)
o12 = len(api.orders_detail(months=12))
window.goto('orders')
assert page('orders').row_count() == o12, (page('orders').row_count(), o12)
print(f"[OK] 时间范围「近 12 个月」：客户 {base} → {r12} 位，流水 {n_orders} → {o12} 条（与查询一致）")
window.time_chip.click(); window.time_chip.click(); window.time_chip.click()  # 回到全部
assert window.state.months == 0
window.goto('customers')
assert page('customers').row_count() == n_customers
print('[OK] 时间范围循环回到「全部时间」，客户行数复原')

# A8. 全局搜索跨三页
window.state.set_search('')  # 先清空
window.goto('customers')
page('customers').apply_search('000001')
assert '000001' in page('customers').visible_ids(), page('customers').visible_ids()
# 流水页搜索走 keyword（字面量、全文本列并集），不是 customer_id 精确过滤：
# 搜 '000001' 会同时命中「客户ID=000001」的 4 条 + 「序号=000001」的 1 条 = 5 条。
# 期望值必须用同一口径，否则是断言写错而非功能错。
c_orders = len(api.orders_detail(keyword='000001'))
window.goto('orders')
assert page('orders').row_count() == c_orders, (page('orders').row_count(), c_orders)
window.goto('products')
page('products').apply_search('籽料')
assert page('products').row_count() > 0
print(f"[OK] 全局搜索：客户命中 000001；流水命中 {c_orders} 条（含序号命中）；"
      f"货品「籽料」命中 {page('products').row_count()} 件")
window.state.set_search('')

# A8b. 搜索必须是「字面量」语义：% _ \ 不得被当通配符，且三页一致
# （回归防线：流水页曾用 LIKE 无 ESCAPE，搜 '%' 会返回全表，与客户页/货品页不一致）
for wild in ('%', '_', '\\'):
    window.state.set_search(wild)
    for _k in ('customers', 'products', 'orders'):
        page(_k).refresh()
    cc, pp, oo = (page('customers').row_count(),
                  page('products').row_count(),
                  page('orders').row_count())
    assert cc == 0 and pp == 0 and oo == 0, (wild, cc, pp, oo)
    print(f'[OK] 搜索字面量 {wild!r}：客户 {cc} / 货品 {pp} / 流水 {oo}（均 0 —— 未当通配符）')

window.state.set_search('0000')
for _k in ('customers', 'products', 'orders'):
    page(_k).refresh()
assert page('customers').row_count() == len(api.customer_rows(api.customer_stats(0), 0, '0000', 'all'))
assert page('products').row_count() == len(api.product_rows(api.product_stats(), '0000', 'all'))
assert page('orders').row_count() == len(api.orders_detail(keyword='0000'))
print(f"[OK] 搜索「0000」：客户 {page('customers').row_count()} / 货品 {page('products').row_count()} "
      f"/ 流水 {page('orders').row_count()}（三页与 data_api 过滤一致，无通配符场景行为不变）")

window.state.set_search('籽料')
for _k in ('customers', 'products', 'orders'):
    page(_k).refresh()
assert page('products').row_count() == len(api.product_rows(api.product_stats(), '籽料', 'all'))
assert page('orders').row_count() == len(api.orders_detail(keyword='籽料'))
print(f"[OK] 搜索「籽料」：客户 {page('customers').row_count()} / 货品 {page('products').row_count()} "
      f"/ 流水 {page('orders').row_count()}（三页与 data_api 过滤一致）")
window.state.set_search('')

# A9. 详情面板（客户 / 货品）
window.goto('customers')
page('customers').select_customer('000001')
detail = page('customers').current_detail()
assert detail is not None and str(detail['客户ID']) == '000001'
window.goto('products')
first_pid = page('products').visible_ids()[0]
page('products').select_product(first_pid)
assert str(page('products').current_detail()['编号']) == first_pid
print(f"[OK] 详情面板：客户 000001、货品 {first_pid} 切换正常")

# A10. 分析页三组数据
an = page('analysis')
share = an.share_data()
assert share and abs(share[0]['share'] - core['share']) < 1e-6
assert sum(r['count'] for r in an.repurchase_data()) <= n_customers
assert sum(o['count'] for o in an.origin_data()) == n_products
print(f"[OK] 分析页：占比首名 {share[0]['name']} {share[0]['share']:.1f}%；"
      f"复购 {[(r['label'], r['count']) for r in an.repurchase_data()]}；产地合计 {n_products} 件")

# A11. 渲染自查：几何断言（排版缺陷的自动化防线）
# 尺寸必须钉在**应用默认窗口 1280×780**（v3 起用户要求扩大窗口后的默认尺寸）：
# 早期钉 1440×900 时客户表多出 150px，「昵称列被挤到 70px」测不出来；后来默认窗口
# 1152→1280，货品页定 7 列（加产状列、产地移出表格），7 列后 1280 基准下商品名列 200+px，
# 断言基准必须跟随默认窗口走，否则测的是一个用户根本不会用的尺寸。
window.resize(1280, 780)
window.show()
for _ in range(8):
    app.processEvents()

geo_ok = True

window.goto('overview')
for _ in range(4):
    app.processEvents()
for obj_name, label in (
        ('card_core', '概览-核心客户卡片（预警条×成交轨迹条）'),
        ('card_todo', '概览-待处理卡片'),
        ('card_monthly', '概览-月度图表卡片'),
        ('card_jade', '概览-玉种结构卡片')):
    card = window.findChild(QWidget, obj_name)
    assert card is not None, obj_name
    geo_ok &= check_container(card, label)

window.goto('customers')
for _ in range(4):
    app.processEvents()
ctable = page('customers').table
for r in (0, 1):
    cw = ctable.cellWidget(r, 4)
    if cw is not None:
        geo_ok &= check_container(cw, f'客户页-占比单元格 第{r + 1} 行（迷你条×百分比）')

ok_fit, _cols, _tot, _vp = assert_table_fits(ctable, '客户页-表格（防横向滚动）')
geo_ok &= ok_fit

geo_ok &= assert_columns_fit(ctable, '客户页', skip=(1,))

# 昵称列（第 1 列 Stretch）—— 历史缺陷：6 个固定列吃掉 436px，506px 可视宽里只给昵称
# 剩 70px（单元格实宽 46px），14 行里 13 行名字被**硬切**（「Alicia」→「Al」，不是省略号）。
# 两条回归线：① 列宽 ≥ 140（够「5 字名字 + 4 字标签」）
#            ② 被省略号截断的行数 == 0（ElidedLabel 只在真截断时才挂 tooltip）
nick_w = ctable.columnWidth(1)
nick_width_ok = nick_w >= 140
geo_ok &= nick_width_ok
print(f'  [{"OK " if nick_width_ok else "FAIL"}] 客户页-昵称列：列宽 {nick_w} ≥ 140（第一列弹性）')

elided = 0
for r in range(ctable.rowCount()):
    cw = ctable.cellWidget(r, 1)
    if cw is None:
        continue
    labels = cw.findChildren(QLabel)
    if labels and labels[0].toolTip():
        elided += 1
        print(f'    [FAIL] 第 {r + 1} 行昵称被截断：{labels[0].toolTip()} '
              f'（格宽 {cw.width()}px）')
geo_ok &= (elided == 0)
print(f'  [{"OK " if elided == 0 else "FAIL"}] 客户页-昵称列：{ctable.rowCount()} 行中 '
      f'{elided} 行被省略号截断（要求 0）')

window.goto('products')
for _ in range(4):
    app.processEvents()
ptable = page('products').table
ok_fit, _cols, _tot, _vp = assert_table_fits(ptable, '货品页-表格（防横向滚动）')
geo_ok &= ok_fit

# 玉种 / 产状 列按内容自适应，其余固定列逐列断言不截断（含「¥2,000 被切成 ¥2…」的回归）
# 产地已移出表格（改在编辑表单与详情面板里看），故列数 7、无产地列。
geo_ok &= assert_columns_fit(ptable, '货品页', skip=(0,))

# 流水页：客户列历史缺陷同客户页（ResizeToContents 不认 QSS 的 12px 单元格 padding，
# 给到 77px 而「邻居家的猫」需要 89px）；货品列弹性，另有不越界断言兜底。
window.goto('orders')
for _ in range(4):
    app.processEvents()
otable = page('orders').table
ok_fit, _cols, _tot, _vp = assert_table_fits(otable, '流水页-表格（防横向滚动）')
geo_ok &= ok_fit
geo_ok &= assert_columns_fit(otable, '流水页', skip=(2,))

# 商品名列（第 0 列 Stretch）必须有真实可读宽度 —— 历史缺陷：它曾是 Stretch 但排在
# 6 个固定列后面，被挤到 ~30px，名字等于看不见（用户反馈「表格没有货品名字」）。
# 110px ≈ 7 个中文字（当前 22 件货品里 21 件完整可见，仅 11 字超长名省略号 + tooltip 兜底）。
name_w = ptable.columnWidth(0)
name_fit = name_w >= 110
geo_ok &= name_fit
print(f'  [{"OK " if name_fit else "FAIL"}] 货品页-商品名列：列宽 {name_w} ≥ 110'
      f'（第一列弹性，历史缺陷回归线）')

assert geo_ok, '几何断言失败（见上方 [FAIL] 明细）'
print('[OK] 几何断言全部通过（不越界 / 不重叠 / 无横向滚动 / 列不截断）')

# A12. 5 页渲染截图（供人工逐张自查）
SHOT_DIR = r'E:\tmp\uiv2shots'
os.makedirs(SHOT_DIR, exist_ok=True)
shots = []
for key in ('overview', 'customers', 'products', 'orders', 'analysis'):
    window.goto(key)
    for _ in range(6):
        app.processEvents()
    shot_path = os.path.join(SHOT_DIR, f'v2-{key}.png')
    window.grab().save(shot_path)
    shots.append(shot_path)
print('[OK] 渲染截图已保存：' + '、'.join(os.path.basename(s) for s in shots) + f' → {SHOT_DIR}')

window.close()
print('\n=== A 段（只读）全部通过 ===\n')


# ===================================================================
# B. 临时库副本：写路径端到端
# ===================================================================
tmp = tempfile.mkdtemp(prefix='v2db_')
tmp_db = os.path.join(tmp, 'customer.db')
shutil.copyfile(db.DB_PATH, tmp_db)
orig_db_path = db.DB_PATH
db.DB_PATH = tmp_db

import image_store
orig_images_root = image_store.get_images_root
images_tmp = os.path.join(tmp, 'images')
image_store.get_images_root = lambda: images_tmp

try:
    cpage = page('customers')
    ppage = page('products')
    opage = page('orders')
    window.goto('customers')

    # B1. 新增客户
    before = cpage.row_count()
    new_cid = db.get_next_id('客户表')
    assert cpage.save_new_customer({'昵称': '测试客户V2', '性别': '男', '出生时间': None, '备注': ''}) is True
    assert cpage.row_count() == before + 1, (cpage.row_count(), before)
    assert new_cid in db.get_all_customers()['id'].astype(str).tolist()
    print(f'[OK] 新增客户 {new_cid}：行数 {before} → {cpage.row_count()}，已入库')

    # B2. 编辑客户
    assert cpage.save_edit_customer(new_cid, {'昵称': '测试客户V2改', '性别': '女',
                                              '出生时间': None, '备注': '备注V2'}) is True
    row = db.get_all_customers()
    row = row[row['id'].astype(str) == new_cid].iloc[0]
    assert row['昵称'] == '测试客户V2改' and int(row['性别']) == 0
    print(f'[OK] 编辑客户 {new_cid}：昵称/性别已更新')

    # B3. 新增货品
    window.goto('products')
    p_before = ppage.row_count()
    new_pid = db.get_next_id('商品表')
    assert ppage.save_new_product({'商品名': '测试货品V2', '价格': 100.0, '成本每件': 60.0,
                                   '库存': 10, '置办时间': None, '玉种': '籽料',
                                   '产地': '若羌', '克重': 12.5, '备注': ''}) is True
    assert ppage.row_count() == p_before + 1
    print(f'[OK] 新增货品 {new_pid}：库存 10，售价 100，成本 60')

    def stock(code):
        conn = db.get_connection()
        v = conn.execute('SELECT 库存 FROM 商品表 WHERE 消费商品编号=?', (code,)).fetchone()[0]
        conn.close()
        return int(v)

    # B4. 记一笔（新增流水）→ 扣库存 + 写快照
    window.goto('orders')
    o_before = opage.row_count()
    assert opage.save_new_order({'id': new_cid, '消费商品编号': new_pid, '消费商品个数': 2,
                                 '消费时间': '2026-09-10', '备注': ''}) is True
    assert stock(new_pid) == 8, stock(new_pid)
    assert opage.row_count() == o_before + 1
    print(f'[OK] 记一笔：库存 10 → {stock(new_pid)}（扣减 2），流水 +1')

    # B5. 库存不足被拒
    assert opage.save_new_order({'id': new_cid, '消费商品编号': new_pid, '消费商品个数': 99,
                                 '消费时间': '2026-09-10', '备注': ''}) is False
    assert stock(new_pid) == 8
    print('[OK] 库存不足被拒（未扣减）')

    # B6. 亏损提示可注入
    loss_pid = db.get_next_id('商品表')
    assert ppage.save_new_product({'商品名': '亏损货V2', '价格': 50.0, '成本每件': 80.0,
                                   '库存': 3, '置办时间': None, '玉种': '', '产地': '',
                                   '克重': 0, '备注': ''}) is True
    calls = []
    opage.confirm = lambda t, m: (calls.append(t), True)[1]
    assert opage.save_new_order({'id': new_cid, '消费商品编号': loss_pid, '消费商品个数': 1,
                                 '消费时间': '2026-09-11', '备注': ''}) is True
    assert calls and calls[-1] == '亏损提示', calls
    opage.confirm = lambda t, m: True
    print(f'[OK] 亏损单触发可注入确认「{calls[-1]}」并按确认放行')

    # B7. 编辑流水（改数量）→ 差额调库存
    od = api.orders_detail()
    target = od[(od['商品编号'].astype(str) == new_pid) & (od['数量'].astype(int) == 2)]
    assert not target.empty
    seq = str(target.iloc[0]['序号'])
    row = opage._row_by_seq(seq)
    opage.save_edit_order(seq, row, {'id': str(row['客户ID']), '消费商品编号': str(row['商品编号']),
                                     '消费商品个数': 1, '消费时间': '2026-09-10', '备注': ''})
    assert stock(new_pid) == 9, stock(new_pid)
    print(f'[OK] 编辑流水 {seq}：数量 2 → 1，库存回补到 {stock(new_pid)}')

    # B8. 删除流水 → 回补库存
    opage.delete_order(seq)
    assert stock(new_pid) == 10, stock(new_pid)
    print(f'[OK] 删除流水 {seq}：库存回补到 {stock(new_pid)}')

    # B9. 图片挂载（无 QFileDialog）
    from PIL import Image
    src_img = os.path.join(tmp, 'sample.jpg')
    Image.new('RGB', (1600, 1200), (120, 160, 140)).save(src_img, 'JPEG')
    window.goto('products')
    ppage.select_product(new_pid)
    assert ppage.attach_image(src_img, new_pid) is True
    conn = db.get_connection()
    imgs = conn.execute('SELECT 图片 FROM 商品表 WHERE 消费商品编号=?', (new_pid,)).fetchone()[0]
    conn.close()
    assert imgs and imgs.split(',')[0].endswith('.jpg')
    assert os.path.exists(image_store.main_image_path(new_pid, imgs.split(',')[0]))
    print(f'[OK] 图片挂载：{imgs} 已落盘 {image_store.get_product_dir(new_pid)}')

    # B10. 删除货品 + 停用客户（软删除：流水永久保留）
    assert ppage.delete_product(new_pid) is True
    assert new_pid not in db.get_all_products()['消费商品编号'].astype(str).tolist()
    assert not os.path.isdir(image_store.get_product_dir(new_pid))
    window.goto('customers')
    orders_of_new = len(api.orders_detail(customer_id=new_cid))
    assert orders_of_new >= 1, 'B 段此前应已为该客户记过账'
    assert cpage.disable_customer(new_cid) is True
    assert new_cid not in cpage.visible_ids(), '停用后默认视图应不再显示'
    assert len(api.orders_detail(customer_id=new_cid)) == orders_of_new, '停用不得动流水'
    all_c = db.get_all_customers()
    flag = int(all_c[all_c['id'].astype(str) == new_cid]['已停用'].iloc[0])
    assert flag == 1, '停用后 已停用 应为 1'
    assert cpage.enable_customer(new_cid) is True
    assert int(db.get_all_customers()[
        db.get_all_customers()['id'].astype(str) == new_cid]['已停用'].iloc[0]) == 0
    print('[OK] 停用/恢复客户（软删除）：流水一条不丢，可从「已停用」恢复')

    # B11. 导出 Excel（路径可注入，不弹 QFileDialog）
    xlsx = os.path.join(tmp, 'export.xlsx')
    window.export_path_override = xlsx
    assert window.export_data() is True
    assert os.path.exists(xlsx)
    import openpyxl
    wb = openpyxl.load_workbook(xlsx)
    assert len(wb.sheetnames) == 6, wb.sheetnames
    print(f'[OK] 导出 Excel：{len(wb.sheetnames)} 个 sheet {wb.sheetnames}')
finally:
    db.DB_PATH = orig_db_path
    image_store.get_images_root = orig_images_root
    shutil.rmtree(tmp, ignore_errors=True)

print('\n=== B 段（写路径）全部通过 ===')
print('\n*** smoke_test_v2 全部通过 ***')
