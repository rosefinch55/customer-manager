# -*- coding: utf-8 -*-
"""test_soft_delete：停用客户（软删除）端到端契约。

覆盖主理人两条口径硬规则 + 设计文档 §6.3/§6.4 的 UI 契约：
- Rule 1 金额看全量账、计数看当前客户：停用后所有金额逐分不变；概览
  「成交客户 / 近 30 天活跃 / 沉睡」与待办 N 值排除停用客户；点击待办跳转后
  目标页行数与待办数字完全一致。
- Rule 2 搜索要能搜到停用客户：客户页搜索框关键词非空时必须命中已停用客户。
- 核心客户停用标记（tag_core_disabled + 数字不变 + 待办副标题）。
- 流水页「已停用」标签、下单下拉排除停用客户（编辑时补回原客户）。
"""
import pytest
from PyQt6.QtWidgets import QLabel

import database as db
from ui_v2 import data_api
from . import _helpers as H


def _pump(app, n=3):
    for _ in range(n):
        app.processEvents()


def _a_customer_with_orders():
    """返回一个有流水的客户 id（优先非核心第一名，避免动到核心客户）。"""
    rows = H.compute_customer_rows(show_disabled=True)
    with_orders = [r for r in rows if r['单数'] > 0]
    assert with_orders
    with_orders.sort(key=lambda r: -r['累计消费'])
    return str(with_orders[-1]['客户ID'])


def _report_snapshot():
    """全量金额快照：三总额 + 月度 + 客户消费统计 + 逐笔流水分项合计。"""
    pv = db.get_profit_view()
    monthly = db.get_monthly_summary()
    summary = db.get_customer_order_summary()
    orders = H.compute_orders()
    return {
        'profit_view': [(str(r['客户ID']), round(float(r['总消费金额']), 6),
                         round(float(r['总成本金额']), 6), round(float(r['盈利金额']), 6))
                        for _, r in pv.iterrows()],
        'monthly': [(str(r['月份']), round(float(r['营业额']), 6), round(float(r['利润']), 6))
                    for _, r in monthly.iterrows()],
        'summary': [(str(r['客户ID']), int(r['消费次数']), round(float(r['总消费额']), 6))
                    for _, r in summary.iterrows()],
        'orders_n': len(H.raw_orders()),
        'orders_sum': round(sum(o['小计'] for o in orders), 6),
        'orders_cost_sum': round(sum(o['成本小计'] for o in orders), 6),
    }


# ==========================================================================
# Rule 1：金额看全量账，计数看当前客户
# ==========================================================================
def test_disable_preserves_all_reports(win, qt_app):
    """停用有流水的客户后：所有报表金额/行数逐分不变、流水一条不丢。"""
    win.goto('customers')
    cpage = win.pages['customers']
    cid = _a_customer_with_orders()

    before = _report_snapshot()
    assert cpage.disable_customer(cid) is True
    after = _report_snapshot()

    assert after['orders_n'] == before['orders_n'], '停用不得删除流水'
    assert after['orders_sum'] == before['orders_sum'], '停用后营业额必须逐分不变'
    assert after['orders_cost_sum'] == before['orders_cost_sum'], '停用后成本必须逐分不变'
    assert after['profit_view'] == before['profit_view'], '盈利分析逐客户金额必须不变'
    assert after['monthly'] == before['monthly'], '月度报表必须不变'
    assert after['summary'] == before['summary'], '客户消费统计必须不变'
    # 导出：客户表 sheet 行数不变（Q4：导出不排除停用客户）
    assert len(db.get_all_customers()) == len(H.raw_customers())
    # 恢复后一切照旧
    assert cpage.enable_customer(cid) is True
    assert _report_snapshot() == before, '恢复后报表必须与最初完全一致'
    print(f'[OK] Rule 1（金额）：停用客户 {cid} 前后 营业额 {before["orders_sum"]} / '
          f'流水 {before["orders_n"]} 条 / 盈利分析·月度·客户统计 逐分不变，恢复后亦然')


def test_rule1_counts_exclude_disabled_and_todo_exact_match(win, qt_app):
    """Rule 1（计数）：停用后 概览 KPI 客户计数与待办 N 值排除停用客户；
    且每个数字型待办点击跳转后，目标页行数 == 待办数字（完全一致）。"""
    win.goto('overview')
    ov = win.pages['overview']

    k0 = ov.kpis()
    todos0 = ov.todo_items()
    assert int(todos0[1]['n']) == k0['dormant'], (todos0[1]['n'], k0['dormant'])

    cid = _a_customer_with_orders()
    win.pages['customers'].disable_customer(cid)
    _pump(qt_app)

    # 概览刷新后：金额不变、计数 -1（成交客户/活跃/沉睡 中命中的那些）
    win.goto('overview')
    _pump(qt_app)
    k1 = ov.kpis()
    assert k1['revenue'] == pytest.approx(k0['revenue']), '停用不得改变营业额'
    assert k1['customers'] == k0['customers'] - 1, '成交客户计数应排除停用客户'
    exp = H.compute_kpis()
    assert k1['customers'] == exp['customers']
    assert k1['active30'] == exp['active30']
    assert k1['dormant'] == exp['dormant']

    # 待办 N 值 == 点击跳转后的目标页行数（精确一致）
    todos1 = ov.todo_items()
    counts = H.customer_chip_counts(0)
    assert todos1[1]['n'] == str(counts['sleep']), (todos1[1]['n'], counts['sleep'])
    row = ov.todo_card.row_widget(1)
    row.clicked.emit()
    _pump(qt_app)
    assert win._current_key == 'customers'
    assert win.pages['customers'].current_filter() == 'sleep'
    assert win.pages['customers'].row_count() == int(todos1[1]['n']), (
        '沉睡待办点击后行数必须等于待办数字')
    # 亏损单待办同理
    win.goto('overview')
    _pump(qt_app)
    loss_n = int(ov.todo_items()[2]['n'])
    ov.todo_card.row_widget(2).clicked.emit()
    _pump(qt_app)
    assert win.pages['orders'].loss_only() is True
    assert win.pages['orders'].row_count() == loss_n, '亏损待办点击后行数必须等于待办数字'
    print(f'[OK] Rule 1（计数）：成交客户 {k0["customers"]}→{k1["customers"]}（排除停用）；'
          f'沉睡待办 n={todos1[1]["n"]} == 点击后行数；亏损待办 n={loss_n} == 点击后行数')


# ==========================================================================
# Rule 2：搜索要能搜到停用客户
# ==========================================================================
def test_rule2_search_finds_disabled_customer(win, qt_app):
    """停用一位客户后，客户页搜索框按昵称搜索必须能命中（Rule 2 方案 a）。"""
    win.goto('customers')
    cpage = win.pages['customers']
    rows = H.compute_customer_rows()
    assert rows
    cid = str(rows[0]['客户ID'])
    name = rows[0]['昵称']
    assert name, '测试前提：客户有昵称'

    # 停用前：搜索能命中
    win.search_box.setText(name)
    _pump(qt_app)
    assert cid in cpage.visible_ids(), '停用前搜索应命中'

    # 停用后：默认视图不显示，但**搜索仍必须命中**
    assert cpage.disable_customer(cid) is True
    win.search_box.setText('')
    _pump(qt_app)
    assert cid not in cpage.visible_ids(), '停用后默认视图应隐藏'
    win.search_box.setText(name)
    _pump(qt_app)
    assert cid in cpage.visible_ids(), 'Rule 2：搜索必须能搜到停用客户'
    assert cpage.row_count() >= 1
    # 详情里能看到「已停用」状态，且可恢复
    cpage.select_customer(cid)
    d = cpage.current_detail()
    assert d is not None and int(d.get('已停用', 0)) == 1
    assert cpage.enable_customer(cid) is True
    win.search_box.setText('')
    _pump(qt_app)
    assert cid in cpage.visible_ids(), '恢复后默认视图应重新可见'
    print(f'[OK] Rule 2（搜索）：停用客户「{name}」默认视图隐藏，但按昵称搜索仍命中并可恢复')


# ==========================================================================
# 核心客户停用标记（补充点 A / Q7）
# ==========================================================================
def test_core_customer_disabled_marker(win, qt_app):
    """核心客户被停用：卡片照旧显示、数字不变、挂 tag_core_disabled；待办副标题补「（已停用）」。"""
    win.goto('overview')
    ov = win.pages['overview']
    core0 = ov.core_customer()
    assert core0 is not None
    cid = core0['id']

    win.pages['customers'].disable_customer(cid)
    _pump(qt_app)
    win.goto('overview')
    _pump(qt_app)

    core1 = ov.core_customer()
    assert core1['id'] == cid, '核心客户停用后不得换人'
    assert core1['已停用'] == 1
    for k in ('orders', 'amount', 'share', 'days'):
        assert core1[k] == core0[k], f'核心客户 {k} 数字必须不变'
    tag = ov.findChild(QLabel, 'tag_core_disabled')
    assert tag is not None and tag.text() == '已停用', '概览核心客户卡应挂「已停用」标记'
    todos = ov.todo_items()
    assert '（已停用）' in todos[0]['sub'], todos[0]['sub']
    # 待办点击 → 核心视图行数 == 1（核心筛选含停用的那一位）
    ov.todo_card.row_widget(0).clicked.emit()
    _pump(qt_app)
    assert win.pages['customers'].current_filter() == 'core'
    assert win.pages['customers'].row_count() == 1, '核心待办点击后应恰好看到核心客户 1 行'
    win.pages['customers'].enable_customer(cid)
    _pump(qt_app)
    print(f'[OK] 核心客户停用标记：{core1["name"]} 照旧显示（{core1["share"]:.1f}% 不变）、'
          f'tag_core_disabled 就位、待办副标题带（已停用）、点击后核心视图恰好 1 行')


# ==========================================================================
# 流水页标记 + 下单下拉排除停用客户（Q3）
# ==========================================================================
def test_orders_page_marks_disabled_customer(win, qt_app):
    """停用客户的流水照常显示，客户列昵称后挂「已停用」小标签。"""
    win.goto('orders')
    opage = win.pages['orders']
    cid = _a_customer_with_orders()
    seqs_of_cid = [str(o['序号']) for o in H.compute_orders(customer_id=cid)]
    assert seqs_of_cid

    win.pages['customers'].disable_customer(cid)
    win.goto('orders')
    _pump(qt_app)
    visible = opage.visible_seqs()
    target = [s for s in seqs_of_cid if s in visible]
    assert target, '停用客户的流水必须照常显示'
    row_idx = visible.index(target[0])
    cell = opage.table.cellWidget(row_idx, 1)
    assert cell is not None, '客户列应为带标签的单元格控件'
    texts = [l.text() for l in cell.findChildren(QLabel)]
    assert '已停用' in texts, f'客户列应挂「已停用」标签，实际 {texts}'
    # 金额口径不变
    od = data_api.orders_detail(customer_id=cid)
    assert abs(float(od['小计'].sum())
               - sum(o['小计'] for o in H.compute_orders(customer_id=cid))) < 1e-6
    win.pages['customers'].enable_customer(cid)
    print(f'[OK] 流水页标记：客户 {cid} 的 {len(target)} 条流水照常显示并挂「已停用」标签')


def test_order_dropdown_excludes_disabled_customer(win, qt_app):
    """下单下拉排除停用客户（Q3）；编辑既有流水时原客户（已停用）被补回并标注。"""
    win.goto('orders')
    opage = win.pages['orders']
    cid = _a_customer_with_orders()

    # 停用前在下拉里
    opts = {v for _t, v in opage._order_fields()[0][2]}
    assert cid in opts

    win.pages['customers'].disable_customer(cid)
    # 新增表单：下拉不含停用客户
    opts = {v for _t, v in opage._order_fields()[0][2]}
    assert cid not in opts, '停用客户不应出现在下单客户下拉'
    # 编辑表单：原客户被临时补回并标注「已停用」
    seq = str(H.compute_orders(customer_id=cid)[0]['序号'])
    fields = opage._order_fields(keep_customer_id=cid)
    labels = {v: t for t, v in fields[0][2]}
    assert cid in labels and '已停用' in labels[cid], (cid, labels.get(cid))
    win.pages['customers'].enable_customer(cid)
    print('[OK] 下单下拉（Q3）：停用客户被排除；编辑其既有流水时补回并标注「已停用」')
