# -*- coding: utf-8 -*-
"""test_business_flows：核心业务流程端到端。

覆盖：成交价/成本快照隔离、库存联动、亏损单确认、图片压缩入库、启动自动备份。
（迁移与向后兼容见 test_migration_compat.py；导入导出/入口见其它模块。）
"""
import datetime
import os

import pytest
from PIL import Image, ImageOps

import database as db
import image_store
from . import _helpers as H


# --------------------------------------------------------------------------
def _checkpoint():
    conn = db.get_connection()
    try:
        conn.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    finally:
        conn.close()


def _db_bytes(path):
    return os.path.getsize(path)


def _make_noise_image(path, size):
    """有真实纹理的图（随机噪声），JPEG 压不小，用于证明「库体积不因图片膨胀」。"""
    import numpy as np
    w, h = size
    arr = np.random.default_rng(1234).integers(0, 256, (h, w, 3), dtype=np.uint8)
    Image.fromarray(arr, 'RGB').save(path, 'JPEG', quality=95)
    return path


# ==========================================================================
# 1. 成交价/成本快照：改价不得影响历史流水
# ==========================================================================
def test_price_change_does_not_alter_history(win, qt_app):
    win.goto('customers')
    cpage = win.pages['customers']
    win.goto('products')
    ppage = win.pages['products']
    win.goto('orders')
    opage = win.pages['orders']

    cid = H.add_customer_via(cpage, '快照客户')
    pid = H.add_product_via(ppage, '快照货品', price=1000.0, cost=600.0, stock=10)

    assert opage.save_new_order({'id': cid, '消费商品编号': pid, '消费商品个数': 2,
                                 '消费时间': '2026-09-10', '备注': ''}) is True
    seq = H.next_seq()
    snap_before = H.order_by_seq(seq)
    subtotal_before = sum(o['小计'] for o in H.compute_orders(customer_id=cid))
    profit_before = db.get_profit_view()
    profit_before = float(profit_before[profit_before['客户ID'].astype(str) == cid]
                          ['总消费金额'].iloc[0])
    assert snap_before['成交单价'] == 1000.0 and snap_before['成交成本'] == 600.0
    assert subtotal_before == 2000.0

    # 改商品价（1000→5000，成本 600→3000）
    assert ppage.save_edit_product(pid, {'商品名': '快照货品', '价格': 5000.0,
                                         '成本每件': 3000.0, '库存': 8, '置办时间': None,
                                         '玉种': '', '产地': '', '克重': 0, '备注': ''}) is True

    # 历史流水快照与报表金额必须纹丝不动
    snap_after = H.order_by_seq(seq)
    assert snap_after['成交单价'] == 1000.0 and snap_after['成交成本'] == 600.0, snap_after
    subtotal_after = sum(o['小计'] for o in H.compute_orders(customer_id=cid))
    assert subtotal_after == subtotal_before == 2000.0, (subtotal_after, subtotal_before)
    profit_after = db.get_profit_view()
    profit_after = float(profit_after[profit_after['客户ID'].astype(str) == cid]
                         ['总消费金额'].iloc[0])
    assert profit_after == profit_before, (profit_after, profit_before)
    print('[OK] 快照隔离：改商品价 1000→5000 后，历史流水金额仍为 2000（快照不变）')


# ==========================================================================
# 2. 库存联动
# ==========================================================================
def test_inventory_insufficient_rejected(win, qt_app):
    win.goto('customers')
    cpage = win.pages['customers']
    win.goto('products')
    ppage = win.pages['products']
    win.goto('orders')
    opage = win.pages['orders']
    cid = H.add_customer_via(cpage, '库存客户')
    pid = H.add_product_via(ppage, '库存货品', price=100.0, cost=60.0, stock=3)

    o0 = len(H.raw_orders())
    # 超库存被拒，不扣减、不落单
    assert opage.save_new_order({'id': cid, '消费商品编号': pid, '消费商品个数': 99,
                                 '消费时间': '2026-09-10', '备注': ''}) is False
    assert H.stock_of(pid) == 3 and len(H.raw_orders()) == o0
    # 刚好等于库存：允许
    assert opage.save_new_order({'id': cid, '消费商品编号': pid, '消费商品个数': 3,
                                 '消费时间': '2026-09-10', '备注': ''}) is True
    assert H.stock_of(pid) == 0
    print('[OK] 库存联动：超库存(99>3)被拒且不扣减；刚好等于库存(3)放行并扣到 0')


def test_inventory_change_product_recomputes_snapshot(win, qt_app):
    win.goto('customers')
    cpage = win.pages['customers']
    win.goto('products')
    ppage = win.pages['products']
    win.goto('orders')
    opage = win.pages['orders']
    cid = H.add_customer_via(cpage, '换货客户')
    a = H.add_product_via(ppage, 'A货', price=1000.0, cost=600.0, stock=10)
    b = H.add_product_via(ppage, 'B货', price=200.0, cost=50.0, stock=9)

    opage.save_new_order({'id': cid, '消费商品编号': a, '消费商品个数': 2,
                          '消费时间': '2026-09-10', '备注': ''})
    seq = H.next_seq()
    assert H.stock_of(a) == 8

    orig = opage._row_by_seq(seq)
    assert opage.save_edit_order(seq, orig, {'id': cid, '消费商品编号': b,
                                             '消费商品个数': 3, '消费时间': '2026-09-10',
                                             '备注': ''}) is True
    assert H.stock_of(a) == 10, H.stock_of(a)     # 旧货 8 回补 2 → 10
    assert H.stock_of(b) == 6, H.stock_of(b)      # 新货 9-3 → 6
    row = H.order_by_seq(seq)
    assert row['商品编号'] == b
    assert row['成交单价'] == 200.0 and row['成交成本'] == 50.0
    print('[OK] 库存联动：换商品 → 旧货回补(8→10)、新货扣减(9→6)、按当前价重取快照')


# ==========================================================================
# 3. 亏损单确认
# ==========================================================================
def test_loss_confirm_accept_then_saves(win, qt_app):
    win.goto('customers')
    cpage = win.pages['customers']
    win.goto('products')
    ppage = win.pages['products']
    win.goto('orders')
    opage = win.pages['orders']
    cid = H.add_customer_via(cpage, '亏损客户')
    pid = H.add_product_via(ppage, '亏损货', price=50.0, cost=80.0, stock=5)

    calls = []
    opage.confirm = lambda t, m: (calls.append(t), True)[1]
    o0 = len(H.raw_orders())
    assert opage.save_new_order({'id': cid, '消费商品编号': pid, '消费商品个数': 1,
                                 '消费时间': '2026-09-11', '备注': ''}) is True
    assert calls and calls[-1] == '亏损提示', calls
    assert len(H.raw_orders()) == o0 + 1, '确认后应当真的保存成功'
    assert H.stock_of(pid) == 4
    print('[OK] 亏损确认：售价<成本触发「亏损提示」，确认后真的保存成功并扣库存')


def test_loss_confirm_reject_then_cancel(win, qt_app):
    win.goto('customers')
    cpage = win.pages['customers']
    win.goto('products')
    ppage = win.pages['products']
    win.goto('orders')
    opage = win.pages['orders']
    cid = H.add_customer_via(cpage, '取消客户')
    pid = H.add_product_via(ppage, '亏损货2', price=50.0, cost=80.0, stock=5)

    opage.confirm = lambda t, m: False           # 用户在亏损提示上选「否」
    o0 = len(H.raw_orders())
    assert opage.save_new_order({'id': cid, '消费商品编号': pid, '消费商品个数': 1,
                                 '消费时间': '2026-09-11', '备注': ''}) is False
    assert len(H.raw_orders()) == o0 and H.stock_of(pid) == 5
    print('[OK] 亏损确认：用户选「否」时取消，未落单、库存不变')


def test_non_loss_order_no_confirm(win, qt_app):
    win.goto('customers')
    cpage = win.pages['customers']
    win.goto('products')
    ppage = win.pages['products']
    win.goto('orders')
    opage = win.pages['orders']
    cid = H.add_customer_via(cpage, '正常客户')
    pid = H.add_product_via(ppage, '正常货', price=200.0, cost=80.0, stock=5)

    calls = []
    opage.confirm = lambda t, m: (calls.append(t), True)[1]
    assert opage.save_new_order({'id': cid, '消费商品编号': pid, '消费商品个数': 1,
                                 '消费时间': '2026-09-11', '备注': ''}) is True
    assert calls == [], f'盈利单不应触发任何确认，却调用了 {calls}'
    print('[OK] 盈利单不触发确认弹窗（calls 为空）')


# ==========================================================================
# 4. 图片压缩入库
# ==========================================================================
def test_image_long_edge_and_thumbnail_limits(win, images_root, qt_app):
    from PIL import Image
    win.goto('products')
    ppage = win.pages['products']
    pid = H.add_product_via(ppage, '大图货', stock=1)

    src = os.path.join(images_root, '..', 'big.jpg')
    Image.new('RGB', (6000, 4000), (150, 120, 100)).save(src, 'JPEG', quality=95)
    orig_bytes = os.path.getsize(src)
    assert ppage.attach_image(src, pid) is True

    main = image_store.main_image_path(pid, '1.jpg')
    thumb = image_store.thumb_path(pid, '1.jpg')
    with Image.open(main) as im:
        mw, mh = im.size
    with Image.open(thumb) as im:
        tw, th = im.size
    assert max(mw, mh) <= image_store.MAIN_LONG_EDGE == 1600, (mw, mh)
    assert max(tw, th) <= image_store.THUMB_LONG_EDGE == 320, (tw, th)
    assert max(mw, mh) == 1600, '长边应压到 1600'
    assert os.path.getsize(main) < orig_bytes, '压缩后应小于原图'
    print(f'[OK] 图片压缩：原图 {orig_bytes // 1024}KB/6000×4000 → '
          f'主图 {mw}×{mh}/{os.path.getsize(main) // 1024}KB、'
          f'缩略图 {tw}×{th}/{os.path.getsize(thumb) // 1024}KB')


def test_image_exif_orientation_corrected(win, images_root, qt_app):
    from PIL import Image
    win.goto('products')
    ppage = win.pages['products']
    pid = H.add_product_via(ppage, 'EXIF货', stock=1)

    src = os.path.join(images_root, '..', 'rot.jpg')
    img = Image.new('RGB', (200, 100), (200, 120, 90))
    exif = Image.Exif()
    exif[274] = 6                       # Orientation = Rotate 90 CW
    img.save(src, 'JPEG', exif=exif)

    assert ppage.attach_image(src, pid) is True
    with Image.open(image_store.main_image_path(pid, '1.jpg')) as im:
        w, h = im.size
    assert (w, h) == (100, 200), f'EXIF 方向未纠正，得到 {w}×{h}（期望 100×200）'
    print('[OK] 图片 EXIF：竖拍照片(orientation=6) 入库后方向已纠正为 100×200')


def test_image_png_and_grayscale_converted(win, images_root, qt_app):
    from PIL import Image
    win.goto('products')
    ppage = win.pages['products']
    p1 = H.add_product_via(ppage, 'PNG货', stock=1)
    p2 = H.add_product_via(ppage, '灰度货', stock=1)

    src_png = os.path.join(images_root, '..', 'a.png')
    Image.new('RGBA', (900, 700), (10, 200, 100, 255)).save(src_png, 'PNG')
    assert ppage.attach_image(src_png, p1) is True
    with Image.open(image_store.main_image_path(p1, '1.jpg')) as im:
        assert im.mode == 'RGB', im.mode

    src_gray = os.path.join(images_root, '..', 'g.png')
    Image.new('L', (500, 400), 128).save(src_gray, 'PNG')
    assert ppage.attach_image(src_gray, p2) is True
    with Image.open(image_store.main_image_path(p2, '1.jpg')) as im:
        assert im.mode == 'RGB', im.mode
    print('[OK] 图片入库：PNG(RGBA)→JPG、灰度(L)→RGB，均成功转码')


def test_image_db_not_bloated_and_filename_only(win, fresh_db, images_root, qt_app):
    from PIL import Image
    win.goto('products')
    ppage = win.pages['products']
    pid = H.add_product_via(ppage, '库体积货', stock=1)

    _checkpoint()
    before = _db_bytes(fresh_db.path)

    # 必须用「有纹理」的图：纯色图 JPEG 压得极小，证明不了没存 BLOB
    src = os.path.join(images_root, '..', 'huge.jpg')
    _make_noise_image(src, (3000, 2000))
    assert ppage.attach_image(src, pid) is True
    assert ppage.attach_image(src, pid) is True   # 再来一张

    main1 = image_store.main_image_path(pid, '1.jpg')
    img_bytes = os.path.getsize(main1)
    _checkpoint()
    after = _db_bytes(fresh_db.path)
    delta = after - before

    # 数据库只存文件名：一行文本带来的体积远小于图片本身
    assert img_bytes > 100_000, f'测试图不够大({img_bytes}B)，无法证明未存 BLOB'
    assert delta < 65_536, f'数据库体积异常增长 {delta}B（图片 {img_bytes}B）'

    raw = None
    conn = db.get_connection()
    try:
        raw = conn.execute("SELECT 图片 FROM 商品表 WHERE 消费商品编号=?",
                           (pid,)).fetchone()[0]
    finally:
        conn.close()
    assert raw == '1.jpg,2.jpg', raw
    assert '/' not in raw and '\\' not in raw and not raw.startswith('blob')
    print(f'[OK] 图片入库不撑库：库体积仅 +{delta}B，而图片 {img_bytes // 1024}KB；'
          f'字段只存文件名「{raw}」')


# ==========================================================================
# 5. 启动自动备份（生成 + 保留份数上限）
# ==========================================================================
def test_backup_created_and_retention(fresh_db):
    class FakeDT:
        _tick = [0]

        @classmethod
        def now(cls):
            cls._tick[0] += 1
            return datetime.datetime(2026, 1, 1, 0, 0, 0) + datetime.timedelta(
                seconds=cls._tick[0])

    backup_dir = os.path.join(fresh_db.dir, 'backups')
    orig_dt = db.datetime
    db.datetime = FakeDT
    try:
        paths = [db.backup_database(backup_dir=backup_dir, keep=3) for _ in range(5)]
    finally:
        db.datetime = orig_dt
    assert all(p is not None for p in paths), paths
    remaining = sorted(os.listdir(backup_dir))
    assert len(remaining) == 3, f'keep=3 应只保留 3 份，实际 {remaining}'
    # 最新的 3 份（对应后 3 次调用）仍在；最早 2 份已被保留策略清理
    for p in paths[-3:]:
        assert os.path.exists(p), f'最新备份不该被删：{p}'
    for p in paths[:2]:
        assert not os.path.exists(p), f'超出 keep 的旧备份应被删除：{p}'
    # 备份内容是完整可读的库，且行数与源一致
    import sqlite3
    con = sqlite3.connect(os.path.join(backup_dir, remaining[-1]))
    try:
        assert con.execute('SELECT COUNT(*) FROM 客户表').fetchone()[0] == len(H.raw_customers())
    finally:
        con.close()
    print(f'[OK] 启动备份：生成成功，保留上限生效（连备 5 份只留 {len(remaining)} 份）')
