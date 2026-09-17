import sqlite3
import os
import sys
import glob
import shutil
from datetime import datetime

import pandas as pd


def get_base_dir():
    # PyInstaller 打包后 __file__ 指向临时 _MEI 目录，退出即清空，数据会丢失。
    # 因此打包程序把数据库放在 exe 同级目录，源码运行时放在代码目录。
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DB_PATH = os.path.join(get_base_dir(), "customer.db")


def _seed_if_missing():
    # 打包程序首次运行时，exe 目录下没有数据库，就把捆绑的初始库复制过去，
    # 之后数据都保存在 exe 目录的 customer.db，退出重启不会丢失。
    if not getattr(sys, 'frozen', False) or os.path.exists(DB_PATH):
        return
    bundled = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "customer.db"
    )
    if os.path.exists(bundled):
        try:
            import shutil
            shutil.copyfile(bundled, DB_PATH)
        except OSError:
            pass


_seed_if_missing()

VALID_TABLES = {'客户表', '商品表', '消费表'}

SCHEMA_VERSION = 4


def backup_database(backup_dir=None, keep=10):
    """启动时自动备份数据库到 backups/，保留最近 keep 份。返回备份文件路径。"""
    if not os.path.exists(DB_PATH):
        return None
    if backup_dir is None:
        backup_dir = os.path.join(get_base_dir(), 'backups')
    os.makedirs(backup_dir, exist_ok=True)
    # 备份前先 checkpoint：若库里还留着历史 -wal（旧版 WAL 模式的遗留），
    # 先把它合并进主库再复制，备份才是完整的
    conn = get_connection()
    try:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        conn.close()
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    dest = os.path.join(backup_dir, f'customer-{stamp}.db')
    try:
        shutil.copyfile(DB_PATH, dest)
    except OSError:
        return None
    old = sorted(glob.glob(os.path.join(backup_dir, 'customer-*.db')))[:-keep]
    for f in old:
        try:
            os.remove(f)
        except OSError:
            pass
    return dest


def ensure_schema():
    """启动时检查并迁移数据库结构（幂等，靠 PRAGMA user_version 防重复迁移）。"""
    conn = get_connection()
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version >= SCHEMA_VERSION:
            return
        if version < 1:
            try:
                conn.execute("BEGIN IMMEDIATE")
                _migrate_to_v1(conn)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        if version < 2:
            try:
                conn.execute("BEGIN IMMEDIATE")
                _migrate_to_v2(conn)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        if version < 3:
            try:
                conn.execute("BEGIN IMMEDIATE")
                _migrate_to_v3(conn)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        if version < 4:
            try:
                conn.execute("BEGIN IMMEDIATE")
                _migrate_to_v4(conn)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        # user_version 不是事务型 PRAGMA，放在事务外设置
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    finally:
        conn.close()


def _migrate_to_v1(conn):
    """v1：消费表加成交单价/成交成本快照（改价不再改写历史报表），并补索引。

    历史数据用当前商品价回填，升级瞬间报表数字与旧算法完全一致；
    商品已删的孤儿消费记录回填 0，保持旧算法中 LEFT JOIN 不算账的行为。
    """
    cols = [r[1] for r in conn.execute("PRAGMA table_info(消费表)").fetchall()]
    if '成交单价' not in cols:
        conn.execute("ALTER TABLE 消费表 ADD COLUMN 成交单价 REAL")
    if '成交成本' not in cols:
        conn.execute("ALTER TABLE 消费表 ADD COLUMN 成交成本 REAL")
    conn.execute("""
        UPDATE 消费表 SET 成交单价 = COALESCE(
            (SELECT p.价格 FROM 商品表 p WHERE p.消费商品编号 = 消费表.消费商品编号), 0)
        WHERE 成交单价 IS NULL
    """)
    conn.execute("""
        UPDATE 消费表 SET 成交成本 = COALESCE(
            (SELECT p.成本每件 FROM 商品表 p WHERE p.消费商品编号 = 消费表.消费商品编号), 0)
        WHERE 成交成本 IS NULL
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_消费表_客户 ON 消费表(id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_消费表_商品 ON 消费表(消费商品编号)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_消费表_时间 ON 消费表(消费时间)")


def _migrate_to_v2(conn):
    """v2：商品表加 玉种/产地/克重/图片 四个字段，并清理消费表重复索引。

    图片列只存「逗号分隔的文件名」（如 1.jpg,2.jpg），绝不存 BLOB——用户最在意库体积；
    老 exe 的 SELECT 全是显式列名，加列不会破坏它。
    历史数据把规格塞在备注里，这里按高置信度关键词把 玉种/产地 回填到独立列
    （商品名优先于备注，详情见下方两轮匹配）；原备注一律保留不动，克重无源数据全部留空绝不猜。
    回填全部靠 `WHERE 字段 IS NULL` 保证幂等，重复执行不会覆盖已有值。
    """
    cols = [r[1] for r in conn.execute("PRAGMA table_info(商品表)").fetchall()]
    for col, decl in (('玉种', 'TEXT'), ('产地', 'TEXT'), ('克重', 'REAL'), ('图片', 'TEXT')):
        if col not in cols:
            conn.execute(f"ALTER TABLE 商品表 ADD COLUMN {col} {decl}")

    # 两轮回填：商品名比备注可靠，必须先跑一轮。000008「山料无事牌」备注写的是"青玉"，
    # 若只看备注会把产状填成"青玉"；`WHERE 玉种 IS NULL` 保证第一轮命中的行第二轮不再被覆盖，
    # 从而真正体现"商品名优先于备注"。关键词顺序也有讲究：具体名（青黄口/金丝玉/天山翠/
    # 糖白/青白）必须排在笼统的"青玉"之前；"山流水"排在"籽料"前（000010/000011 名无"籽料"）；
    # "山料"排最后兜底。
    jade_keywords = (
        ('青黄口', '青黄口'), ('金丝玉', '金丝玉'), ('天山翠', '天山翠'),
        ('糖白', '糖白'), ('青白', '青白玉'), ('青玉', '青玉'),
        ('山流水', '山流水'), ('籽料', '籽料'), ('原籽', '籽料'), ('山料', '山料'),
    )
    for field in ('商品名', '备注'):
        for kw, val in jade_keywords:
            conn.execute(
                f"UPDATE 商品表 SET 玉种=? WHERE 玉种 IS NULL AND {field} LIKE ?",
                (val, f'%{kw}%'))

    # 产地只认 若羌/且末。"和田"必须排除——"和田玉"是玉种名而非产地，按它回填就是错标。
    origin_keywords = (('若羌', '若羌'), ('且末', '且末'))
    for field in ('商品名', '备注'):
        for kw, val in origin_keywords:
            conn.execute(
                f"UPDATE 商品表 SET 产地=? WHERE 产地 IS NULL AND {field} LIKE ?",
                (val, f'%{kw}%'))

    # v1 手建的两个索引与 idx_消费表_客户/idx_消费表_商品 功能重复，清掉省空间、免维护歧义
    conn.execute("DROP INDEX IF EXISTS idx_消费_id")
    conn.execute("DROP INDEX IF EXISTS idx_消费_product")


def _migrate_to_v3(conn):
    """v3：客户表加「已停用」标志（软删除），删除客户改为停用，成交流水一律保留。

    - 列名 已停用 INTEGER NOT NULL DEFAULT 0；ADD COLUMN 自带回填，已有的 14 位客户
      迁移后全部为「未停用」。
    - 幂等：先查 PRAGMA table_info 是否已有该列；再 UPDATE ... WHERE 已停用 IS NULL 兜底
      （NOT NULL 列本不该有 NULL，此句为防御性写法，重复执行皆无副作用）。
    - 绝不动 消费表 / 商品表：用户明确要求「卖掉的货不回补库存、流水永久保留」。
    - 只 ADD COLUMN、不 RENAME/DROP，保证老 exe 的显式列名 SELECT 完全不受影响。
    """
    cols = [r[1] for r in conn.execute("PRAGMA table_info(客户表)").fetchall()]
    if '已停用' not in cols:
        conn.execute("ALTER TABLE 客户表 ADD COLUMN 已停用 INTEGER NOT NULL DEFAULT 0")
    conn.execute("UPDATE 客户表 SET 已停用 = 0 WHERE 已停用 IS NULL")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_客户表_停用 ON 客户表(已停用)")


def _migrate_to_v4(conn):
    """v4：商品表加「产状」列（山料/山流水/戈壁料/籽料），与玉种彻底分离。

    WHY：v2 时代的关键词回填把产状词（山料/山流水/戈壁料/籽料）误写进了 玉种 列
    （用户实测 22 件里有 8 件）——产状是「料子从哪来」（山料/籽料…），玉种是
    「什么玉」（青玉/青白玉…），两者是不同维度。迁移时做两件数据修正：
    1. 玉种里**精确等于**产状取值的，原样挪到 产状 并清空玉种（幂等：二次执行时
       玉种已无这些值，UPDATE 零命中）；
    2. 玉种里的字面量 'nan'（pandas 缺失值落库，000016 实测中招）清空为 NULL。
    只 ADD COLUMN，不动其他列，老 exe 的显式列名 SELECT 不受影响。
    """
    cols = [r[1] for r in conn.execute("PRAGMA table_info(商品表)").fetchall()]
    if '产状' not in cols:
        conn.execute("ALTER TABLE 商品表 ADD COLUMN 产状 TEXT")
    conn.execute("""
        UPDATE 商品表 SET 产状 = 玉种, 玉种 = NULL
        WHERE 玉种 IN ('山料', '山流水', '戈壁料', '籽料')
    """)
    conn.execute("UPDATE 商品表 SET 玉种 = NULL WHERE 玉种 IN ('nan', 'NaN', 'None', 'null', '')")


def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    # 日志模式用 DELETE 而不是 WAL：单人单机、库只有几十 KB，用不上 WAL 的并发读写能力，
    # 但 WAL 每次关连接都要创建再删除 -wal / -shm 两个文件，开了实时防护的机器上每个文件
    # 都要被扫一遍（实测单次 close 从 2ms 涨到 113ms），启动 35 次连接就白等 4 秒。
    # DELETE 模式下纯查询不产生日志文件，只有写操作才短暂生成 -journal。
    conn.execute("PRAGMA journal_mode = DELETE")
    return conn


def get_all_customers(include_disabled=True):
    """客户全表。默认含停用客户（经典版列表/导出/订单下拉等既有调用方零变化）。

    include_disabled=False 供新界面「下单下拉」使用：已停用的客户不该再记新账。
    新增的 已停用 列（0/1）随 SELECT 返回；多一列对按硬编码列清单渲染的调用方无害。
    """
    sql = "SELECT id, 昵称, 性别, 出生时间, 备注, 已停用 FROM 客户表"
    if not include_disabled:
        sql += " WHERE COALESCE(已停用, 0) = 0"
    sql += " ORDER BY id"
    conn = get_connection()
    try:
        df = pd.read_sql_query(sql, conn)
    finally:
        conn.close()
    return df


def get_all_products():
    conn = get_connection()
    try:
        df = pd.read_sql_query("SELECT 消费商品编号, 商品名, 价格, 成本每件, 库存, 置办时间, 备注, 玉种, 产地, 克重, 图片 FROM 商品表 ORDER BY 消费商品编号", conn)
    finally:
        conn.close()
    return df


def get_all_orders():
    conn = get_connection()
    try:
        df = pd.read_sql_query("SELECT id, 消费商品编号, 消费商品个数, 备注, 序号, 消费时间, 成交单价, 成交成本 FROM 消费表 ORDER BY 序号", conn)
    finally:
        conn.close()
    return df


def add_customer(id, nickname, gender, birth, note):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO 客户表(id, 昵称, 性别, 出生时间, 备注) VALUES (?, ?, ?, ?, ?)",
            (id, nickname, gender, birth, note or '')
        )
        conn.commit()
    finally:
        conn.close()


def update_customer(id, nickname, gender, birth, note):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE 客户表 SET 昵称=?, 性别=?, 出生时间=?, 备注=?, 修改时间=datetime('now','localtime') WHERE id=?",
            (nickname, gender, birth, note or '', id)
        )
        conn.commit()
    finally:
        conn.close()


def set_customer_disabled(cid, disabled=True):
    """停用 / 恢复客户。只置位，绝不触碰 消费表（流水永久保留）。找不到客户抛 ValueError。"""
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE 客户表 SET 已停用=?, 修改时间=datetime('now','localtime') WHERE id=?",
            (1 if disabled else 0, str(cid)))
        if cur.rowcount == 0:
            raise ValueError(f'客户不存在: {cid}')
        conn.commit()
    finally:
        conn.close()


def disable_customer(cid):
    """停用客户（软删除）：流水一条不删、库存一处不动，可随时恢复。"""
    return set_customer_disabled(cid, True)


def enable_customer(cid):
    """恢复客户：已停用 置回 0。"""
    return set_customer_disabled(cid, False)


def delete_customer(id):
    """真删客户——仅当该客户**没有任何成交流水**时才允许，否则抛可读 ValueError。

    历史上还有流水的客户禁止真删，提示改用「停用」。这样即使经典版仍在调用本函数，
    也绝不可能静默销毁历史流水（从根上杜绝误删）。
    """
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cnt = conn.execute("SELECT COUNT(*) FROM 消费表 WHERE id=?", (str(id),)).fetchone()[0]
        if cnt > 0:
            conn.rollback()
            raise ValueError(
                f'该客户有 {cnt} 条成交流水，不能删除（历史记录永久保留）。请改用「停用客户」。')
        conn.execute("DELETE FROM 客户表 WHERE id=?", (str(id),))
        conn.commit()
    except ValueError:
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_customer_order_count(customer_id):
    conn = get_connection()
    try:
        cursor = conn.execute("SELECT COUNT(*) FROM 消费表 WHERE id=?", (customer_id,))
        count = cursor.fetchone()[0]
    finally:
        conn.close()
    return count


def add_product(code, name, price, cost, stock, purchase_date, note,
                jade_type=None, origin=None, weight=None, images=None,
                occurrence=None):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO 商品表(消费商品编号, 商品名, 价格, 成本每件, 库存, 置办时间, 备注, 玉种, 产状, 产地, 克重, 图片) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (code, name or '', price, cost, stock, purchase_date, note or '',
             jade_type, occurrence, origin, weight, images)
        )
        conn.commit()
    finally:
        conn.close()


def update_product(code, name, price, cost, stock, purchase_date, note,
                   jade_type=None, origin=None, weight=None, images=None,
                   occurrence=None):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE 商品表 SET 商品名=?, 价格=?, 成本每件=?, 库存=?, 置办时间=?, 备注=?, 玉种=?, 产状=?, 产地=?, 克重=?, 图片=?, 修改时间=datetime('now','localtime') WHERE 消费商品编号=?",
            (name or '', price, cost, stock, purchase_date, note or '',
             jade_type, occurrence, origin, weight, images, code)
        )
        conn.commit()
    finally:
        conn.close()


def update_product_images(code, images):
    """只更新图片文件名列表，避免覆盖商品其它字段（图片弹窗专用）。"""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE 商品表 SET 图片=?, 修改时间=datetime('now','localtime') WHERE 消费商品编号=?",
            (images, code)
        )
        conn.commit()
    finally:
        conn.close()


def delete_product(code):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM 商品表 WHERE 消费商品编号=?", (code,))
        conn.commit()
    finally:
        conn.close()


def get_product_order_count(product_code):
    conn = get_connection()
    try:
        cursor = conn.execute("SELECT COUNT(*) FROM 消费表 WHERE 消费商品编号=?", (product_code,))
        count = cursor.fetchone()[0]
    finally:
        conn.close()
    return count


def add_order(customer_id, product_code, quantity, seq, consume_date, note):
    """新增消费记录：写入成交价/成本快照，并同事务扣减库存。

    快照取下单时刻的商品价，之后改价不影响这条历史记录。
    库存不足抛 ValueError，UI 层直接展示消息即可。
    """
    qty = int(quantity)
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT COALESCE(价格, 0), COALESCE(成本每件, 0), COALESCE(库存, 0) "
            "FROM 商品表 WHERE 消费商品编号=?",
            (product_code,)
        ).fetchone()
        if row is None:
            raise ValueError(f'商品不存在: {product_code}')
        price, cost, stock = float(row[0]), float(row[1]), int(row[2])
        if qty > stock:
            raise ValueError(f'库存不足：该商品当前仅剩 {stock} 件')
        conn.execute(
            "INSERT INTO 消费表(id, 消费商品编号, 消费商品个数, 序号, 消费时间, 备注, 成交单价, 成交成本) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (customer_id, product_code, qty, seq, consume_date, note or '', price, cost)
        )
        conn.execute("UPDATE 商品表 SET 库存 = 库存 - ? WHERE 消费商品编号=?", (qty, product_code))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_order(customer_id, seq, product_code, quantity, consume_date, note, new_customer_id=None):
    """更新消费记录：同商品只调差额库存（快照不变）；换商品则旧商品回补、
    新商品按当前价重新取快照并扣库存。序号全表唯一，允许改挂到其他客户。"""
    qty = int(quantity)
    new_cid = new_customer_id if new_customer_id else customer_id
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        old = conn.execute(
            "SELECT 消费商品编号, 消费商品个数 FROM 消费表 WHERE id=? AND 序号=?",
            (customer_id, seq)
        ).fetchone()
        if old is None:
            raise ValueError(f'消费记录不存在: 客户{customer_id} 序号{seq}')
        old_code, old_qty = old[0], int(old[1])

        if old_code == product_code:
            diff = qty - old_qty
            if diff > 0:
                row = conn.execute(
                    "SELECT COALESCE(库存, 0) FROM 商品表 WHERE 消费商品编号=?", (product_code,)
                ).fetchone()
                stock = int(row[0]) if row else 0
                if diff > stock:
                    raise ValueError(f'库存不足：该商品当前仅剩 {stock} 件')
            if diff != 0:
                conn.execute("UPDATE 商品表 SET 库存 = 库存 - ? WHERE 消费商品编号=?", (diff, product_code))
            conn.execute(
                "UPDATE 消费表 SET id=?, 消费商品个数=?, 消费时间=?, 备注=? WHERE id=? AND 序号=?",
                (new_cid, qty, consume_date, note or '', customer_id, seq)
            )
        else:
            row = conn.execute(
                "SELECT COALESCE(价格, 0), COALESCE(成本每件, 0), COALESCE(库存, 0) "
                "FROM 商品表 WHERE 消费商品编号=?",
                (product_code,)
            ).fetchone()
            if row is None:
                raise ValueError(f'商品不存在: {product_code}')
            price, cost, stock = float(row[0]), float(row[1]), int(row[2])
            if qty > stock:
                raise ValueError(f'库存不足：该商品当前仅剩 {stock} 件')
            conn.execute("UPDATE 商品表 SET 库存 = 库存 + ? WHERE 消费商品编号=?", (old_qty, old_code))
            conn.execute("UPDATE 商品表 SET 库存 = 库存 - ? WHERE 消费商品编号=?", (qty, product_code))
            conn.execute(
                "UPDATE 消费表 SET id=?, 消费商品编号=?, 消费商品个数=?, 消费时间=?, 备注=?, 成交单价=?, 成交成本=? "
                "WHERE id=? AND 序号=?",
                (new_cid, product_code, qty, consume_date, note or '', price, cost, customer_id, seq)
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_order(customer_id, seq):
    """删除消费记录，同事务把数量回补到商品库存（商品已删则跳过回补）。"""
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        old = conn.execute(
            "SELECT 消费商品编号, 消费商品个数 FROM 消费表 WHERE id=? AND 序号=?",
            (customer_id, seq)
        ).fetchone()
        conn.execute("DELETE FROM 消费表 WHERE id=? AND 序号=?", (customer_id, seq))
        if old is not None:
            conn.execute("UPDATE 商品表 SET 库存 = 库存 + ? WHERE 消费商品编号=?", (int(old[1]), old[0]))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_profit_view():
    conn = get_connection()
    try:
        df = pd.read_sql_query("""
            SELECT
                c.id AS 客户ID,
                c.昵称,
                COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0) AS 总消费金额,
                COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交成本, p.成本每件, 0)), 0) AS 总成本金额,
                COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0)
                - COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交成本, p.成本每件, 0)), 0) AS 盈利金额
            FROM 客户表 c
            LEFT JOIN 消费表 o ON c.id = o.id
            LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
            GROUP BY c.id, c.昵称
            ORDER BY 盈利金额 DESC
        """, conn)
    finally:
        conn.close()
    return df


def get_product_sales_summary():
    conn = get_connection()
    try:
        df = pd.read_sql_query("""
            SELECT
                p.消费商品编号,
                p.商品名,
                p.价格,
                COALESCE(p.成本每件, 0) AS 成本每件,
                COALESCE(SUM(o.消费商品个数), 0) AS 总销量,
                COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0) AS 总销售额,
                COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0)
                - COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交成本, p.成本每件, 0)), 0) AS 总利润
            FROM 商品表 p
            LEFT JOIN 消费表 o ON p.消费商品编号 = o.消费商品编号
            GROUP BY p.消费商品编号
            ORDER BY 总销量 DESC
        """, conn)
    finally:
        conn.close()
    return df


def get_customer_order_summary():
    conn = get_connection()
    try:
        df = pd.read_sql_query("""
            SELECT
                c.id AS 客户ID,
                c.昵称,
                COUNT(o.序号) AS 消费次数,
                COALESCE(SUM(o.消费商品个数), 0) AS 总商品数,
                COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0) AS 总消费额
            FROM 客户表 c
            LEFT JOIN 消费表 o ON c.id = o.id
            LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
            GROUP BY c.id, c.昵称
            ORDER BY 总消费额 DESC
        """, conn)
    finally:
        conn.close()
    return df


def export_to_excel(filepath):
    with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
        get_all_customers().to_excel(writer, sheet_name='客户表', index=False)
        get_all_products().to_excel(writer, sheet_name='商品表', index=False)
        get_all_orders().to_excel(writer, sheet_name='消费表', index=False)
        get_profit_view().to_excel(writer, sheet_name='盈利分析', index=False)
        get_product_sales_summary().to_excel(writer, sheet_name='商品销售统计', index=False)
        get_customer_order_summary().to_excel(writer, sheet_name='客户消费统计', index=False)
    return True


TABLE_PK = {
    '客户表': 'id',
    '商品表': '消费商品编号',
    '消费表': '序号',
}


def get_next_id(table, prefix_len=6):
    if table not in VALID_TABLES:
        raise ValueError(f"非法表名: {table}")
    pk_col = TABLE_PK[table]
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute(f"SELECT MAX({pk_col}) FROM {table}")
        max_id = cursor.fetchone()[0]
        conn.commit()
    finally:
        conn.close()
    if max_id:
        next_num = int(max_id) + 1
    else:
        next_num = 1
    return str(next_num).zfill(prefix_len)


def get_monthly_summary():
    conn = get_connection()
    try:
        df = pd.read_sql_query("""
            SELECT
                substr(o.消费时间, 1, 7) AS 月份,
                COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0) AS 营业额,
                COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0)
                - COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交成本, p.成本每件, 0)), 0) AS 利润
            FROM 消费表 o
            LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
            WHERE o.消费时间 IS NOT NULL AND o.消费时间 != ''
            GROUP BY substr(o.消费时间, 1, 7)
            ORDER BY 月份
        """, conn)
    finally:
        conn.close()
    return df


def get_next_seq():
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute("SELECT MAX(序号) FROM 消费表")
        max_seq = cursor.fetchone()[0]
        conn.commit()
    finally:
        conn.close()
    if max_seq:
        next_num = int(max_seq) + 1
    else:
        next_num = 1
    return str(next_num).zfill(6)


def get_rfm_data():
    conn = get_connection()
    try:
        df = pd.read_sql_query("""
            SELECT
                c.id AS 客户ID,
                c.昵称,
                CAST(JULIANDAY('now', 'localtime') - JULIANDAY(MAX(o.消费时间)) AS INTEGER) AS R,
                COUNT(o.序号) AS F,
                COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0) AS M
            FROM 客户表 c
            LEFT JOIN 消费表 o ON c.id = o.id
            LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
            GROUP BY c.id, c.昵称
        """, conn)
    finally:
        conn.close()
    return df


# ===================================================================
# v2 新界面专用查询（只追加，不改上面任何既有函数的语义，schema 不升版）
# 口径统一：小计 = 数量 × COALESCE(成交单价, 现价)、成本小计 = 数量 × COALESCE(成交成本, 现成本)
# 与 get_profit_view 逐字对齐，保证新界面各页数字自洽。
# ===================================================================

def get_orders_detail(months=None, loss_only=False, keyword=None,
                      customer_id=None, product_id=None):
    """成交流水明细：快照优先、商品已删回退当前价（与 get_profit_view 同口径）。

    为什么单列一条查询：新界面的流水表、客户/货品详情、占比、复购都从「逐笔流水」现算，
    若各自拼 SQL，迟早出现同一笔单在不同页面数字对不上。这里把口径收敛到一处。
    """
    sql = """
        SELECT
            o.序号 AS 序号,
            o.id AS 客户ID,
            c.昵称 AS 客户昵称,
            COALESCE(c.已停用, 0) AS 客户已停用,
            o.消费商品编号 AS 商品编号,
            p.商品名 AS 商品名,
            o.消费商品个数 AS 数量,
            COALESCE(o.成交单价, p.价格, 0) AS 成交单价,
            o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0) AS 小计,
            o.消费商品个数 * COALESCE(o.成交成本, p.成本每件, 0) AS 成本小计,
            o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)
                - o.消费商品个数 * COALESCE(o.成交成本, p.成本每件, 0) AS 毛利,
            o.消费时间 AS 消费时间
        FROM 消费表 o
        LEFT JOIN 客户表 c ON o.id = c.id
        LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
    """
    where = []
    params = []
    if months:
        where.append("o.消费时间 >= date('now','localtime','-' || ? || ' months')")
        params.append(int(months))
    if loss_only:
        where.append(
            "(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)"
            " - o.消费商品个数 * COALESCE(o.成交成本, p.成本每件, 0)) < 0")
    if customer_id:
        where.append("o.id = ?")
        params.append(str(customer_id))
    if product_id:
        where.append("o.消费商品编号 = ?")
        params.append(str(product_id))
    if keyword:
        # 用 instr() 做**字面量**子串匹配：LIKE 会把 % 和 _ 当通配符（且这里没有 ESCAPE），
        # 导致搜 "%" 时流水页返回全表，而客户页/货品页走的是字面量匹配 —— 三页语义不一致。
        # 两侧 lower() 是为了和客户页/货品页的 str.contains(regex=False, case=False) 对齐。
        kw = str(keyword)
        conds = ["instr(lower(o.序号), lower(?)) > 0",
                 "instr(lower(c.昵称), lower(?)) > 0",
                 "instr(lower(p.商品名), lower(?)) > 0",
                 "instr(lower(o.id), lower(?)) > 0",
                 "instr(lower(o.消费商品编号), lower(?)) > 0"]
        where.append("(" + " OR ".join(conds) + ")")
        params.extend([kw] * len(conds))
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY o.消费时间 DESC, o.序号 DESC"
    conn = get_connection()
    try:
        df = pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()
    return df


def get_customer_stats(months=None):
    """客户统计：单数 / 累计消费 / 最近成交 / 距今天数（金额按快照，与 get_profit_view 同口径）。

    months 非空时把时间条件放进 LEFT JOIN 的 ON 里 —— 这样「这段时间没成交的客户」
    仍会返回（单数=0），由页面的时间范围过滤决定是否隐藏，而不是整行消失。
    """
    join_cond = "LEFT JOIN 消费表 o ON c.id = o.id"
    params = []
    if months:
        join_cond += " AND o.消费时间 >= date('now','localtime','-' || ? || ' months')"
        params.append(int(months))
    sql = f"""
        SELECT
            c.id AS 客户ID,
            c.昵称 AS 昵称,
            c.性别 AS 性别,
            c.备注 AS 备注,
            COALESCE(c.已停用, 0) AS 已停用,
            COUNT(o.序号) AS 单数,
            COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0) AS 累计消费,
            MAX(o.消费时间) AS 最近成交日期,
            CAST(JULIANDAY('now','localtime') - JULIANDAY(MAX(o.消费时间)) AS INTEGER) AS 距今天数
        FROM 客户表 c
        {join_cond}
        LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
        GROUP BY c.id, c.昵称, c.性别, c.备注, c.已停用
        ORDER BY 累计消费 DESC, c.id ASC
    """
    conn = get_connection()
    try:
        df = pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()
    return df


def get_product_stats():
    """货品档案 + 售出统计（销售额/利润按快照，与 get_profit_view 同口径）。"""
    sql = """
        SELECT
            p.消费商品编号 AS 编号,
            p.商品名 AS 商品名,
            p.玉种 AS 玉种,
            p.产状 AS 产状,
            p.产地 AS 产地,
            p.克重 AS 克重,
            p.价格 AS 价格,
            COALESCE(p.成本每件, 0) AS 成本,
            p.库存 AS 库存,
            p.置办时间 AS 置办时间,
            p.图片 AS 图片,
            COUNT(o.序号) AS 售出件数,
            COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0) AS 销售额,
            COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)), 0)
                - COALESCE(SUM(o.消费商品个数 * COALESCE(o.成交成本, p.成本每件, 0)), 0) AS 利润,
            MAX(o.消费时间) AS 最近成交日期
        FROM 商品表 p
        LEFT JOIN 消费表 o ON p.消费商品编号 = o.消费商品编号
        GROUP BY p.消费商品编号
        ORDER BY p.消费商品编号
    """
    conn = get_connection()
    try:
        df = pd.read_sql_query(sql, conn)
    finally:
        conn.close()
    return df


