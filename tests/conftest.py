# -*- coding: utf-8 -*-
"""pytest 全局夹具（conftest）。

关键点：
1. **在任何 PyQt6 导入之前**设置 QT_QPA_PLATFORM=offscreen 与 QT_QPA_FONTDIR，
   否则离屏渲染看不到字体（历史踩坑）。
2. 所有会写库的测试都在**真实库的副本**上跑：复制 customer.db 到临时目录，
   再把 database.DB_PATH 指向副本。任何测试都绝不写项目里的真实 customer.db。
3. 会话级 `_real_db_guard` 在开始/结束时核对真实库的行数与 sha256，守住底线。
"""
import calendar  # noqa: F401  (ensure stdlib available)
import hashlib
import os
import shutil
import sqlite3
import sys
import tempfile
from types import SimpleNamespace

# ---- 环境变量必须在导入 PyQt6 之前设置 ----
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
_FONT_DIR = r'C:\Windows\Fonts'
if os.path.isdir(_FONT_DIR):
    os.environ.setdefault('QT_QPA_FONTDIR', _FONT_DIR)

import pytest  # noqa: E402

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

REAL_DB = os.path.join(PROJECT_DIR, 'customer.db')

pytest_plugins = []


# --------------------------------------------------------------------------
def _sha16(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()[:16]


def _db_state(path):
    con = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    try:
        return {
            'ver': con.execute('PRAGMA user_version').fetchone()[0],
            'cust': con.execute('SELECT COUNT(*) FROM 客户表').fetchone()[0],
            'prod': con.execute('SELECT COUNT(*) FROM 商品表').fetchone()[0],
            'ord': con.execute('SELECT COUNT(*) FROM 消费表').fetchone()[0],
        }
    finally:
        con.close()


# --------------------------------------------------------------------------
@pytest.fixture(scope='session', autouse=True)
def _real_db_guard():
    """会话前后核对真实 customer.db 未被污染（行数/schema 版本/sha256）。

    ver 允许 2/3/4：应用/冒烟启动会把真实库按当前 SCHEMA_VERSION 迁移（先备份），
    守护只要求「会话内不被动」。行数不再硬编码（曾写死 14/22/22，用户日常录入
    真实数据后必误报），改为会话前后快照对比。
    """
    before = {'sha': _sha16(REAL_DB), **_db_state(REAL_DB)}
    assert before['ver'] in (2, 3, 4), f'真实库版本异常: {before}'
    yield before
    after = {'sha': _sha16(REAL_DB), **_db_state(REAL_DB)}
    assert (after['cust'], after['prod'], after['ord']) == (
        before['cust'], before['prod'], before['ord']), (
        f'真实库行数被污染: {before} -> {after}')
    assert after['ver'] == before['ver'], f'真实库版本被改动: {before} -> {after}'
    assert after['sha'] == before['sha'], f'真实库字节被改动: {before} -> {after}'


@pytest.fixture(scope='session')
def qt_app():
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyle('Fusion')
    return app


@pytest.fixture(autouse=True)
def _no_blocking_dialogs(monkeypatch):
    """全局安全网：QMessageBox 的阻塞式静态方法一律替换成非阻塞返回。

    否则任何走到 utils.show_error / 默认 notify 的路径都会弹出模态框，
    在离屏环境下永久阻塞测试进程。
    """
    from PyQt6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, 'information',
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))
    monkeypatch.setattr(QMessageBox, 'warning',
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))
    monkeypatch.setattr(QMessageBox, 'critical',
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))
    monkeypatch.setattr(QMessageBox, 'question',
                        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))


@pytest.fixture
def fresh_db():
    """真实库的一致副本（sqlite backup API，含 WAL），并把 DB_PATH 指过去。"""
    import database as db
    tmp = tempfile.mkdtemp(prefix='qa_v2_')
    dest = os.path.join(tmp, 'customer.db')
    src = sqlite3.connect(f'file:{REAL_DB}?mode=ro', uri=True)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    old = db.DB_PATH
    db.DB_PATH = dest
    # WHY：真实库可能还停在旧版本（比如 v2），而新界面的 SQL 已经引用了新列
    # （如 已停用）。不在这里补一次迁移，副本里就没有这些列，新界面所有用例
    # 会集体报 no such column。这里等价于模拟一次真实启动的「备份→迁移」。
    db.ensure_schema()
    try:
        yield SimpleNamespace(dir=tmp, path=dest)
    finally:
        db.DB_PATH = old
        shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture
def images_root(fresh_db):
    """把 image_store 的图片根目录也切到临时副本目录，避免污染项目。"""
    import image_store
    root = os.path.join(fresh_db.dir, 'images')
    old = image_store.get_images_root
    image_store.get_images_root = lambda: root
    try:
        yield root
    finally:
        image_store.get_images_root = old


@pytest.fixture
def win(qt_app, fresh_db):
    """在库副本上构建新界面主窗口，注入恒真 confirm / 静默 notify（不弹模态框）。"""
    from PyQt6.QtWidgets import QApplication
    from ui_v2.app_window import MainWindowV2
    w = MainWindowV2()
    for p in w.pages.values():
        p.confirm = lambda title, msg: True
        p.notify = lambda title, msg: None
    w.notify = lambda title, msg: None
    # 必须 show()：否则任何子控件的 isVisible() 恒为 False（祖先不可见），
    # 「面板是否真的弹出来了」这类断言就失去意义。
    w.show()
    for _ in range(4):
        QApplication.processEvents()
    try:
        yield w
    finally:
        w.close()
        w.deleteLater()
