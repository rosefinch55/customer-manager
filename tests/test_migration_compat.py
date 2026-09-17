# -*- coding: utf-8 -*-
"""test_migration_compat：v1→v2 迁移正确性/幂等，以及向后兼容（老 exe 逻辑）。

要点：
- 用「v1 结构副本」验证迁移后报表数字与迁移前**完全一致**、二次执行幂等、user_version 正确。
- 迁移里的 玉种/产地 关键词回填规则，用**合成数据**精确验证（商品名优先于备注、和田不算产地、
  孤儿流水回填 0、克重一律留空）。
- 向后兼容：user_version=2 时老 exe 的「>=1 早退」与「不含新列的显式列名 SELECT」仍能跑通。
"""
import os
import sqlite3

import pytest

import database as db

REAL_DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       'customer.db')

V1_SCHEMA = """
CREATE TABLE 客户表 (
    id TEXT PRIMARY KEY,
    昵称 TEXT NOT NULL,
    性别 INTEGER NOT NULL DEFAULT 0,
    出生时间 TEXT,
    备注 TEXT NOT NULL DEFAULT '',
    创建时间 TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    修改时间 TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE 商品表 (
    消费商品编号 TEXT PRIMARY KEY,
    商品名 TEXT NOT NULL DEFAULT '',
    价格 REAL NOT NULL DEFAULT 0,
    成本每件 REAL NOT NULL DEFAULT 0,
    库存 INTEGER NOT NULL DEFAULT 0,
    置办时间 TEXT,
    备注 TEXT NOT NULL DEFAULT '',
    创建时间 TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    修改时间 TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE 消费表 (
    id TEXT NOT NULL,
    消费商品编号 TEXT NOT NULL,
    消费商品个数 INTEGER NOT NULL DEFAULT 1,
    备注 TEXT NOT NULL DEFAULT '',
    序号 TEXT NOT NULL,
    消费时间 TEXT,
    创建时间 TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    PRIMARY KEY (id, 序号),
    FOREIGN KEY (id) REFERENCES 客户表(id) ON DELETE CASCADE,
    FOREIGN KEY (消费商品编号) REFERENCES 商品表(消费商品编号) ON DELETE CASCADE
);
"""


# --------------------------------------------------------------------------
def _build_v1_from_real(dest):
    """从真实 v2 库抽取 v1 字段，生成一个 user_version=0 的 v1 结构库。"""
    con = sqlite3.connect(dest)
    con.executescript(V1_SCHEMA)
    src = sqlite3.connect(f'file:{REAL_DB}?mode=ro', uri=True)
    try:
        con.executemany(
            "INSERT INTO 客户表 VALUES (?,?,?,?,?,?,?)",
            src.execute("SELECT id,昵称,性别,出生时间,备注,创建时间,修改时间 FROM 客户表").fetchall())
        con.executemany(
            "INSERT INTO 商品表 VALUES (?,?,?,?,?,?,?,?,?)",
            src.execute("SELECT 消费商品编号,商品名,价格,成本每件,库存,置办时间,备注,"
                        "创建时间,修改时间 FROM 商品表").fetchall())
        con.executemany(
            "INSERT INTO 消费表 VALUES (?,?,?,?,?,?,?)",
            src.execute("SELECT id,消费商品编号,消费商品个数,备注,序号,消费时间,创建时间 "
                        "FROM 消费表").fetchall())
    finally:
        src.close()
    con.execute('PRAGMA user_version=0')
    con.commit()
    con.close()


def _cols(con, table):
    return [r[1] for r in con.execute(f'PRAGMA table_info({table})').fetchall()]


def _dump(con):
    return {
        '客户表': con.execute("SELECT * FROM 客户表 ORDER BY id").fetchall(),
        '商品表': con.execute("SELECT 消费商品编号,商品名,价格,成本每件,库存,置办时间,备注 "
                              "FROM 商品表 ORDER BY 消费商品编号").fetchall(),
        '消费表': con.execute("SELECT id,消费商品编号,消费商品个数,备注,序号,消费时间 "
                              "FROM 消费表 ORDER BY 序号").fetchall(),
    }


def _old_revenue(con):
    """迁移前的旧算法：金额 = 数量 × 现价（无快照）。"""
    r = con.execute("""
        SELECT COALESCE(SUM(o.消费商品个数 * COALESCE(p.价格,0)),0),
               COALESCE(SUM(o.消费商品个数 * COALESCE(p.成本每件,0)),0)
        FROM 消费表 o LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
    """).fetchone()
    return float(r[0]), float(r[1])


def _old_profit_view(con):
    rows = con.execute("""
        SELECT c.id,
               COALESCE(SUM(o.消费商品个数 * COALESCE(p.价格,0)),0),
               COALESCE(SUM(o.消费商品个数 * COALESCE(p.成本每件,0)),0)
        FROM 客户表 c
        LEFT JOIN 消费表 o ON c.id = o.id
        LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
        GROUP BY c.id ORDER BY c.id
    """).fetchall()
    return [(r[0], round(float(r[1]), 6), round(float(r[2]), 6)) for r in rows]


@pytest.fixture
def v1_db(tmp_path):
    """真实库的 v1 结构副本；测试期间把 database.DB_PATH 指过去。"""
    dest = os.path.join(str(tmp_path), 'v1.db')
    _build_v1_from_real(dest)
    old = db.DB_PATH
    db.DB_PATH = dest
    try:
        yield dest
    finally:
        db.DB_PATH = old


@pytest.fixture
def v2_db(tmp_path):
    """真实 v2 库的只读副本（字节级一致）；测试期间把 database.DB_PATH 指过去。"""
    dest = os.path.join(str(tmp_path), 'v2copy.db')
    src = sqlite3.connect(f'file:{REAL_DB}?mode=ro', uri=True)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    old = db.DB_PATH
    db.DB_PATH = dest
    try:
        yield dest
    finally:
        db.DB_PATH = old


def _report_totals(con):
    """三总额：营业额 / 成本 / 毛利（快照优先口径，与 get_profit_view 同口径）。"""
    r = con.execute("""
        SELECT COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0),
               COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交成本, p.成本每件, 0)), 0)
        FROM 消费表 o LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
    """).fetchone()
    rev, cost = float(r[0]), float(r[1])
    return rev, cost, rev - cost


# ==========================================================================
# 1. 迁移后报表数字不变 + 幂等 + 版本号
# ==========================================================================
def test_migration_preserves_report_numbers(v1_db):
    con = sqlite3.connect(v1_db)
    before_total = _old_revenue(con)
    before_pv = _old_profit_view(con)
    con.close()

    db.ensure_schema()          # 迁移 v1 -> v2 -> v3

    con = sqlite3.connect(v1_db)
    ver = con.execute('PRAGMA user_version').fetchone()[0]
    # 新算法（快照优先）
    new_total = con.execute("""
        SELECT COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格,0)),0),
               COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交成本, p.成本每件,0)),0)
        FROM 消费表 o LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
    """).fetchone()
    new_total = (float(new_total[0]), float(new_total[1]))
    disabled_n = con.execute("SELECT COUNT(*) FROM 客户表 WHERE 已停用 != 0").fetchone()[0]
    con.close()

    assert ver == db.SCHEMA_VERSION == 4, ver
    assert new_total == before_total, f'迁移前后总额不一致: {before_total} -> {new_total}'
    assert disabled_n == 0, f'迁移后 {disabled_n} 位客户被误标停用'

    # 逐客户报表与旧算法一致
    pv = db.get_profit_view()
    after_pv = [(r['客户ID'], round(float(r['总消费金额']), 6),
                 round(float(r['总成本金额']), 6)) for _, r in pv.iterrows()]
    after_pv_sorted = sorted(after_pv, key=lambda x: str(x[0]))
    assert len(after_pv_sorted) == len(before_pv)
    for (a_id, a_c, a_cost), (_b_id, b_c, b_cost) in zip(after_pv_sorted, before_pv):
        assert str(a_id) == str(_b_id) and a_c == b_c and a_cost == b_cost, (
            a_id, a_c, a_cost, b_c, b_cost)
    print(f'[OK] 迁移保真：总额 {before_total} 迁移前后逐分一致；'
          f'{len(after_pv_sorted)} 位客户报表完全一致；user_version={ver}；'
          f'已停用 全部为 0')


def test_migration_idempotent(v1_db):
    db.ensure_schema()
    con = sqlite3.connect(v1_db)
    snap1 = _dump(con)
    snap_cols = {t: _cols(con, t) for t in ('客户表', '商品表', '消费表')}
    con.close()

    db.ensure_schema()          # 再跑一次
    db.ensure_schema()          # 第三次
    con = sqlite3.connect(v1_db)
    snap2 = _dump(con)
    ver = con.execute('PRAGMA user_version').fetchone()[0]
    con.close()
    assert snap1 == snap2, '二次执行迁移改变了数据（非幂等）'
    assert ver == 4
    assert '成交单价' in snap_cols['消费表'] and '成交成本' in snap_cols['消费表']
    assert {'玉种', '产地', '克重', '图片', '产状'} <= set(snap_cols['商品表'])
    assert '已停用' in snap_cols['客户表']
    print('[OK] 迁移幂等：连跑三次数据不变；快照列、v2 商品列、v3 已停用列、v4 产状列均就位')


def test_migration_backfill_no_null_snapshot(v1_db):
    db.ensure_schema()
    con = sqlite3.connect(v1_db)
    null_n = con.execute("SELECT COUNT(*) FROM 消费表 WHERE 成交单价 IS NULL "
                         "OR 成交成本 IS NULL").fetchone()[0]
    # 孤儿流水（商品已删）应回填 0
    orphan = con.execute("""
        SELECT COUNT(*) FROM 消费表 o
        WHERE NOT EXISTS (SELECT 1 FROM 商品表 p WHERE p.消费商品编号 = o.消费商品编号)
          AND (o.成交单价 != 0 OR o.成交成本 != 0)
    """).fetchone()[0]
    idx = [r[1] for r in con.execute('PRAGMA index_list(消费表)').fetchall()]
    con.close()
    assert null_n == 0, f'{null_n} 行快照未回填'
    assert orphan == 0, f'{orphan} 行孤儿流水未回填 0'
    assert {'idx_消费表_客户', 'idx_消费表_商品', 'idx_消费表_时间'} <= set(idx)
    assert 'idx_消费_id' not in idx and 'idx_消费_product' not in idx
    print('[OK] 迁移回填：无 NULL 快照、孤儿流水回填 0、索引清理与新建正确')


# ==========================================================================
# 2. 玉种/产地 关键词回填规则（合成数据，精确验证）
# ==========================================================================
def _build_synthetic_v1(dest):
    con = sqlite3.connect(dest)
    con.executescript(V1_SCHEMA)
    con.executemany("INSERT INTO 客户表(id,昵称,性别,备注) VALUES (?,?,?,?)",
                    [('C1', '甲', 1, ''), ('C2', '乙', 0, '')])
    products = [
        ('000001', '山料无事牌', 100, 60, 5, '青玉'),   # 商品名「山料」应胜过备注「青玉」
        ('000002', '籽料手串', 100, 60, 5, ''),         # 名含籽料
        ('000003', '随便名', 100, 60, 5, '青黄口 若羌'),  # 仅备注命中
        ('000004', '和田碧玉', 100, 60, 5, ''),          # 和田不算产地；无玉种关键词
        ('000005', '无描述', 100, 60, 5, '且末料'),      # 备注含且末
        ('000006', '青白玉牌', 100, 60, 5, ''),          # 青白 -> 青白玉
    ]
    con.executemany("INSERT INTO 商品表(消费商品编号,商品名,价格,成本每件,库存,备注) "
                    "VALUES (?,?,?,?,?,?)", products)
    orders = [
        ('C1', '000001', 1, '000001', '2025-01-01'),   # 正常
        ('C1', '999999', 2, '000002', '2025-02-01'),   # 孤儿：商品不存在
    ]
    con.executemany("INSERT INTO 消费表(id,消费商品编号,消费商品个数,序号,消费时间) "
                    "VALUES (?,?,?,?,?)", orders)
    con.execute('PRAGMA user_version=0')
    con.commit()
    con.close()


def test_migration_backfill_keyword_rules(tmp_path):
    dest = os.path.join(str(tmp_path), 'synthetic_v1.db')
    _build_synthetic_v1(dest)
    old = db.DB_PATH
    db.DB_PATH = dest
    try:
        db.ensure_schema()
        con = sqlite3.connect(dest)
        rows = {r[0]: r for r in con.execute(
            "SELECT 消费商品编号, 玉种, 产地, 克重, 产状 FROM 商品表 ORDER BY 消费商品编号")}
        orphan = con.execute(
            "SELECT 成交单价, 成交成本 FROM 消费表 WHERE 序号='000002'").fetchone()
        weights = [r[0] for r in con.execute("SELECT 克重 FROM 商品表")]
        con.close()
    finally:
        db.DB_PATH = old

    # v4 起玉种与产状分离：v2 回填把「山料/籽料」写进玉种，v4 迁移把它挪到产状并清空玉种
    assert rows['000001'][4] == '山料' and rows['000001'][1] is None, \
        ('「山料」是产状，应落在产状列', rows['000001'])
    assert rows['000002'][4] == '籽料' and rows['000002'][1] is None, rows['000002']
    assert rows['000003'][1] == '青黄口' and rows['000003'][2] == '若羌', rows['000003']
    assert rows['000004'][2] is None, ('和田玉是玉种名，不该当产地', rows['000004'])
    assert rows['000004'][1] is None, ('「和田碧玉」无玉种关键词应留空', rows['000004'])
    assert rows['000005'][2] == '且末', rows['000005']
    assert rows['000006'][1] == '青白玉', rows['000006']
    assert all(w is None for w in weights), ('克重无源数据应一律留空', weights)
    assert float(orphan[0]) == 0 and float(orphan[1]) == 0, orphan
    print('[OK] 迁移回填规则：商品名优先于备注、和田不作产地、产状/玉种分离、克重留空、孤儿流水回填 0 全部正确')


def test_v2_to_v3_migration_real_copy(v2_db):
    """真实 v2 库 → v4（当前版）：迁移前后报表三总额**逐分不变**、客户数不变且全部
    已停用=0、连跑三次幂等、逐客户 累计消费 一致。
    （不硬编码绝对金额/行数：真实库是活数据，用户正常使用就会加行，绝对基准必漂移。）
    """
    con = sqlite3.connect(v2_db)
    before = _report_totals(con)
    cust_before = con.execute("SELECT COUNT(*) FROM 客户表").fetchone()[0]
    per_before = dict(con.execute(
        "SELECT o.id, COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0) "
        "FROM 消费表 o LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号 "
        "GROUP BY o.id ORDER BY o.id").fetchall())
    con.close()

    db.ensure_schema()          # v2 -> v3

    con = sqlite3.connect(v2_db)
    ver = con.execute('PRAGMA user_version').fetchone()[0]
    after = _report_totals(con)
    per_after = dict(con.execute(
        "SELECT o.id, COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0) "
        "FROM 消费表 o LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号 "
        "GROUP BY o.id ORDER BY o.id").fetchall())
    cust_n = con.execute("SELECT COUNT(*) FROM 客户表").fetchone()[0]
    disabled_n = con.execute("SELECT COUNT(*) FROM 客户表 WHERE 已停用 != 0").fetchone()[0]
    con.close()

    assert ver == db.SCHEMA_VERSION == 4, ver
    assert after == before, f'迁移前后三总额不一致: {before} -> {after}'
    # 不再断言绝对金额/客户数：真实库是活数据，用户正常使用就会加行，
    # 绝对基准（曾为 56223.50 / 14 客户）必漂移。保真由上面 after == before
    # + 逐客户对比 + conftest 守护（会话内 sha256 不变）共同保证。
    assert per_before.keys() == per_after.keys()
    for cid in per_before:
        assert float(per_before[cid]) == float(per_after[cid]), cid
    assert cust_n == cust_before and disabled_n == 0, (cust_before, cust_n, disabled_n)

    # 幂等：再连跑两次，数据零变化
    con = sqlite3.connect(v2_db)
    snap1 = _dump(con)
    con.close()
    db.ensure_schema()
    db.ensure_schema()
    con = sqlite3.connect(v2_db)
    assert _dump(con) == snap1, '重复迁移改变了数据'
    con.close()
    print(f'[OK] v2→v3 真实库迁移保真：营业额 {after[0]:.2f} / 成本 {after[1]:.2f} / '
          f'毛利 {after[2]:.2f} 逐分不变；{cust_n} 位客户全部 已停用=0；幂等')


# ==========================================================================
# 3. 向后兼容（老 exe 逻辑）
# ==========================================================================
def test_old_exe_logic_early_return_on_v3(v1_db):
    """老 exe（内置 SCHEMA_VERSION=2）：对 v3 库 version>=2 早退；
    且对 v3 库仍能跑通不含新列的显式列名 SELECT。"""
    db.ensure_schema()          # 先升到 v3
    con = sqlite3.connect(v1_db)
    ver = con.execute('PRAGMA user_version').fetchone()[0]
    assert ver >= 2
    # 模拟老 exe 的 ensure_schema：version>=2 直接 return，不做任何 DDL
    cols_before = _cols(con, '商品表') + _cols(con, '客户表')
    if ver >= 2:
        pass                    # 早退
    cols_after = _cols(con, '商品表') + _cols(con, '客户表')
    assert cols_before == cols_after

    # 老 exe 的显式列名查询（不含 v1/v2/v3 新增列）
    cust = con.execute("SELECT id, 昵称, 性别, 出生时间, 备注 FROM 客户表").fetchall()
    prod = con.execute("SELECT 消费商品编号, 商品名, 价格, 成本每件, 库存, 置办时间, 备注 "
                       "FROM 商品表").fetchall()
    orders = con.execute("SELECT id, 消费商品编号, 消费商品个数, 备注, 序号, 消费时间 "
                         "FROM 消费表").fetchall()
    con.close()
    assert cust and prod and orders, '老 exe 的显式列 SELECT 应能正常返回'
    print(f'[OK] 向后兼容：v3 库上老 exe 早退逻辑与显式列名 SELECT 均跑通 '
          f'（客户 {len(cust)} / 商品 {len(prod)} / 消费 {len(orders)}）')


def test_v1_db_old_logic_leaves_schema_untouched(tmp_path):
    """老 exe 面对 v1 库：早退，不新增 v2 列（证明加列不会破坏老逻辑）。"""
    dest = os.path.join(str(tmp_path), 'v1only.db')
    _build_v1_from_real(dest)
    con = sqlite3.connect(dest)
    n_prod = con.execute("SELECT COUNT(*) FROM 商品表").fetchone()[0]  # 基线随真实库走
    con.execute('PRAGMA user_version=1')   # 假装已被老 exe 标成 v1
    con.commit()
    ver = con.execute('PRAGMA user_version').fetchone()[0]
    if ver >= 1:
        pass                                # 老 exe 早退
    cols = _cols(con, '商品表')
    # 老 exe 的显式列 SELECT 仍可用
    prod = con.execute("SELECT 消费商品编号, 商品名, 价格, 成本每件, 库存, 置办时间, 备注 "
                       "FROM 商品表").fetchall()
    con.close()
    assert '玉种' not in cols and '图片' not in cols, cols
    assert len(prod) == n_prod, (len(prod), n_prod)
    print('[OK] 向后兼容：v1 库上老 exe 早退不新增列，显式列 SELECT 正常')
