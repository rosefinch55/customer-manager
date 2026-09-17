# -*- coding: utf-8 -*-
"""ui_v2.data_api：新界面页面唯一的数据出入口。

把 database 的 3 条明细查询 + 派生计算（占比 / 复购分箱 / 玉种合并 / 产地分布 /
连续月轴）全部收敛到这里。**本模块不 import 任何 Qt** —— 派生逻辑因此能脱离界面离线单测，
也保证「界面上的数字」与「数据层的数字」不会各说各话。
"""
import pandas as pd

import database as db

# 时间范围档位（与 AppState.RANGE_OPTIONS 一致）
RANGE_LABELS = {0: '全部时间', 12: '近 12 个月', 6: '近 6 个月', 3: '近 3 个月'}

# 玉种「其他 N 种」合并阈值：件数 < 2 合并（设计稿把 5 个 1 件的合并成「其他 5 种」）
JADE_OTHER_THRESHOLD = 2

REPURCHASE_BINS = ['1次', '2次', '3次', '≥4次']

# 玉种环形图配色（按序号取，未标注/其他固定灰系）
JADE_NORMAL_PALETTE = ['#2f7a63', '#6fae97', '#a8cbbd', '#c9a227']
JADE_OTHER_COLOR = '#b9c9c3'
JADE_UNLABELED_COLOR = '#b0aeaa'

_EMPTY_CUSTOMER_COLS = ['客户ID', '昵称', '性别', '备注', '单数', '累计消费',
                        '最近成交日期', '距今天数', '占比']
_EMPTY_PRODUCT_COLS = ['编号', '商品名', '玉种', '产状', '产地', '克重', '价格', '成本', '库存',
                       '置办时间', '图片', '售出件数', '销售额', '利润', '最近成交日期']


def _clean(df):
    """出口统一清洗：把**文本列**的 pandas 缺失值（NaN/NaT）转成空串。

    WHY：显示层一旦拿到 float('nan')，`str(nan)` 就是字面量字符串 'nan'，会直接漏进
    表格和详情面板（「产地：nan」）。因此所有对外 DataFrame 必须在此收口清洗。
    只处理 object（文本）列 —— 数值列的 NaN 保留原 dtype，否则会破坏下游 pandas
    比较（如 `距今天数 < 30`）；数值缺失交给显示层的 disp() 兜底成 '—'。
    """
    if df is None or df.empty:
        return df
    df = df.copy()
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].where(df[col].notna(), '')
    return df


# ===================================================================
# 基础派生
# ===================================================================
def _contains_any(df, cols, keyword):
    """任一列（转字符串、忽略大小写、按字面量）包含关键词即命中。"""
    if not keyword:
        return pd.Series(True, index=df.index)
    k = str(keyword).lower()
    mask = pd.Series(False, index=df.index)
    for c in cols:
        if c in df.columns:
            mask = mask | df[c].astype(str).str.lower().str.contains(k, na=False, regex=False)
    return mask


def customer_stats(months=0):
    """客户统计（含营业额占比）。占比 = 该客户累计消费 / Σ累计消费，随筛选口径自洽。

    返回**全部客户（含已停用）**——占比分母与逐客户金额不受停用影响；
    「隐藏停用客户」只发生在 customer_rows 的视图层。
    """
    df = db.get_customer_stats(months if months else None)
    if df is None or df.empty:
        return pd.DataFrame(columns=_EMPTY_CUSTOMER_COLS)
    df = df.copy()
    df['单数'] = pd.to_numeric(df['单数'], errors='coerce').fillna(0).astype(int)
    df['累计消费'] = pd.to_numeric(df['累计消费'], errors='coerce').fillna(0.0)
    df['距今天数'] = pd.to_numeric(df['距今天数'], errors='coerce')
    if '已停用' in df.columns:
        df['已停用'] = pd.to_numeric(df['已停用'], errors='coerce').fillna(0).astype(int)
    else:
        df['已停用'] = 0
    total = float(df['累计消费'].sum())
    df['占比'] = df['累计消费'].apply(lambda v: (float(v) / total * 100.0) if total > 0 else 0.0)
    df = df.sort_values(['累计消费', '客户ID'], ascending=[False, True]).reset_index(drop=True)
    return _clean(df)


def product_stats():
    """货品统计（含售出件数/销售额/利润）。"""
    df = db.get_product_stats()
    if df is None or df.empty:
        return pd.DataFrame(columns=_EMPTY_PRODUCT_COLS)
    df = df.copy()
    for col in ('克重', '价格', '成本', '库存', '售出件数', '销售额', '利润'):
        df[col] = pd.to_numeric(df[col], errors='coerce')
    return _clean(df.reset_index(drop=True))


def orders_detail(months=0, loss_only=False, keyword='', customer_id=None, product_id=None):
    """成交流水明细（直接透传 database 的口径，只在出口统一清洗缺失值）。"""
    return _clean(db.get_orders_detail(
        months=months if months else None,
        loss_only=loss_only,
        keyword=keyword or None,
        customer_id=customer_id,
        product_id=product_id,
    ))


# ===================================================================
# 概览
# ===================================================================
def _disabled_mask(df):
    """客户统计帧的「已停用」布尔掩码（缺列时视为全未停用）。"""
    if df is None or df.empty or '已停用' not in df.columns:
        return pd.Series(False, index=df.index if df is not None else [])
    return pd.to_numeric(df['已停用'], errors='coerce').fillna(0).astype(int) == 1


def overview_kpis(months_last=2):
    """概览页 4 张 KPI 的原始读数。

    口径硬规则（Rule 1）：金额看全量账（停用客户流水照旧计入），**客户计数看当前客户**
    —— 「成交客户 / 近 30 天活跃 / 沉睡」均排除已停用客户，与客户页各筛选 chip 一致，
    保证待办点击跳转后行数与数字完全对得上。
    """
    orders = orders_detail()
    revenue = float(orders['小计'].sum()) if not orders.empty else 0.0
    cost = float(orders['成本小计'].sum()) if not orders.empty else 0.0
    profit = revenue - cost
    n_orders = int(len(orders))

    cs = customer_stats(0)
    enabled_cs = cs[~_disabled_mask(cs)] if not cs.empty else cs
    # 成交客户 = 有成交且未停用（与客户页「全部」chip 同口径）
    n_customers = int((enabled_cs['单数'] > 0).sum()) if not enabled_cs.empty else 0
    active30 = int((enabled_cs['距今天数'] < 30).sum()) if not enabled_cs.empty else 0
    dormant = int((enabled_cs['距今天数'] > 300).sum()) if not enabled_cs.empty else 0

    ps = product_stats()
    n_products = int(len(ps))
    if ps.empty:
        in_stock = 0
    else:
        in_stock = int((pd.to_numeric(ps['库存'], errors='coerce').fillna(0) > 0).sum())

    recent = orders_detail(months=months_last)
    recent_revenue = float(recent['小计'].sum()) if not recent.empty else 0.0

    return {
        'revenue': revenue,
        'orders': n_orders,
        'profit': profit,
        'margin_rate': (profit / revenue * 100.0) if revenue else 0.0,
        'customers': n_customers,
        'active30': active30,
        'products': n_products,
        'in_stock': in_stock,
        'recent_revenue': recent_revenue,
        'dormant': dormant,
        'months_last': months_last,
    }


def core_customer():
    """核心客户（累计消费第一名）+ 成交轨迹点（按成交时间排序，月份粒度）。

    核心客户照旧从全量统计（含停用）取第一名：流水照旧计入报表，占比是诚实的，
    换人反而会让卡片与占比对不上（Q7 / 补充点 A）。停用时返回字典带 '已停用': 1，
    金额/笔数/占比/天数一律不变。
    """
    cs = customer_stats(0)
    if cs.empty:
        return None
    top = cs.iloc[0]
    cid = str(top['客户ID'])
    orders = orders_detail(customer_id=cid)
    trail = []
    if not orders.empty:
        orders = orders.sort_values(['消费时间', '序号'])
        for _, o in orders.iterrows():
            d = str(o['消费时间'] or '')
            trail.append({'month': d[:7] if len(d) >= 7 else '—',
                          'amount': float(o['小计'])})
    days = top['距今天数']
    days = int(days) if pd.notna(days) else None
    return {
        'id': cid,
        'name': str(top['昵称'] or ''),
        'orders': int(top['单数']),
        'amount': float(top['累计消费']),
        'share': float(top['占比']),
        'days': days,
        'trail': trail,
        '已停用': int(top.get('已停用', 0) or 0),
    }


def todo_items():
    """概览「待处理」3 项；每项带跳转目标与被注入的筛选条件。"""
    items = []
    core = core_customer()
    if core is not None:
        days_txt = f"{core['days']}" if core['days'] is not None else '—'
        items.append({
            'n': '1', 'kind': 'd',
            'text': f"核心客户 {days_txt} 天未联系",
            # 核心客户被停用时，卡片照旧显示、金额不变，但待办与卡片都要带上标记，
            # 否则用户会困惑「我不是停用他了吗，怎么还挂在待办里」。
            'sub': (f"{core['name']} · 占 {core['share']:.1f}% 营业额"
                    + ('（已停用）' if int(core.get('已停用', 0) or 0) == 1 else '')),
            'go': 'customers', 'filter': 'core',
        })
    cs = customer_stats(0)
    # Rule 1：客户计数类排除已停用客户 —— 待办上的 N 必须与点击跳转后看到的行数
    # 完全一致，否则「概览说 6 位、点进去 5 行」会变成新的奇怪东西。
    enabled_cs = cs[~_disabled_mask(cs)] if not cs.empty else cs
    dormant = int((enabled_cs['距今天数'] > 300).sum()) if not enabled_cs.empty else 0
    items.append({
        'n': str(dormant), 'kind': 'w',
        'text': '位客户超 300 天未成交',
        'sub': '长期沉睡，建议挑重点唤醒',
        'go': 'customers', 'filter': 'sleep',
    })
    loss_n = int(len(orders_detail(loss_only=True)))
    items.append({
        'n': str(loss_n), 'kind': 'd',
        'text': '笔亏损单待复核',
        'sub': '售价低于调货成本',
        'go': 'orders', 'filter': 'loss',
    })
    return items


def monthly_series():
    """月度营业额/利润，连续月轴（无成交月补 0），与 draw_monthly_combo 对齐。"""
    df = db.get_monthly_summary()
    if df is None or df.empty:
        return pd.DataFrame(columns=['月份', '营业额', '利润'])
    df = df.copy()
    df['月份'] = df['月份'].astype(str)
    idx = pd.period_range(df['月份'].min(), df['月份'].max(), freq='M')
    full = pd.DataFrame({'月份': [str(p) for p in idx]})
    m = df.set_index('月份').reindex(full['月份'], fill_value=0.0).reset_index()
    m.columns = ['月份', '营业额', '利润']
    m['营业额'] = pd.to_numeric(m['营业额'], errors='coerce').fillna(0.0)
    m['利润'] = pd.to_numeric(m['利润'], errors='coerce').fillna(0.0)
    return _clean(m)


def jade_distribution():
    """玉种结构：件数 >=2 的单列，<2 的合并为「其他 N 种」，空缺为「未标注」。"""
    ps = product_stats()
    if ps.empty:
        return []
    jade = ps['玉种'].fillna('').astype(str).str.strip()
    labeled = jade[jade != '']
    unlabeled_n = int((jade == '').sum())
    counts = labeled.value_counts()
    big = sorted([(k, int(v)) for k, v in counts.items() if int(v) >= JADE_OTHER_THRESHOLD],
                 key=lambda x: -x[1])
    small = [(k, int(v)) for k, v in counts.items() if int(v) < JADE_OTHER_THRESHOLD]
    result = [{'label': k, 'count': v, 'kind': 'normal'} for k, v in big]
    if small:
        result.append({'label': f'其他 {len(small)} 种',
                       'count': sum(c for _, c in small), 'kind': 'other'})
    if unlabeled_n:
        result.append({'label': '未标注', 'count': unlabeled_n, 'kind': 'unlabeled'})
    return result


def origin_distribution():
    """产地分布：未标注固定排最前（灰），已标注按件数降序。"""
    ps = product_stats()
    if ps.empty:
        return []
    origin = ps['产地'].fillna('').astype(str).str.strip()
    counts = origin.value_counts()
    result = []
    unlabeled_n = int((origin == '').sum())
    if unlabeled_n:
        result.append({'label': '未标注', 'count': unlabeled_n, 'kind': 'unlabeled'})
    labeled = sorted([(k, int(v)) for k, v in counts.items() if k != ''], key=lambda x: -x[1])
    for k, v in labeled:
        result.append({'label': k, 'count': v, 'kind': 'normal'})
    return result


def repurchase_distribution():
    """复购次数分布：1 次 / 2 次 / 3 次 / ≥4 次，按客户人数计。"""
    cs = customer_stats(0)
    counts = {b: 0 for b in REPURCHASE_BINS}
    if not cs.empty:
        for f in cs['单数'].tolist():
            f = int(f)
            if f <= 0:
                continue
            if f == 1:
                counts['1次'] += 1
            elif f == 2:
                counts['2次'] += 1
            elif f == 3:
                counts['3次'] += 1
            else:
                counts['≥4次'] += 1
    return [{'label': b, 'count': counts[b]} for b in REPURCHASE_BINS]


# ===================================================================
# 颜色映射（供图表与 Qt 图例共用，保证两边颜色一致）
# ===================================================================
def jade_colors(items):
    colors = []
    normal_i = 0
    for it in items:
        if it['kind'] == 'unlabeled':
            colors.append(JADE_UNLABELED_COLOR)
        elif it['kind'] == 'other':
            colors.append(JADE_OTHER_COLOR)
        else:
            colors.append(JADE_NORMAL_PALETTE[normal_i % len(JADE_NORMAL_PALETTE)])
            normal_i += 1
    return colors


def origin_colors(items):
    return ['#b2b0ad' if it['kind'] == 'unlabeled' else '#c9a227' for it in items]


# ===================================================================
# 页面级筛选（集中在此，避免五个页面各写一套过滤逻辑）
# ===================================================================
def customer_rows(stats_df, months=0, keyword='', filter_key='all', show_disabled=False):
    """客户列表视图筛选。

    停用口径（主理人硬规则 Rule 1 / Rule 2）：
    - 计数看当前客户：默认各筛选视图**不含停用客户**；
    - 例外一（Rule 2）：搜索关键词非空时**必须能搜到停用客户**（方案 a：非空搜索临时含停用）；
    - 例外二：「核心」= 占比 > 50%，最多一人——停用的核心客户照旧显示（概览核心客户
      待办点击后行数必须 == 待办数字 1，见 Q7 / 补充点 A）；
    - 「已停用」筛选只列停用客户；show_disabled=True 时全部视图含停用（页面开关）。
    """
    df = stats_df
    disabled = _disabled_mask(df)
    if filter_key == 'disabled':
        df = df[disabled]
    elif not (show_disabled or str(keyword or '').strip() or filter_key == 'core'):
        df = df[~disabled]
    if months:
        df = df[df['单数'] > 0]
    if filter_key == 'core':
        df = df[df['占比'] > 50]
    elif filter_key == 'sleep':
        df = df[df['距今天数'] > 300]
    elif filter_key == 'active':
        df = df[df['距今天数'] < 30]
    elif filter_key == 'never':
        df = df[df['单数'] == 0]
    df = df[_contains_any(df, ['昵称', '客户ID', '备注'], keyword)]
    return df.reset_index(drop=True)


def customer_chip_counts(stats_df, months=0):
    """客户页各 chip 的计数（chip 数字必须 == 对应视图行数）。

    - 全部/活跃/沉睡/从没成交：不含停用客户（Rule 1：计数看当前客户）；
    - 核心：含停用（与「核心」视图、概览核心待办口径一致）；
    - 已停用：只数停用客户（有月份范围时同样只数该范围内有成交的）。
    """
    disabled = _disabled_mask(stats_df)
    enabled = stats_df[~disabled] if not stats_df.empty else stats_df
    base = enabled[enabled['单数'] > 0] if months else enabled
    counts = {
        'all': int(len(base)),
        # core 含停用：占比 > 50% 最多一人，停用也照算（与核心视图/待办一致）
        'core': int((stats_df['占比'] > 50).sum()) if not stats_df.empty else 0,
        'active': int((base['距今天数'] < 30).sum()) if not base.empty else 0,
        'sleep': int((base['距今天数'] > 300).sum()) if not base.empty else 0,
    }
    if not months:
        counts['never'] = int((base['单数'] == 0).sum()) if not base.empty else 0
    dis = stats_df[disabled] if not stats_df.empty else stats_df
    if months:
        dis = dis[dis['单数'] > 0] if not dis.empty else dis
    counts['disabled'] = int(len(dis))
    return counts


def product_rows(ps_df, keyword='', filter_key='all'):
    df = ps_df
    stock = pd.to_numeric(df['库存'], errors='coerce').fillna(0) if not df.empty else pd.Series(dtype=float)
    if filter_key == 'stock':
        df = df[stock > 0]
    elif filter_key == 'sold':
        df = df[stock <= 0]
    elif filter_key == 'nojade':
        df = df[df['玉种'].fillna('').astype(str).str.strip() == '']
    elif filter_key == 'noorigin':
        df = df[df['产地'].fillna('').astype(str).str.strip() == '']
    df = df[_contains_any(df, ['编号', '商品名', '玉种', '产状', '产地'], keyword)]
    return df.reset_index(drop=True)


def product_chip_counts(ps_df):
    if ps_df.empty:
        return {'all': 0, 'stock': 0, 'sold': 0, 'nojade': 0, 'noorigin': 0}
    stock = pd.to_numeric(ps_df['库存'], errors='coerce').fillna(0)
    jade = ps_df['玉种'].fillna('').astype(str).str.strip()
    origin = ps_df['产地'].fillna('').astype(str).str.strip()
    return {
        'all': int(len(ps_df)),
        'stock': int((stock > 0).sum()),
        'sold': int((stock <= 0).sum()),
        'nojade': int((jade == '').sum()),
        'noorigin': int((origin == '').sum()),
    }
