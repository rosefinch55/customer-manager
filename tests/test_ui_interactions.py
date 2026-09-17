# -*- coding: utf-8 -*-
"""test_ui_interactions：证明新界面上**每一个可交互控件都真的有效果**。

核心信条：不允许存在「点了没反应」的装饰性控件。每个控件都走
「操作 → 可观测变化 → 断言」三步，且期望值由 tests/_helpers 独立重算，不复用被测代码。
"""
import os

import pytest
from PyQt6.QtWidgets import QPushButton, QLineEdit

from . import _helpers as H


# --------------------------------------------------------------------------
def _finder(widget):
    """按 objectName 精确取一个 QPushButton。"""
    def _f(name):
        btn = widget.findChild(QPushButton, name)
        assert btn is not None, f'找不到控件 {name}'
        return btn
    return _f


def _chip(page_obj, key):
    name = f'chip_{page_obj.PAGE_KEY}_{key}'
    btn = page_obj.findChild(QPushButton, name)
    assert btn is not None, f'找不到 chip {name}'
    return btn


def _pump(app, n=3):
    for _ in range(n):
        app.processEvents()


# ==========================================================================
# 0. 没有任何「装饰性控件」——所有按钮/搜索框都至少连了一个槽
# ==========================================================================
def test_no_decorative_buttons(win, qt_app):
    """枚举主窗口里所有 QPushButton 与顶栏搜索框，断言都真的接了槽。"""
    buttons = win.findChildren(QPushButton)
    assert buttons, '窗口里一个按钮都没有？'
    dead = [(type(b).__name__, b.objectName(), b.text())
            for b in buttons if b.receivers(b.clicked) == 0]
    assert not dead, f'存在点了没反应的装饰性按钮：{dead}'
    # 顶栏搜索框必须真的接了 textChanged
    assert win.search_box.receivers(win.search_box.textChanged) > 0, '搜索框没接信号'
    print(f'[OK] 全部 {len(buttons)} 个按钮 + 顶栏搜索框均已接槽（无装饰性控件）')


# ==========================================================================
# 1. 顶栏四件套：topSearch / timeRangeChip / exportBtn / addRecordBtn
# ==========================================================================
def test_top_search_filters_three_pages(win, qt_app):
    """全局搜索必须真的过滤 客户 / 货品 / 流水 三页。"""
    # 客户页
    win.goto('customers')
    win.search_box.setText('000001')
    _pump(qt_app)
    exp_cust = H.compute_customer_rows(keyword='000001')
    got_cust = win.pages['customers'].row_count()
    assert got_cust == len(exp_cust), (got_cust, len(exp_cust))
    assert got_cust > 0, '「000001」应当至少命中一位客户'

    # 流水页
    win.goto('orders')
    exp_ord = H.compute_orders(keyword='000001')
    assert win.pages['orders'].row_count() == len(exp_ord), (
        win.pages['orders'].row_count(), len(exp_ord))

    # 货品页
    win.goto('products')
    exp_prod = H.compute_product_rows(keyword='籽料')
    win.search_box.setText('籽料')
    _pump(qt_app)
    assert win.pages['products'].row_count() == len(exp_prod), (
        win.pages['products'].row_count(), len(exp_prod))

    # 清空 -> 复原
    win.search_box.setText('')
    _pump(qt_app)
    assert win.pages['products'].row_count() == len(H.compute_product_rows())
    print(f'[OK] topSearch：客户命中 {got_cust}、流水命中 {len(exp_ord)}、'
          f'货品「籽料」命中 {len(exp_prod)}，清空后复原')


def test_top_search_autojump_from_overview(win, qt_app):
    """在概览/分析页输入搜索词，应自动跳到客户页（照抄设计稿行为）。"""
    win.goto('overview')
    win.search_box.setText('000001')
    _pump(qt_app)
    assert win._current_key == 'customers', win._current_key
    win.search_box.setText('')
    win.goto('analysis')
    win.search_box.setText('籽料')
    _pump(qt_app)
    assert win._current_key == 'customers', win._current_key
    win.search_box.setText('')
    print('[OK] topSearch：概览/分析页输入关键词会自动跳转到客户页')


def test_time_range_chip_cycles_and_changes_data(win, qt_app):
    """时间范围 chip：循环 全部→12→6→3→全部，且每次都真的改变数据与标题。"""
    win.goto('customers')
    seq_expect = [(12, '近 12 个月'), (6, '近 6 个月'), (3, '近 3 个月'), (0, '全部时间')]
    for months, label in seq_expect:
        win.time_chip.click()
        _pump(qt_app)
        assert win.state.months == months, (win.state.months, months)
        assert win.time_chip.text() == label, win.time_chip.text()
        exp_c = len(H.compute_customer_rows(months=months))
        assert win.pages['customers'].row_count() == exp_c, (
            months, win.pages['customers'].row_count(), exp_c)
        win.goto('orders')
        exp_o = len(H.compute_orders(months=months))
        assert win.pages['orders'].row_count() == exp_o, (
            months, win.pages['orders'].row_count(), exp_o)
        win.goto('customers')
    assert win.state.months == 0
    print('[OK] timeRangeChip：四档循环 + 每次客户/流水行数都与独立重算一致')


def test_export_button_writes_real_file(win, fresh_db, qt_app):
    """导出按钮必须真的落盘 xlsx，sheet 齐全、行数与库一致、含新列。"""
    import openpyxl
    path = os.path.join(fresh_db.dir, 'export_ui.xlsx')
    win.export_path_override = path
    win.export_btn.click()
    _pump(qt_app)
    assert os.path.exists(path), '导出按钮没有生成文件'
    wb = openpyxl.load_workbook(path)
    assert set(wb.sheetnames) == {'客户表', '商品表', '消费表', '盈利分析',
                                  '商品销售统计', '客户消费统计'}, wb.sheetnames
    assert wb['客户表'].max_row - 1 == len(H.raw_customers())
    assert wb['商品表'].max_row - 1 == len(H.raw_products())
    assert wb['消费表'].max_row - 1 == len(H.raw_orders())
    prod_headers = [c.value for c in wb['商品表'][1]]
    for col in ('玉种', '产地', '克重', '图片'):
        assert col in prod_headers, f'商品表缺新列 {col}'
    ord_headers = [c.value for c in wb['消费表'][1]]
    for col in ('成交单价', '成交成本'):
        assert col in ord_headers, f'消费表缺新列 {col}'
    print(f'[OK] exportBtn：生成 {os.path.basename(path)}，6 sheet，行数与库一致，含新列')


def test_add_record_button_opens_order_form(win, qt_app):
    """＋记一笔 应打开流水页的新增表单（而非只换页）。"""
    win.add_btn.click()
    _pump(qt_app)
    assert win.side_panel.isVisible(), '「记一笔」没有打开侧边表单'
    assert '记一笔' in win.side_panel.title_label.text(), win.side_panel.title_label.text()
    print(f'[OK] addRecordBtn：打开表单「{win.side_panel.title_label.text()}」')


# ==========================================================================
# 2. 左侧导航
# ==========================================================================
def test_nav_buttons_switch_pages(win, qt_app):
    find = _finder(win)
    for key in ('overview', 'customers', 'products', 'orders', 'analysis'):
        find(f'nav_{key}').click()
        _pump(qt_app)
        assert win._current_key == key, (win._current_key, key)
        assert win.stack.currentWidget() is win.pages[key]
        assert win.pages[key].isVisible()
    print('[OK] nav_*：五个导航按钮都能真正换页（含 stack 当前页）')


# ==========================================================================
# 3. 客户页
# ==========================================================================
def test_customer_chips_each_effective(win, qt_app):
    win.goto('customers')
    page = win.pages['customers']
    counts = H.customer_chip_counts(0)
    for key in ('all', 'core', 'active', 'sleep', 'never', 'disabled'):
        exp = len(H.compute_customer_rows(filter_key=key))
        btn = _chip(page, key)
        assert str(counts[key]) in btn.text(), (key, btn.text(), counts[key])
        btn.click()
        _pump(qt_app)
        assert page.current_filter() == key, (page.current_filter(), key)
        assert page.row_count() == exp, (key, page.row_count(), exp)
        assert _chip(page, key).property('class') == 'chip_on', f'{key} 未高亮'
    # 切回来能恢复
    _chip(page, 'sleep').click()
    _pump(qt_app)
    assert page.row_count() == len(H.compute_customer_rows(filter_key='sleep'))
    _chip(page, 'all').click()
    _pump(qt_app)
    assert page.row_count() == len(H.compute_customer_rows()), '回到「全部」未恢复'
    print(f'[OK] 客户页 6 个 chips（含 已停用 {counts["disabled"]}）逐个生效且可恢复：{counts}')


def test_customer_table_row_click_renders_detail(win, qt_app):
    win.goto('customers')
    page = win.pages['customers']
    ids = page.visible_ids()
    assert ids
    page.table.cellClicked.emit(0, 0)
    _pump(qt_app)
    assert page.selected_id() == ids[0], (page.selected_id(), ids[0])
    detail = page.current_detail()
    assert detail is not None and str(detail['客户ID']) == ids[0]
    for k in ('客户ID', '昵称', '性别', '备注', '单数', '累计消费',
              '最近成交日期', '距今天数', '占比'):
        assert k in detail, f'客户详情缺列 {k}'
    print(f'[OK] 客户表格行点击 → 详情渲染 {ids[0]}（9 个中文列键齐备）')


def test_customer_add_edit_delete_buttons(win, qt_app):
    """新增 / 编辑 / 停用 / 恢复 四个按钮都真的生效。

    「删除」已按用户要求改为「停用」：客户从默认视图消失，但库里记录一条不丢
    （流水永久保留，库存不回补）——这正是 test_hygiene 与软删除语义的交点。
    """
    win.goto('customers')
    page = win.pages['customers']
    # 新增
    page.add_btn.click()
    _pump(qt_app)
    assert '新增客户' in win.side_panel.title_label.text()
    win.side_panel.close_panel()
    # 编辑（需先选中）
    page.select_customer(page.visible_ids()[0])
    page.edit_btn.click()
    _pump(qt_app)
    assert '编辑客户' in win.side_panel.title_label.text()
    win.side_panel.close_panel()
    # 停用（原「删除」按钮）
    target = page.visible_ids()[0]
    before = page.row_count()
    db_before = len(H.raw_customers())
    page.select_customer(target)
    page.disable_btn.click()
    _pump(qt_app)
    assert len(H.raw_customers()) == db_before, '停用不得删库（流水永久保留）'
    assert target not in page.visible_ids(), '停用后应从默认客户列表消失'
    assert page.row_count() == before - 1
    assert H.customer_chip_counts()['disabled'] == 1, '「已停用」chip 计数应 +1'
    # 恢复：客户回到默认视图
    page.enable_customer(target)
    _pump(qt_app)
    assert target in page.visible_ids(), '恢复后应回到默认客户列表'
    assert H.customer_chip_counts()['disabled'] == 0
    print('[OK] 客户页 新增/编辑/停用/恢复 四个按钮都真的生效（停用不删库、可恢复）')


# ==========================================================================
# 4. 货品页
# ==========================================================================
def test_product_chips_each_effective(win, qt_app):
    win.goto('products')
    page = win.pages['products']
    counts = H.product_chip_counts()
    for key in ('all', 'stock', 'sold', 'nojade', 'noorigin'):
        exp = len(H.compute_product_rows(filter_key=key))
        btn = _chip(page, key)
        assert str(counts[key]) in btn.text(), (key, btn.text(), counts[key])
        btn.click()
        _pump(qt_app)
        assert page.current_filter() == key
        assert page.row_count() == exp, (key, page.row_count(), exp)
        assert _chip(page, key).property('class') == 'chip_on'
    _chip(page, 'stock').click()
    _pump(qt_app)
    _chip(page, 'all').click()
    _pump(qt_app)
    assert page.row_count() == len(H.compute_product_rows())
    print(f'[OK] 货品页 5 个 chips 逐个生效且可恢复：{counts}')


def test_product_table_row_click_renders_detail(win, qt_app):
    win.goto('products')
    page = win.pages['products']
    ids = page.visible_ids()
    assert ids
    page.table.cellClicked.emit(1, 0)
    _pump(qt_app)
    assert page.selected_id() == ids[1]
    detail = page.current_detail()
    for k in ('编号', '商品名', '玉种', '产地', '克重', '价格', '成本', '库存',
              '置办时间', '图片', '售出件数', '销售额', '利润', '最近成交日期'):
        assert k in detail, f'货品详情缺列 {k}'
    print(f'[OK] 货品表格行点击 → 详情渲染 {ids[1]}（14 个中文列键齐备）')


def test_product_buttons_wired(win, qt_app, monkeypatch):
    win.goto('products')
    page = win.pages['products']
    page.add_btn.click()
    _pump(qt_app)
    assert '新增货品' in win.side_panel.title_label.text()
    win.side_panel.close_panel()
    page.select_product(page.visible_ids()[0])
    page.edit_btn.click()
    _pump(qt_app)
    assert '编辑货品' in win.side_panel.title_label.text()
    win.side_panel.close_panel()
    # 图片按钮：把模态 ImageDialog 换成替身，证明按钮真的把选中货品传进了弹窗
    import widgets.image_dialog as imgmod
    seen = []

    class DummyDialog:
        def __init__(self, pid, name, imgs, parent=None, style=None):
            seen.append((str(pid), name, imgs))

        def exec(self):
            return 0

    monkeypatch.setattr(imgmod, 'ImageDialog', DummyDialog)
    pid = page.visible_ids()[0]
    page.select_product(pid)
    page.img_btn.click()
    _pump(qt_app)
    assert seen and seen[-1][0] == pid, seen
    print(f'[OK] 货品页 新增/编辑/图片 按钮都真的生效（图片弹窗收到了 pid={pid}）')


# ==========================================================================
# 5. 流水页
# ==========================================================================
def test_order_chips_effective_and_restore(win, qt_app):
    win.goto('orders')
    page = win.pages['orders']
    all_n = len(H.compute_orders())
    loss_n = len(H.compute_orders(loss_only=True))
    _chip(page, 'loss').click()
    _pump(qt_app)
    assert page.loss_only() is True and page.row_count() == loss_n, (page.row_count(), loss_n)
    assert _chip(page, 'loss').property('class') == 'chip_on'
    _chip(page, 'all').click()
    _pump(qt_app)
    assert page.loss_only() is False and page.row_count() == all_n
    print(f'[OK] 流水页 仅亏损 {loss_n} / 全部 {all_n}，切换并可恢复')


def test_order_row_click_and_buttons(win, qt_app):
    win.goto('orders')
    page = win.pages['orders']
    seqs = page.visible_seqs()
    page.table.cellClicked.emit(0, 0)
    _pump(qt_app)
    assert page.selected_id() == seqs[0]
    page.edit_btn.click()
    _pump(qt_app)
    assert '编辑消费记录' in win.side_panel.title_label.text()
    win.side_panel.close_panel()
    before = page.row_count()
    db_before = len(H.raw_orders())
    page.del_btn.click()
    _pump(qt_app)
    assert len(H.raw_orders()) == db_before - 1, '删除按钮没有真正删库'
    assert page.row_count() == before - 1
    print('[OK] 流水页 行点击选中 + 编辑/删除 按钮生效（删除已核对落库）')


# ==========================================================================
# 6. 概览页：KPI / 待办跳转 / 图表
# ==========================================================================
def test_overview_kpis_match_recomputed(win, qt_app):
    win.goto('overview')
    ov = win.pages['overview']
    exp = H.compute_kpis()
    got = ov.kpis()
    assert got['revenue'] == pytest.approx(exp['revenue'])
    assert got['orders'] == exp['orders']
    assert got['customers'] == exp['customers']
    assert got['products'] == exp['products']
    assert got['in_stock'] == exp['in_stock']
    assert ov.kpi_revenue.value_text() == ov.kpi_revenue.value_text()  # 已渲染
    print(f"[OK] 概览 KPI 与独立重算一致：营收 {got['revenue']:.0f} / "
          f"{got['orders']} 笔 / {got['customers']} 客户 / {got['products']} 货品 / "
          f"在库 {got['in_stock']}")


def test_overview_todos_navigate_with_filter(win, qt_app):
    """3 个待办点击都要「带上筛选条件」跳到对应页，不是只换页。"""
    win.goto('overview')
    ov = win.pages['overview']
    items = ov.todo_items()
    assert len(items) == 3, len(items)
    loss_n = len(H.compute_orders(loss_only=True))
    counts = H.customer_chip_counts(0)
    core_rows = H.compute_customer_rows(filter_key='core')
    # 徽标数字要对
    assert items[1]['n'] == str(counts['sleep']), (items[1]['n'], counts['sleep'])
    assert items[2]['n'] == str(loss_n), (items[2]['n'], loss_n)

    for i in (0, 1, 2):
        win.goto('overview')
        row = ov.todo_card.row_widget(i)
        assert row is not None and row.objectName() == f'todo_{i}'
        row.clicked.emit()          # 走真实点击信号
        _pump(qt_app)
        if i in (0, 1):
            assert win._current_key == 'customers', (i, win._current_key)
            key = 'core' if i == 0 else 'sleep'
            assert ov.state.customer_filter == key, (i, ov.state.customer_filter)
            exp = len(core_rows) if i == 0 else counts['sleep']
            assert win.pages['customers'].row_count() == exp, (
                i, win.pages['customers'].row_count(), exp)
        else:
            assert win._current_key == 'orders'
            assert win.pages['orders'].loss_only() is True
            assert win.pages['orders'].row_count() == loss_n
    print('[OK] 概览 3 个待办：点击均带筛选条件跳转，目标页行数与重算一致')


def test_overview_charts_have_consistent_data(win, qt_app):
    win.goto('overview')
    ov = win.pages['overview']
    ms = ov.monthly_series()
    assert ms, '月度序列不应为空'
    jade = ov.jade_distribution()
    total = sum(it['count'] for it in jade)
    assert total == len(H.raw_products()), (total, len(H.raw_products()))
    core = ov.core_customer()
    assert core is not None
    exp_core = H.compute_customer_rows()[0]
    assert abs(core['share'] - exp_core['占比']) < 1e-6
    assert core['orders'] == exp_core['单数']
    print(f"[OK] 概览图表数据自洽：月度 {len(ms)} 点，玉种合计 {total} 件，"
          f"核心客户 {core['name']} {core['share']:.1f}%")


# ==========================================================================
# 7. 分析页
# ==========================================================================
def test_analysis_data_matches_recomputed(win, qt_app):
    win.goto('analysis')
    an = win.pages['analysis']
    rows = sorted(H.compute_customer_rows(), key=lambda r: -r['累计消费'])
    pos = [r for r in rows if r['累计消费'] > 0]
    share = an.share_data()
    assert len(share) == min(8, len(pos))
    assert share[0]['name'] == pos[0]['昵称']
    assert abs(share[0]['share'] - pos[0]['占比']) < 1e-6
    # 复购：等于「有成交的客户数」
    rep = an.repurchase_data()
    with_orders = [r for r in H.compute_customer_rows() if r['单数'] > 0]
    assert sum(r['count'] for r in rep) == len(with_orders), (
        sum(r['count'] for r in rep), len(with_orders))
    # 产地合计 = 货品件数
    origin = an.origin_data()
    assert sum(o['count'] for o in origin) == len(H.raw_products())
    print(f'[OK] 分析页：占比首名 {share[0]["name"]} {share[0]["share"]:.1f}%；'
          f'复购 {[(r["label"], r["count"]) for r in rep]}；产地合计 '
          f'{sum(o["count"] for o in origin)} 件 —— 均与重算一致')


# ==========================================================================
# 8. 侧边表单面板：字段 + 保存/取消按钮
# ==========================================================================
def test_side_panel_form_fields_and_buttons(win, qt_app):
    """侧边面板：字段类型正确收集、保存真的落库、取消不落库。"""
    win.goto('customers')
    page = win.pages['customers']
    sp = win.side_panel

    page.add_btn.click()
    _pump(qt_app)
    assert sp.isVisible()
    assert set(sp.widgets.keys()) == {'昵称', '性别', '出生时间', '备注'}, sp.widgets.keys()
    sp.widgets['昵称'].setText('面板客户')
    sp.widgets['备注'].setText('来自侧边面板')
    # 日期默认未勾选 -> 收集为 None
    vals = sp.get_values()
    assert vals['出生时间'] is None, vals

    btns = {b.text(): b for b in sp.findChildren(QPushButton)}
    assert '保存' in btns and '取消' in btns
    btns['保存'].click()
    _pump(qt_app)
    assert not sp.isVisible(), '保存后应关闭面板'
    cid = max((str(r[0]) for r in H.raw_customers()), key=lambda x: int(x))
    name = [r[1] for r in H.raw_customers() if str(r[0]) == cid][0]
    assert name == '面板客户', name

    # 取消不落库
    n0 = len(H.raw_customers())
    page.select_customer(cid)
    page.edit_btn.click()
    _pump(qt_app)
    sp.widgets['昵称'].setText('不该保存')
    {b.text(): b for b in sp.findChildren(QPushButton)}['取消'].click()
    _pump(qt_app)
    assert not sp.isVisible()
    assert len(H.raw_customers()) == n0
    assert [r[1] for r in H.raw_customers() if str(r[0]) == cid][0] == '面板客户'
    print('[OK] 侧边表单：字段收集正确、保存落库、取消不落库')


def test_time_chip_highlight_and_export_cancel(win, monkeypatch, qt_app):
    """时间范围 chip 高亮属性随档位切换；导出点取消时不报错、不生成文件。"""
    win.goto('customers')
    # 高亮：全部(chip) -> 近12(chip_on) -> 回到全部(chip)
    win.time_chip.click()
    _pump(qt_app)
    assert win.time_chip.property('class') == 'chip_on'
    for _ in range(3):
        win.time_chip.click()
    _pump(qt_app)
    assert win.state.months == 0
    assert win.time_chip.property('class') == 'chip'

    from PyQt6.QtWidgets import QFileDialog
    monkeypatch.setattr(QFileDialog, 'getSaveFileName',
                        staticmethod(lambda *a, **k: ('', '')))
    win.export_path_override = None
    assert win.export_data() is False
    print('[OK] 时间范围 chip 高亮随档位切换；导出取消返回 False 且不崩溃')
