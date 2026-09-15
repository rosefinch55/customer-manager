# -*- coding: utf-8 -*-
"""test_search_semantics：锁定「搜索词三页语义一致」这条修复。

背景（缺陷 #1）：`database.py::get_orders_detail()` 的 keyword 分支曾用
`like = f'%{keyword}%'` + `LIKE ?`（无 ESCAPE），把用户输入的 `%` / `_` 当通配符，
于是同一个关键词在流水页会命中全表，而客户页/货品页（走 `data_api._contains_any`
的 `str.contains(regex=False)` 字面量）命中 0 —— 三页语义不一致。

本模块的断言刻意写成**跨页一致 + 与独立重算一致**（而非写死 0），
这样：① 任何一页退化回 LIKE 通配符语义都会立刻变红；② 将来数据变化也不会误报。
"""
import pytest

import database as db
from . import _helpers as H

# 通配符/转义字符：正确语义下三页应得同一结果（当前数据下均为 0）
WILDCARD_KEYWORDS = ['%', '_', '\\']
# 普通关键词：三页各自命中数应与独立重算一致
NORMAL_KEYWORDS = ['0000', '籽料']


def _pump(app, n=3):
    for _ in range(n):
        app.processEvents()


def _three_counts(win, qt_app, keyword):
    """在顶栏搜索框输入关键词，取客户/货品/流水三页的实际命中数。"""
    win.goto('customers')
    win.search_box.setText(keyword)
    _pump(qt_app)
    counts = {}
    for key in ('customers', 'products', 'orders'):
        win.goto(key)
        _pump(qt_app)
        counts[key] = win.pages[key].row_count()
    win.search_box.setText('')
    _pump(qt_app)
    return counts


def _expected(keyword):
    """独立重算（字面子串语义）三页应有命中数，不复用被测代码。"""
    return {
        'customers': len(H.compute_customer_rows(keyword=keyword)),
        'products': len(H.compute_product_rows(keyword=keyword)),
        'orders': len(H.compute_orders(keyword=keyword)),
    }


# ==========================================================================
# 1. UI 层：通配符关键词三页一致（捕获「流水页退化为 LIKE」）
# ==========================================================================
@pytest.mark.parametrize('kw', WILDCARD_KEYWORDS)
def test_search_wildcards_consistent_across_pages(win, qt_app, kw):
    got = _three_counts(win, qt_app, kw)
    # (1) 同一个词在三页必须得到相同口径的结果（跨页一致性）
    assert got['customers'] == got['products'] == got['orders'], (
        f'关键词 {kw!r} 三页命中不一致（流水页疑似退化为 SQL LIKE 通配符）：{got}')
    # (2) 且与独立重算一致（这组数据下应为 0）
    exp = _expected(kw)
    assert got == exp, f'关键词 {kw!r} 与独立重算不一致：got={got} exp={exp}'


# ==========================================================================
# 2. UI 层：普通关键词三页命中数与独立重算一致（防修复过度）
# ==========================================================================
@pytest.mark.parametrize('kw', NORMAL_KEYWORDS)
def test_search_normal_keyword_matches_recompute(win, qt_app, kw):
    got = _three_counts(win, qt_app, kw)
    exp = _expected(kw)
    assert got == exp, f'关键词 {kw!r}：got={got} exp={exp}'
    # 至少有一页真的命中（确保修复没把匹配能力一起改没）
    assert sum(got.values()) > 0, f'关键词 {kw!r} 三页全 0，匹配能力疑似被破坏'


# ==========================================================================
# 3. 数据层：get_orders_detail 的关键词必须是字面量匹配（不是 LIKE 通配符）
# ==========================================================================
@pytest.mark.parametrize('kw', WILDCARD_KEYWORDS)
def test_orders_keyword_is_literal_in_db(fresh_db, kw):
    total = len(H.raw_orders())
    assert total > 0
    n = len(db.get_orders_detail(keyword=kw))
    expected_n = len(H.compute_orders(keyword=kw))
    assert n == expected_n, (
        f'get_orders_detail(keyword={kw!r}) 返回 {n} 行，字面量语义应为 {expected_n} 行')
    if expected_n != total:
        assert n != total, (
            f'关键词 {kw!r} 命中了全表 {total} 行 —— 退化为 LIKE 通配符（缺陷 #1 复发）')


def test_orders_keyword_literal_but_matching_still_works(fresh_db):
    """字面量语义下，真实存在的词仍要能命中（防修复过度）。"""
    # 取一个真实存在的商品名片段
    name = H.raw_products()[0][1]
    frag = str(name)[:2]
    n = len(db.get_orders_detail(keyword=frag))
    assert n > 0, f'关键词 {frag!r} 应能命中真实货品相关流水'
    # 通配符词不得命中
    assert len(db.get_orders_detail(keyword='%')) == 0
    assert len(db.get_orders_detail(keyword='_')) == 0
