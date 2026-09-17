# -*- coding: utf-8 -*-
"""test_edge_cases：边界与错误路径。

- 空库渲染
- 数据加载失败后再操作不得崩溃（历史 bug 复发点；含子进程隔离的「绝不 abort」证据）
- 非法输入：空昵称/空商品名/数量 0·负·超大/库存不足
- 损坏 / 0 字节 / 非图片扩展名
- 搜索无结果 / 特殊字符
- 数据库文件缺失 / 被占用
"""
import os
import sqlite3
import subprocess
import sys
import textwrap

import pytest

import database as db
from . import _helpers as H

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PYEXE = sys.executable


def _pump(app, n=3):
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def empty_win(qt_app, fresh_db):
    """把副本清空成 0 行，再建窗口——验证空数据下各页表现。"""
    conn = db.get_connection()
    conn.execute('DELETE FROM 消费表')
    conn.execute('DELETE FROM 商品表')
    conn.execute('DELETE FROM 客户表')
    conn.commit()
    conn.close()
    from PyQt6.QtWidgets import QApplication
    from ui_v2.app_window import MainWindowV2
    w = MainWindowV2()
    for p in w.pages.values():
        p.confirm = lambda t, m: True
        p.notify = lambda t, m: None
    w.notify = lambda t, m: None
    w.show()
    for _ in range(4):
        QApplication.processEvents()
    yield w
    w.close()


# ==========================================================================
# 1. 空库
# ==========================================================================
def test_empty_database_pages_render(empty_win, qt_app):
    assert H.raw_counts() == {'customers': 0, 'products': 0, 'orders': 0}
    # 逐页切过去、在「当前页」当场断言（切走后页面被 stack 隐藏，isVisible 会失真）
    for key in ('overview', 'customers', 'products', 'orders', 'analysis'):
        empty_win.goto(key)
        _pump(qt_app)
        assert empty_win.pages[key] is not None
        if key in ('customers', 'products', 'orders'):
            assert empty_win.pages[key].row_count() == 0
            assert empty_win.pages[key].empty.isVisible(), f'{key} 空态提示未显示'
    ov = empty_win.pages['overview']
    empty_win.goto('overview')
    assert ov.kpis()['orders'] == 0
    assert ov.core_customer() is None
    print('[OK] 空库：五页均可渲染，行数 0、空态提示可见、概览 KPI=0、无异常')


def test_empty_database_filters_and_search_ok(empty_win, qt_app):
    empty_win.goto('customers')
    page = empty_win.pages['customers']
    from PyQt6.QtWidgets import QPushButton
    for key in ('all', 'core', 'active', 'sleep', 'never'):
        btn = page.findChild(QPushButton, f'chip_customers_{key}')
        btn.click()
        _pump(qt_app)
        assert page.row_count() == 0
    empty_win.search_box.setText('随便搜')
    _pump(qt_app)
    assert empty_win.pages['customers'].row_count() == 0
    print('[OK] 空库：chips 与搜索在空数据下不报错，行数恒为 0')


# ==========================================================================
# 2. 数据加载失败后再操作（历史 bug 复发点）
# ==========================================================================
def test_data_failure_then_filter_does_not_crash(win, qt_app, monkeypatch):
    """db 查询抛异常后，点筛选/搜索不得崩溃（靠 main.py 的兜底 excepthook）。"""
    win.goto('customers')
    page = win.pages['customers']
    captured = []
    monkeypatch.setattr(sys, 'excepthook', lambda t, v, tb: captured.append(v))

    def boom(*a, **k):
        raise RuntimeError('simulated db failure')

    monkeypatch.setattr(db, 'get_customer_stats', boom)

    from PyQt6.QtWidgets import QPushButton
    page.findChild(QPushButton, 'chip_customers_sleep').click()
    _pump(qt_app)
    assert captured, '筛选槽里的异常未被兜底 excepthook 捕获'

    # 搜索路径
    captured.clear()
    win.search_box.setText('000001')
    _pump(qt_app)
    assert captured, '搜索槽里的异常未被兜底 excepthook 捕获'

    # 恢复数据层后必须还能继续用（清掉失败期间残留的筛选/搜索状态）
    monkeypatch.undo()
    page.state.search = ''
    page.state.customer_filter = 'all'
    page.refresh()
    assert page.row_count() == len(H.compute_customer_rows())
    print('[OK] 加载失败后再筛选/搜索：异常被兜底捕获、进程存活、恢复后照常工作')


def test_slot_failure_never_aborts_process(tmp_path):
    """子进程隔离证据：装了 main.py 的 excepthook 后，槽内异常绝不 abort（returncode==0）。"""
    probe = textwrap.dedent(f'''
        import os, sys, tempfile, sqlite3
        os.environ['QT_QPA_PLATFORM']='offscreen'
        os.environ['QT_QPA_FONTDIR']=r'C:\\Windows\\Fonts'
        from PyQt6.QtWidgets import QApplication
        app=QApplication(sys.argv)
        # 与 main.py 完全一致的兜底
        def _excepthook(t,v,tb): sys.__excepthook__(t,v,tb)
        sys.excepthook=_excepthook
        sys.path.insert(0, r'{PROJECT_DIR}')
        import database as db
        real=db.DB_PATH
        tmp=tempfile.mkdtemp(); tdb=os.path.join(tmp,'c.db')
        s=sqlite3.connect('file:'+real+'?mode=ro',uri=True); d=sqlite3.connect(tdb); s.backup(d); d.close(); s.close()
        db.DB_PATH=tdb
        from ui_v2.app_window import MainWindowV2
        w=MainWindowV2()
        for p in w.pages.values():
            p.confirm=lambda t,m: True; p.notify=lambda t,m: None
        w.goto('customers')
        def boom(*a,**k): raise RuntimeError('simulated')
        db.get_customer_stats=boom
        w.pages['customers'].chips._buttons['sleep'].click()
        w.search_box.setText('x')
        print('SURVIVED')
    ''')
    r = subprocess.run([PYEXE, '-c', probe], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', cwd=PROJECT_DIR)
    assert r.returncode == 0, (
        f'进程异常退出 returncode={r.returncode}（槽异常导致 abort）\n{r.stderr[-2000:]}')
    assert 'SURVIVED' in r.stdout, r.stdout
    print('[OK] 子进程证据：槽内异常下进程 returncode=0 且打印 SURVIVED（不 abort）')


# ==========================================================================
# 3. 非法输入
# ==========================================================================
def test_empty_names_rejected(win, qt_app):
    win.goto('customers')
    cpage = win.pages['customers']
    win.goto('products')
    ppage = win.pages['products']
    n0 = len(H.raw_customers())
    assert cpage.save_new_customer({'昵称': '   ', '性别': '男', '出生时间': None,
                                    '备注': ''}) is False
    assert len(H.raw_customers()) == n0, '空昵称不应落库'
    p0 = len(H.raw_products())
    assert ppage.save_new_product({'商品名': '', '价格': 1, '成本每件': 0, '库存': 1,
                                   '置办时间': None, '玉种': '', '产地': '', '克重': 0,
                                   '备注': ''}) is False
    assert len(H.raw_products()) == p0, '空商品名不应落库'
    print('[OK] 空昵称 / 空商品名 均被拒且不落库')


def test_illegal_quantity_rejected(win, qt_app):
    win.goto('customers')
    cpage = win.pages['customers']
    win.goto('products')
    ppage = win.pages['products']
    win.goto('orders')
    opage = win.pages['orders']
    cid = H.add_customer_via(cpage, '数量客户')
    pid = H.add_product_via(ppage, '数量货品', price=100.0, cost=60.0, stock=5)
    o0 = len(H.raw_orders())
    for qty in (0, -3):
        assert opage.save_new_order({'id': cid, '消费商品编号': pid, '消费商品个数': qty,
                                     '消费时间': '2026-09-10', '备注': ''}) is False, qty
    # 超大数量
    assert opage.save_new_order({'id': cid, '消费商品编号': pid, '消费商品个数': 10**9,
                                 '消费时间': '2026-09-10', '备注': ''}) is False
    assert len(H.raw_orders()) == o0 and H.stock_of(pid) == 5
    print('[OK] 数量 0 / 负数 / 超大(1e9) 均被拒且库存不变')


# ==========================================================================
# 4. 损坏 / 0 字节 / 非图片
# ==========================================================================
def test_broken_and_non_image_files_rejected(win, images_root, qt_app, tmp_path):
    win.goto('products')
    ppage = win.pages['products']
    pid = H.add_product_via(ppage, '坏图货品', stock=1)

    zero = os.path.join(str(tmp_path), 'zero.jpg')
    open(zero, 'wb').close()
    corrupt = os.path.join(str(tmp_path), 'corrupt.jpg')
    with open(corrupt, 'wb') as f:
        f.write(b'\x00\x01\x02not an image\xff\xfe')
    notimg = os.path.join(str(tmp_path), 'note.txt')
    with open(notimg, 'w', encoding='utf-8') as f:
        f.write('hello')

    for bad in (zero, corrupt, notimg):
        assert ppage.attach_image(bad, pid) is False, bad
    assert ppage._images_of(pid) == [], '坏图不应写入数据库'
    print('[OK] 0 字节 / 损坏字节 / 非图片扩展名 三类坏文件均被拒，未入库')


# ==========================================================================
# 5. 搜索无结果 / 特殊字符
# ==========================================================================
def test_search_no_result(win, qt_app):
    win.goto('customers')
    win.search_box.setText('这个客户绝对不存在zzz')
    _pump(qt_app)
    assert win.pages['customers'].row_count() == 0
    assert win.pages['customers'].empty.isVisible()
    win.search_box.setText('')
    _pump(qt_app)
    print('[OK] 搜索无结果：行数 0、空态可见')


def test_search_special_chars_no_crash(win, qt_app):
    # 基线随真实库走：用户会正常增删数据，不能硬编码行数（曾因用户加 1 位客户
    # 而 14≠15 误报）。只要求「特殊字符搜索前后表行数不变」——这才是本用例的本意。
    n0 = len(H.raw_customers())
    win.goto('customers')
    weird = ["'; DROP TABLE 客户表; --", '%', '_', '\\', '%%%', '"', "'", '😀']
    for w in weird:
        win.search_box.setText(w)
        _pump(qt_app)
        for key in ('customers', 'orders', 'products'):
            win.goto(key)
            assert isinstance(win.pages[key].row_count(), int)
    win.search_box.setText('')
    _pump(qt_app)
    # 表还在（SQL 注入式文本不应破坏库）
    assert len(H.raw_customers()) == n0, f'行数变化: {n0} -> {len(H.raw_customers())}'
    print('[OK] 特殊字符搜索：8 种输入 × 三页均不崩溃，数据表未被破坏')


def test_search_percent_used_literally_on_customers(win, qt_app):
    """记录并固化现象：客户页把 % 当字面量（命中 0），流水页 SQL LIKE 把 % 当通配符。

    这是「同一关键词在不同页语义不一致」的轻微问题（仅当用户输入 % / _ 时触发），
    此处以断言固化现状并留作观察项，不作为阻断缺陷。
    """
    win.goto('customers')
    win.search_box.setText('%')
    _pump(qt_app)
    cust_hits = win.pages['customers'].row_count()
    win.goto('orders')
    ord_hits = win.pages['orders'].row_count()
    win.goto('products')
    prod_hits = win.pages['products'].row_count()
    win.search_box.setText('')
    _pump(qt_app)
    assert cust_hits == 0 and prod_hits == 0, (cust_hits, prod_hits)
    print(f'[NOTE] 搜索「%」：客户页 {cust_hits}、货品页 {prod_hits}（字面量）'
          f'，但流水页 {ord_hits}（LIKE 通配符，等于全表）—— 三页语义不一致（轻微）')


# ==========================================================================
# 6. 数据库缺失 / 被占用
# ==========================================================================
def test_startup_database_handles_broken_db(tmp_path, monkeypatch):
    """库文件存在但结构损坏时，startup_database 必须吞掉异常并给出启动警告。"""
    import main_classic
    broken = os.path.join(str(tmp_path), 'broken.db')
    sqlite3.connect(broken).close()          # 空文件：没有任何表
    monkeypatch.setattr(db, 'get_base_dir', lambda: str(tmp_path))
    old = db.DB_PATH
    db.DB_PATH = broken
    calls = []
    monkeypatch.setattr(main_classic.QMessageBox, 'critical',
                        staticmethod(lambda *a, **k: calls.append(a)))
    try:
        main_classic.startup_database()      # 不得抛出
    finally:
        db.DB_PATH = old
    assert calls, '损坏库应触发启动警告弹窗'
    print('[OK] 启动兜底：损坏/缺失结构的库不会让 startup_database 抛异常，改为弹启动警告')


def test_locked_db_raises_operational_error(fresh_db):
    """库被独占锁定时写操作应抛 OperationalError，而不是静默丢数据/崩溃。"""
    hold = sqlite3.connect(fresh_db.path)
    hold.execute('BEGIN EXCLUSIVE')
    try:
        with pytest.raises(sqlite3.OperationalError):
            db.add_customer('Z90099', '锁测试', 1, None, '')
    finally:
        hold.rollback()
        hold.close()
    # 解锁后可正常写
    db.add_customer('Z90099', '锁测试', 1, None, '')
    assert any(str(r[0]) == 'Z90099' for r in H.raw_customers())
    print('[OK] 库被占用：写操作抛 OperationalError（不静默），解锁后恢复正常')
