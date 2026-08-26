import sqlite3
import os
import sys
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


def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def get_all_customers():
    conn = get_connection()
    try:
        df = pd.read_sql_query("SELECT id, 昵称, 性别, 出生时间, 备注 FROM 客户表 ORDER BY id", conn)
    finally:
        conn.close()
    return df


def get_all_products():
    conn = get_connection()
    try:
        df = pd.read_sql_query("SELECT 消费商品编号, 商品名, 价格, 成本每件, 库存, 置办时间, 备注 FROM 商品表 ORDER BY 消费商品编号", conn)
    finally:
        conn.close()
    return df


def get_all_orders():
    conn = get_connection()
    try:
        df = pd.read_sql_query("SELECT id, 消费商品编号, 消费商品个数, 备注, 序号, 消费时间 FROM 消费表 ORDER BY 序号", conn)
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


def delete_customer(id):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM 客户表 WHERE id=?", (id,))
        conn.commit()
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


def add_product(code, name, price, cost, stock, purchase_date, note):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO 商品表(消费商品编号, 商品名, 价格, 成本每件, 库存, 置办时间, 备注) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, name or '', price, cost, stock, purchase_date, note or '')
        )
        conn.commit()
    finally:
        conn.close()


def update_product(code, name, price, cost, stock, purchase_date, note):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE 商品表 SET 商品名=?, 价格=?, 成本每件=?, 库存=?, 置办时间=?, 备注=?, 修改时间=datetime('now','localtime') WHERE 消费商品编号=?",
            (name or '', price, cost, stock, purchase_date, note or '', code)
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


def add_order(customer_id, product_code, quantity, seq, consume_date, note):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO 消费表(id, 消费商品编号, 消费商品个数, 序号, 消费时间, 备注) VALUES (?, ?, ?, ?, ?, ?)",
            (customer_id, product_code, quantity, seq, consume_date, note or '')
        )
        conn.commit()
    finally:
        conn.close()


def update_order(customer_id, seq, product_code, quantity, consume_date, note):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE 消费表 SET 消费商品编号=?, 消费商品个数=?, 消费时间=?, 备注=? WHERE id=? AND 序号=?",
            (product_code, quantity, consume_date, note or '', customer_id, seq)
        )
        conn.commit()
    finally:
        conn.close()


def delete_order(customer_id, seq):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM 消费表 WHERE id=? AND 序号=?", (customer_id, seq))
        conn.commit()
    finally:
        conn.close()


def get_profit_view():
    conn = get_connection()
    try:
        df = pd.read_sql_query("""
            SELECT
                c.id AS 客户ID,
                c.昵称,
                COALESCE(SUM(o.消费商品个数 * p.价格), 0) AS 总消费金额,
                COALESCE(SUM(o.消费商品个数 * COALESCE(p.成本每件, 0)), 0) AS 总成本金额,
                COALESCE(SUM(o.消费商品个数 * p.价格), 0)
                - COALESCE(SUM(o.消费商品个数 * COALESCE(p.成本每件, 0)), 0) AS 盈利金额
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
                COALESCE(SUM(o.消费商品个数 * p.价格), 0) AS 总销售额,
                COALESCE(SUM(o.消费商品个数 * p.价格), 0)
                - COALESCE(SUM(o.消费商品个数 * COALESCE(p.成本每件, 0)), 0) AS 总利润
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
                COALESCE(SUM(o.消费商品个数 * p.价格), 0) AS 总消费额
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
                COALESCE(SUM(o.消费商品个数 * p.价格), 0) AS 营业额,
                COALESCE(SUM(o.消费商品个数 * p.价格), 0)
                - COALESCE(SUM(o.消费商品个数 * COALESCE(p.成本每件, 0)), 0) AS 利润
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
                COALESCE(SUM(o.消费商品个数 * p.价格), 0) AS M
            FROM 客户表 c
            LEFT JOIN 消费表 o ON c.id = o.id
            LEFT JOIN 商品表 p ON o.消费商品编号 = p.消费商品编号
            GROUP BY c.id, c.昵称
        """, conn)
    finally:
        conn.close()
    return df
