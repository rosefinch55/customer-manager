# -*- coding: utf-8 -*-
"""test_crud：客户 / 货品 / 消费流水 / 货品图片 的增-查-改-删。

每个动作后都**直接查数据库**核对落库结果（不只看界面行数）。
破坏性操作全部跑在真实库的临时副本上（fresh_db 夹具）。
"""
import os

import pytest
from PIL import Image

from . import _helpers as H


# --------------------------------------------------------------------------
def _cust_row(cid):
    for r in H.raw_customers():
        if str(r[0]) == str(cid):
            return {'id': r[0], '昵称': r[1], '性别': r[2], '备注': r[3]}
    return None


def _prod_row(pid):
    for r in H.raw_products():
        if str(r[0]) == str(pid):
            return {'编号': r[0], '商品名': r[1], '价格': r[2], '成本': r[3], '库存': r[4],
                    '玉种': r[5], '产地': r[6], '克重': r[7], '图片': r[8]}
    return None


def _order_row(seq):
    for r in H.raw_orders():
        if str(r[3]) == str(seq):
            return {'客户ID': r[0], '商品编号': r[1], '数量': r[2], '序号': r[3],
                    '消费时间': r[4], '成交单价': r[5], '成交成本': r[6]}
    return None


def _stock(pid):
    conn = H.db.get_connection()
    try:
        return int(conn.execute("SELECT 库存 FROM 商品表 WHERE 消费商品编号=?",
                                (pid,)).fetchone()[0])
    finally:
        conn.close()


def _make_customer(page, name='CRUD客户'):
    page.save_new_customer({'昵称': name, '性别': '男', '出生时间': None, '备注': '初始'})
    return max((str(r[0]) for r in H.raw_customers()), key=lambda x: int(x))


def _make_product(page, name='CRUD货品', price=1000.0, cost=600.0, stock=5):
    page.save_new_product({'商品名': name, '价格': price, '成本每件': cost, '库存': stock,
                           '置办时间': None, '玉种': '籽料', '产地': '若羌',
                           '克重': 12.5, '备注': ''})
    return max((str(r[0]) for r in H.raw_products()), key=lambda x: int(x))


def _make_plain_image(path, size=(800, 600)):
    Image.new('RGB', size, (136, 153, 170)).save(path, 'JPEG')
    return path


@pytest.fixture
def temp_images(images_root, fresh_db):
    return os.path.join(fresh_db.dir, 'images')


# ==========================================================================
# 客户
# ==========================================================================
def test_customer_create_read_update_delete(win, qt_app):
    win.goto('customers')
    page = win.pages['customers']

    # ---- 增 ----
    n0 = len(H.raw_customers())
    cid = _make_customer(page, '新增客户甲')
    row = _cust_row(cid)
    assert row is not None and row['昵称'] == '新增客户甲', row
    assert len(H.raw_customers()) == n0 + 1
    assert cid in page.visible_ids(), '新增后列表应可见'

    # ---- 查 ----
    page.select_customer(cid)
    d = page.current_detail()
    assert d is not None and str(d['客户ID']) == cid and d['昵称'] == '新增客户甲'

    # ---- 改 ----
    assert page.save_edit_customer(cid, {'昵称': '改名客户乙', '性别': '女',
                                         '出生时间': None, '备注': '改过'}) is True
    row = _cust_row(cid)
    assert row['昵称'] == '改名客户乙' and int(row['性别']) == 0 and row['备注'] == '改过', row

    # ---- 删（无流水客户：数据层真删仍允许；页面已无删除入口，走数据层验证）----
    assert H.db.delete_customer(cid) is None
    assert _cust_row(cid) is None, '删除后数据库仍有该客户'
    assert len(H.raw_customers()) == n0
    print('[OK] 客户 CRUD：增/查/改/删全部核对落库通过（无流水客户真删不受影响）')


# ==========================================================================
# 货品
# ==========================================================================
def test_product_create_read_update_delete(win, qt_app):
    win.goto('products')
    page = win.pages['products']

    n0 = len(H.raw_products())
    pid = _make_product(page, '新玉牌', price=2000.0, cost=1200.0, stock=3)
    row = _prod_row(pid)
    assert row is not None and row['商品名'] == '新玉牌'
    assert float(row['价格']) == 2000.0 and float(row['成本']) == 1200.0
    assert int(row['库存']) == 3
    assert row['玉种'] == '籽料' and row['产地'] == '若羌' and float(row['克重']) == 12.5
    assert len(H.raw_products()) == n0 + 1

    # 查
    page.select_product(pid)
    d = page.current_detail()
    assert str(d['编号']) == pid and d['商品名'] == '新玉牌'

    # 改（含新列）
    assert page.save_edit_product(pid, {'商品名': '改名玉牌', '价格': 2500.0, '成本每件': 1300.0,
                                        '库存': 4, '置办时间': None, '玉种': '青玉',
                                        '产地': '且末', '克重': 15.0, '备注': '改了'}) is True
    row = _prod_row(pid)
    assert row['商品名'] == '改名玉牌' and float(row['价格']) == 2500.0
    assert float(row['成本']) == 1300.0 and int(row['库存']) == 4
    assert row['玉种'] == '青玉' and row['产地'] == '且末' and float(row['克重']) == 15.0

    # 删
    assert page.delete_product(pid) is True
    assert _prod_row(pid) is None
    assert len(H.raw_products()) == n0
    print('[OK] 货品 CRUD：增/查/改/删（含新列）全部核对落库通过')


# ==========================================================================
# 消费流水
# ==========================================================================
def test_order_create_read_update_delete(win, images_root, qt_app):
    win.goto('customers')
    cpage = win.pages['customers']
    win.goto('products')
    ppage = win.pages['products']
    win.goto('orders')
    opage = win.pages['orders']

    cid = _make_customer(cpage, '流水客户')
    pid = _make_product(ppage, '流水货品', price=1000.0, cost=600.0, stock=10)

    # 增
    o0 = len(H.raw_orders())
    assert opage.save_new_order({'id': cid, '消费商品编号': pid, '消费商品个数': 2,
                                 '消费时间': '2026-09-10', '备注': '首单'}) is True
    assert len(H.raw_orders()) == o0 + 1
    seq = max((str(r[3]) for r in H.raw_orders()), key=lambda x: int(x))
    row = _order_row(seq)
    assert row['客户ID'] == cid and row['商品编号'] == pid and int(row['数量']) == 2
    assert float(row['成交单价']) == 1000.0 and float(row['成交成本']) == 600.0
    assert _stock(pid) == 8, _stock(pid)

    # 查
    opage.state.selected_order_seq = seq
    assert seq in opage.visible_seqs()

    # 改：数量 2 → 5（差额扣库存）
    orig = opage._row_by_seq(seq)
    assert opage.save_edit_order(seq, orig, {'id': cid, '消费商品编号': pid,
                                             '消费商品个数': 5, '消费时间': '2026-09-10',
                                             '备注': '改量'}) is True
    assert int(_order_row(seq)['数量']) == 5
    assert _stock(pid) == 5, _stock(pid)

    # 改：换商品（旧回补、新按当前价重取快照）
    pid2 = _make_product(ppage, '换货品', price=200.0, cost=50.0, stock=9)
    orig = opage._row_by_seq(seq)
    assert opage.save_edit_order(seq, orig, {'id': cid, '消费商品编号': pid2,
                                             '消费商品个数': 3, '消费时间': '2026-09-10',
                                             '备注': ''}) is True
    assert _stock(pid) == 10, _stock(pid)          # 旧货 5 回补到 10
    assert _stock(pid2) == 6, _stock(pid2)         # 新货 9-3
    row = _order_row(seq)
    assert row['商品编号'] == pid2
    assert float(row['成交单价']) == 200.0 and float(row['成交成本']) == 50.0

    # 改：换客户
    cid2 = _make_customer(cpage, '第二客户')
    orig = opage._row_by_seq(seq)
    assert opage.save_edit_order(seq, orig, {'id': cid2, '消费商品编号': pid2,
                                             '消费商品个数': 3, '消费时间': '2026-09-10',
                                             '备注': ''}) is True
    assert _order_row(seq)['客户ID'] == cid2

    # 删（回补库存）
    assert opage.delete_order(seq) is True
    assert _order_row(seq) is None
    assert _stock(pid2) == 9, _stock(pid2)
    assert len(H.raw_orders()) == o0
    print('[OK] 流水 CRUD：增/查/改(数量·换货·换客户)/删 全部核对落库 + 库存联动正确')


# ==========================================================================
# 货品图片
# ==========================================================================
def test_image_create_read_delete(win, temp_images, qt_app):
    import image_store
    win.goto('products')
    ppage = win.pages['products']

    pid = _make_product(ppage, '图片货品', stock=2)
    src = _make_plain_image(os.path.join(os.path.dirname(temp_images), 'plain.jpg'))

    # 增
    assert ppage.attach_image(src, pid) is True
    imgs = ppage._images_of(pid)
    assert imgs == ['1.jpg'], imgs
    assert os.path.exists(image_store.main_image_path(pid, '1.jpg'))
    assert os.path.exists(image_store.thumb_path(pid, '1.jpg'))

    # 查：详情里的「图片」列只存文件名
    ppage.select_product(pid)
    d = ppage.current_detail()
    assert d['图片'] == '1.jpg', d['图片']
    assert os.sep not in str(d['图片']) and '/' not in str(d['图片'])

    # 删：单一图片
    image_store.delete_image(pid, '1.jpg')
    H.db.update_product_images(pid, '')
    assert ppage._images_of(pid) == []
    assert not os.path.exists(image_store.main_image_path(pid, '1.jpg'))

    # 级联：删货品 → 图片目录清空
    ppage.attach_image(src, pid)
    pdir = image_store.get_product_dir(pid)
    assert os.path.isdir(pdir)
    assert ppage.delete_product(pid) is True
    assert not os.path.isdir(pdir), '删货品后图片目录未清理'
    print('[OK] 图片 CRUD：挂载/查询(仅文件名)/删除/删货品级联清理目录 全部通过')


# ==========================================================================
# 删除护栏 + 软删除（停用）
# ==========================================================================
def test_delete_cascade_behavior(win, images_root, qt_app):
    """删货品仍级联删其流水；删客户改为「真删护栏 + 停用（软删除）」：

    - 有流水的客户：真删被护栏拦下（ValueError）、流水一条不丢；停用后流水/库存照旧；
    - 无流水的客户：真删仍允许（与旧行为一致）；
    - 删货品 → 其消费记录级联删除（本就与客户无关，行为不变）。
    """
    win.goto('customers')
    cpage = win.pages['customers']
    win.goto('products')
    ppage = win.pages['products']
    win.goto('orders')
    opage = win.pages['orders']

    # ---- 有流水的客户：真删被拦、停用保流水、可恢复 ----
    cid = H.add_customer_via(cpage, '级联客户')
    pid = H.add_product_via(ppage, '级联货品', price=100.0, cost=60.0, stock=10)
    opage.save_new_order({'id': cid, '消费商品编号': pid, '消费商品个数': 2,
                          '消费时间': '2026-09-10', '备注': ''})
    assert H.stock_of(pid) == 8
    n_orders = len(H.raw_orders())

    # 真删护栏：有流水 → ValueError，客户与流水纹丝不动
    with pytest.raises(ValueError):
        H.db.delete_customer(cid)
    assert _cust_row(cid) is not None, '护栏拦截后客户不应消失'
    assert len(H.raw_orders()) == n_orders, '护栏拦截后流水不得丢失'
    assert H.stock_of(pid) == 8, '护栏拦截不得动库存'

    # 停用（软删除）：流水一条不动、库存不动
    assert cpage.disable_customer(cid) is True
    assert len(H.raw_orders()) == n_orders, '停用不得删除流水'
    assert H.stock_of(pid) == 8, '停用不得回补库存'
    assert H.customer_disabled_flag(cid) == 1, '停用后 已停用 应为 1'
    assert cid not in cpage.visible_ids(), '停用后默认视图应不再显示该客户'

    # 恢复
    assert cpage.enable_customer(cid) is True
    assert H.customer_disabled_flag(cid) == 0, '恢复后 已停用 应为 0'

    # 无流水客户：真删仍允许
    cid3 = H.add_customer_via(cpage, '无流水可删')
    assert H.customer_disabled_flag(cid3) == 0
    H.db.delete_customer(cid3)
    assert _cust_row(cid3) is None
    print('[OK] 删除护栏+软删除：有流水拒删、停用/恢复保流水保库存、无流水仍可真删')

    # ---- 删货品 → 其消费记录级联删除（行为不变）----
    cid2 = H.add_customer_via(cpage, '级联客户2')
    pid2 = H.add_product_via(ppage, '级联货品2', price=100.0, cost=60.0, stock=10)
    opage.save_new_order({'id': cid2, '消费商品编号': pid2, '消费商品个数': 1,
                          '消费时间': '2026-09-10', '备注': ''})
    n_orders = len(H.raw_orders())
    assert ppage.delete_product(pid2) is True
    assert len(H.raw_orders()) == n_orders - 1, '删货品未级联删除其消费记录'
    assert all(str(o['商品编号']) != pid2 for o in H.compute_orders())
    print('[OK] 级联删除（货品）：删货品仍级联清除其流水（与客户无关，行为不变）')
