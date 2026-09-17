# -*- coding: utf-8 -*-
"""tests._helpers：独立于被测代码的「期望值重算」工具。

设计原则（QA 独立复算）：这里**不调用** ui_v2.data_api 的任何派生函数，
只从原始表逐行读出后在纯 Python 里重算 单数/累计消费/占比/距今/毛利/筛选计数。
这样若 data_api 或页面算错，断言就会失败——而不会「用被测代码验证被测代码」。

只在需要时 import database（读连接），其余全是标准库。
"""
import calendar
import datetime
import math

import database as db


# --------------------------------------------------------------------------
# 原始行读取（显式列名，避免依赖 v2 新增列以外的语义）
# --------------------------------------------------------------------------
def _rows(sql, params=()):
    conn = db.get_connection()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def raw_customers():
    # 已停用 列在末尾追加：既有按 r[0..3] 取值的调用方不受影响
    return _rows("SELECT id, 昵称, 性别, 备注, 已停用 FROM 客户表")


def customer_disabled_flag(cid):
    """指定客户的 已停用 标志（0/1）；客户不存在返回 None。"""
    for r in raw_customers():
        if str(r[0]) == str(cid):
            return int(r[4] or 0)
    return None


def raw_products():
    # 产状 追加在末尾：既有按 r[0..8] 取值的调用方不受影响
    return _rows(
        "SELECT 消费商品编号, 商品名, 价格, 成本每件, 库存, 玉种, 产地, 克重, 图片, 产状 FROM 商品表")


def raw_orders():
    return _rows(
        "SELECT id, 消费商品编号, 消费商品个数, 序号, 消费时间, 成交单价, 成交成本 FROM 消费表")


def raw_counts():
    return {
        'customers': len(raw_customers()),
        'products': len(raw_products()),
        'orders': len(raw_orders()),
    }


def _num(v, default=0.0):
    if v is None:
        return default
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if math.isnan(f):
        return default
    return f


def _text(v):
    """归一化缺失文本：None/NaN/'' → ''。"""
    if v is None:
        return ''
    if isinstance(v, float) and v != v:
        return ''
    s = str(v)
    return '' if s in ('nan', 'NaT', 'None') else s


# --------------------------------------------------------------------------
# 时间范围：复刻 sqlite date('now','localtime','-N months')
# --------------------------------------------------------------------------
def months_threshold(months, today=None):
    today = today or datetime.date.today()
    y, m = today.year, today.month - int(months)
    while m <= 0:
        m += 12
        y -= 1
    d = min(today.day, calendar.monthrange(y, m)[1])
    return f'{y:04d}-{m:02d}-{d:02d}'


def _contains(text, keyword):
    if not keyword:
        return True
    return str(keyword).lower() in str(text).lower()


# --------------------------------------------------------------------------
# 成交流水（与 get_orders_detail 口径对齐，但独立重算）
# --------------------------------------------------------------------------
def compute_orders(months=0, loss_only=False, keyword='',
                   customer_id=None, product_id=None,
                   customer_name=True, product_name=True):
    prods = {p[0]: p for p in raw_products()}
    custs = {c[0]: c for c in raw_customers()}
    thr = months_threshold(months) if months else None
    out = []
    for (cid, pcode, qty, seq, t, sp, sc) in raw_orders():
        p = prods.get(pcode)
        price = _num(sp, None) if sp is not None else (float(p[2]) if p else 0.0)
        price = _num(price)
        cost = _num(sc, None) if sc is not None else (float(p[3]) if p else 0.0)
        cost = _num(cost)
        qty = int(qty or 0)
        subtotal = qty * price
        gross = subtotal - qty * cost
        if thr and not (t and str(t) >= thr):
            continue
        if loss_only and not (gross < 0):
            continue
        if customer_id is not None and str(cid) != str(customer_id):
            continue
        if product_id is not None and str(pcode) != str(product_id):
            continue
        if keyword:
            nick = custs[cid][1] if cid in custs else ''
            pname = p[1] if p else ''
            hay = ' '.join(str(x) for x in (seq, nick, pname, cid, pcode))
            if not _contains(hay, keyword):
                continue
        out.append({
            '序号': seq, '客户ID': cid, '商品编号': pcode, '数量': qty,
            '成交单价': price, '小计': subtotal, '成本小计': qty * cost,
            '毛利': gross, '消费时间': t,
        })
    return out


# --------------------------------------------------------------------------
# 客户统计（与 get_customer_stats/customer_stats 口径对齐）
# --------------------------------------------------------------------------
def compute_customer_rows(months=0, keyword='', filter_key='all', show_disabled=False):
    """独立重算客户列表视图（与 ui_v2.data_api.customer_rows 同口径，但互不复用）。

    停用口径（主理人硬规则）：
    - 默认排除停用客户（计数看当前客户）；
    - 搜索关键词非空时包含停用客户（Rule 2，方案 a）；
    - 「核心」筛选包含停用（占比>50% 最多一人，停用照旧显示）；
    - 「已停用」筛选只含停用客户；show_disabled=True 全部包含。
    """
    orders = compute_orders(months=months)
    custs = raw_customers()
    per = {c[0]: {'客户ID': c[0], '昵称': _text(c[1]), '性别': c[2],
                  '备注': _text(c[3]), '已停用': int(c[4] or 0),
                  '单数': 0, '累计消费': 0.0, '最近成交日期': None}
           for c in custs}
    for o in orders:
        row = per.get(o['客户ID'])
        if row is None:
            continue  # 孤儿流水（客户已删）不进入客户统计
        row['单数'] += 1
        row['累计消费'] += o['小计']
        t = o['消费时间']
        if t and (row['最近成交日期'] is None or str(t) > str(row['最近成交日期'])):
            row['最近成交日期'] = t
    total = sum(v['累计消费'] for v in per.values())
    today = datetime.date.today()
    rows = []
    for v in per.values():
        recent = v['最近成交日期']
        if recent:
            try:
                d = datetime.date.fromisoformat(str(recent)[:10])
                days = (today - d).days
            except ValueError:
                days = None
        else:
            days = None
        share = (v['累计消费'] / total * 100.0) if total > 0 else 0.0
        rows.append({**v, '距今天数': days, '占比': share})
    # 停用过滤（与 data_api.customer_rows 完全同口径）
    kw = str(keyword or '').strip()
    if filter_key == 'disabled':
        rows = [r for r in rows if r['已停用'] == 1]
    elif not (show_disabled or kw or filter_key == 'core'):
        rows = [r for r in rows if r['已停用'] == 0]
    # 筛选
    if months:
        rows = [r for r in rows if r['单数'] > 0]
    if filter_key == 'core':
        rows = [r for r in rows if r['占比'] > 50]
    elif filter_key == 'sleep':
        rows = [r for r in rows if r['距今天数'] is not None and r['距今天数'] > 300]
    elif filter_key == 'active':
        rows = [r for r in rows if r['距今天数'] is not None and r['距今天数'] < 30]
    elif filter_key == 'never':
        rows = [r for r in rows if r['单数'] == 0]
    if keyword:
        rows = [r for r in rows
                if _contains(r['昵称'], keyword) or _contains(r['客户ID'], keyword)
                or _contains(r['备注'], keyword)]
    return rows


def customer_chip_counts(months=0):
    """独立重算客户页 chip 计数（含新增的 已停用）。

    - all/active/sleep/never：不含停用（Rule 1）；
    - core：含停用（与核心视图/概览核心待办一致）；
    - disabled：只数停用客户。
    """
    enabled = compute_customer_rows(months=months)
    base = [r for r in enabled if r['单数'] > 0] if months else enabled
    counts = {
        'all': len(base),
        'active': sum(1 for r in base if r['距今天数'] is not None and r['距今天数'] < 30),
        'sleep': sum(1 for r in base if r['距今天数'] is not None and r['距今天数'] > 300),
    }
    if not months:
        counts['never'] = sum(1 for r in base if r['单数'] == 0)
    every = compute_customer_rows(months=months, show_disabled=True)
    counts['core'] = sum(1 for r in every if r['占比'] > 50)
    counts['disabled'] = sum(
        1 for r in every if r['已停用'] == 1 and (r['单数'] > 0 if months else True))
    return counts


# --------------------------------------------------------------------------
# 货品统计
# --------------------------------------------------------------------------
def compute_product_rows(keyword='', filter_key='all'):
    rows = []
    for (pid, name, price, cost, stock, jade, origin, weight, img, form) in raw_products():
        rows.append({
            '编号': str(pid), '商品名': _text(name), '玉种': _text(jade),
            '产状': _text(form), '产地': _text(origin), '克重': weight,
            '价格': price, '成本': cost,
            '库存': int(stock or 0), '图片': _text(img),
        })
    if filter_key == 'stock':
        rows = [r for r in rows if r['库存'] > 0]
    elif filter_key == 'sold':
        rows = [r for r in rows if r['库存'] <= 0]
    elif filter_key == 'nojade':
        rows = [r for r in rows if _text(r['玉种']).strip() == '']
    elif filter_key == 'noorigin':
        rows = [r for r in rows if _text(r['产地']).strip() == '']
    if keyword:
        rows = [r for r in rows
                if any(_contains(r[k], keyword) for k in ('编号', '商品名', '玉种', '产状', '产地'))]
    return rows


def product_chip_counts():
    rows = compute_product_rows()
    return {
        'all': len(rows),
        'stock': sum(1 for r in rows if r['库存'] > 0),
        'sold': sum(1 for r in rows if r['库存'] <= 0),
        'nojade': sum(1 for r in rows if _text(r['玉种']).strip() == ''),
        'noorigin': sum(1 for r in rows if _text(r['产地']).strip() == ''),
    }


# --------------------------------------------------------------------------
# 概览 KPI
# --------------------------------------------------------------------------
def compute_kpis():
    orders = compute_orders()
    revenue = sum(o['小计'] for o in orders)
    cost = sum(o['成本小计'] for o in orders)
    # 计数看当前客户（Rule 1）：compute_customer_rows() 默认已排除停用
    cust_rows = compute_customer_rows()
    active30 = sum(1 for r in cust_rows
                   if r['距今天数'] is not None and r['距今天数'] < 30)
    dormant = sum(1 for r in cust_rows
                  if r['距今天数'] is not None and r['距今天数'] > 300)
    prods = compute_product_rows()
    in_stock = sum(1 for r in prods if r['库存'] > 0)
    disabled_ids = {r['客户ID'] for r in compute_customer_rows(show_disabled=True)
                    if r['已停用'] == 1}
    n_customers = len({o['客户ID'] for o in orders} - disabled_ids)
    return {
        'revenue': revenue, 'orders': len(orders), 'profit': revenue - cost,
        'customers': n_customers, 'active30': active30, 'dormant': dormant,
        'products': len(prods), 'in_stock': in_stock,
    }


# --------------------------------------------------------------------------
# UI 侧工厂：仅用于为测试搭建前置数据（页面对象由调用方传入，duck-typing）
# --------------------------------------------------------------------------
def add_customer_via(page, name='测试客户', gender='男', note=''):
    page.save_new_customer({'昵称': name, '性别': gender, '出生时间': None, '备注': note})
    return max((str(r[0]) for r in raw_customers()), key=lambda x: int(x))


def add_product_via(page, name='测试货品', price=100.0, cost=60.0, stock=10,
                    jade='', origin='', weight=None, note=''):
    page.save_new_product({'商品名': name, '价格': price, '成本每件': cost, '库存': stock,
                           '置办时间': None, '玉种': jade, '产地': origin,
                           '克重': weight if weight is not None else 0, '备注': note})
    return max((str(r[0]) for r in raw_products()), key=lambda x: int(x))


def stock_of(pid):
    conn = db.get_connection()
    try:
        return int(conn.execute("SELECT 库存 FROM 商品表 WHERE 消费商品编号=?",
                                (pid,)).fetchone()[0])
    finally:
        conn.close()


def order_by_seq(seq):
    for r in raw_orders():
        if str(r[3]) == str(seq):
            return {'客户ID': r[0], '商品编号': r[1], '数量': int(r[2] or 0), '序号': r[3],
                    '消费时间': r[4], '成交单价': r[5], '成交成本': r[6]}
    return None


def next_seq():
    return max((str(r[3]) for r in raw_orders()), key=lambda x: int(x))


# --------------------------------------------------------------------------
# 简单断言助手（让失败信息带上下文）
# --------------------------------------------------------------------------
def approx(a, b, tol=1e-6):
    return abs(float(a) - float(b)) <= tol
