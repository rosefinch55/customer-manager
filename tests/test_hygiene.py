# -*- coding: utf-8 -*-
"""test_hygiene：回归与卫生检查。

- 旧界面核心文件零改动（git diff 证明）
- 无新增第三方依赖（AST 审计 import）
- dist/ 存在且两个 exe 可启动（补充点 B：不再断言哈希/大小/内部文件数）
- 三条入口都能起来，且用真实启动探针证明各自构造的窗口类
- 经典版 5 个页面功能正常
"""
import ast
import os
import shutil
import subprocess
import sys

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PYEXE = sys.executable

# 旧界面核心文件（必须零改动）
OLD_CORE_FILES = [
    'main_window.py', 'theme.py', 'pages/stats.py', 'pages/customers.py',
    'pages/orders.py', 'pages/profit_view.py', 'utils.py', 'image_store.py',
    'widgets/side_panel.py',
]

DIST_DIR = os.path.join(PROJECT_DIR, 'dist')
DIST_EXE_NEW = os.path.join(DIST_DIR, '客户管理工具.exe')
DIST_EXE_CLASSIC = os.path.join(DIST_DIR, '客户管理工具-经典版.exe')
DIST_INTERNAL = os.path.join(DIST_DIR, '_internal')


# ==========================================================================
# 1. 旧界面核心文件零改动
# ==========================================================================
def test_old_interface_files_untouched():
    r = subprocess.run(['git', 'diff', '--stat', '--'] + OLD_CORE_FILES,
                       cwd=PROJECT_DIR, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == '', f'旧界面核心文件被改动：\n{r.stdout}'
    # 再确认这些文件不在 git status 的 modified 列表里
    s = subprocess.run(['git', 'status', '--porcelain', '--'] + OLD_CORE_FILES,
                       cwd=PROJECT_DIR, capture_output=True, text=True, encoding='utf-8')
    assert s.stdout.strip() == '', f'旧界面核心文件状态异常：\n{s.stdout}'
    print(f'[OK] 旧界面核心文件零改动（git diff/status 均无输出，共 {len(OLD_CORE_FILES)} 个）')


# ==========================================================================
# 2. 无新增第三方依赖
# ==========================================================================
def _iter_source_files():
    for root, _dirs, files in os.walk(os.path.join(PROJECT_DIR, 'ui_v2')):
        for f in files:
            if f.endswith('.py'):
                yield os.path.join(root, f)
    for f in ('main.py', 'main_classic.py', 'database.py', 'image_store.py', 'utils.py',
              'pages/products.py', 'widgets/charts.py', 'widgets/image_dialog.py'):
        p = os.path.join(PROJECT_DIR, f)
        if os.path.exists(p):
            yield p


def _top_imports(path):
    with open(path, encoding='utf-8') as fh:
        tree = ast.parse(fh.read(), filename=path)
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                names.add(n.name.split('.')[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                names.add(node.module.split('.')[0])
    return names


def test_no_new_third_party_dependencies():
    allowed = {'PyQt6', 'pandas', 'matplotlib', 'openpyxl', 'PIL', 'numpy'}
    local = {'database', 'utils', 'image_store', 'theme', 'main', 'main_classic',
             'main_window', 'widgets', 'pages', 'ui_v2'}
    stdlib = set(sys.stdlib_module_names)
    found = set()
    for path in _iter_source_files():
        found |= _top_imports(path)
    third = found - stdlib - local - allowed
    assert not third, f'发现新增（未经允许的）第三方依赖：{sorted(third)}'
    print(f'[OK] 依赖审计：扫描 {sum(1 for _ in _iter_source_files())} 个源文件，'
          f'第三方仅 {sorted(found & allowed)}，无新增依赖')


# ==========================================================================
# 3. dist/ 存在且两个 exe 可启动（补充点 B）
# ==========================================================================
def test_dist_present_and_exes_launchable(tmp_path):
    """dist 完整性改为「存在且两个 exe 可启动」。

    exe 启动会对其同目录库执行既定的「先备份后迁移」流程，因此启动探针必须在
    dist 的**临时完整副本**上执行 —— 绝不能让探针碰真实 dist/（只读约束）。
    未在超时内异常退出即视为「可启动」（offscreen 下 GUI 常驻，超时杀掉）。
    """
    for p in (DIST_EXE_NEW, DIST_EXE_CLASSIC, DIST_INTERNAL):
        assert os.path.exists(p), f'dist 缺少 {p}'
    assert os.path.getsize(DIST_EXE_NEW) > 1_000_000, '新界面 exe 异常（过小）'
    assert os.path.getsize(DIST_EXE_CLASSIC) > 1_000_000, '经典版 exe 异常（过小）'

    sandbox = os.path.join(str(tmp_path), 'dist_copy')
    shutil.copytree(DIST_DIR, sandbox)
    env = os.environ.copy()
    env['QT_QPA_PLATFORM'] = 'offscreen'
    env['QT_QPA_FONTDIR'] = r'C:\Windows\Fonts'
    for name in ('客户管理工具.exe', '客户管理工具-经典版.exe'):
        proc = subprocess.Popen([os.path.join(sandbox, name)], cwd=sandbox,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env=env)
        try:
            rc = proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            rc = None      # 60 秒仍在运行 = 启动成功（GUI 常驻）
        assert rc in (None, 0), f'{name} 启动探针异常退出 rc={rc}'
    print('[OK] dist 完整性：两个 exe + _internal 存在；临时副本上两个 exe 均通过'
          'offscreen 启动探针（真实 dist/ 未被触碰）')


# ==========================================================================
# 3b. 打包必须带上图标资源（回归：曾漏打导致三处图标全消失）
# ==========================================================================
def test_dist_bundles_icon_resource(qt_app):
    """打包产物 _internal/ 下必须有 app_icon.ico。

    历史缺陷：spec 的 datas 只打了 customer.db，没打 app_icon.ico。于是
    标题栏图标 + 任务栏图标 + 品牌区 logo **三处同时消失**，而且**只在打包后复现**
    （源码运行读项目根的同名文件，一切正常），肉眼验收 exe 才发现。
    注意 icon= 参数只把 ico 嵌进 exe 资源（资源管理器/任务栏回退用），
    程序内 app_icon()/app_icon_pixmap() 读的是 sys._MEIPASS 下的**文件**，两回事。
    """
    ico = os.path.join(DIST_INTERNAL, 'app_icon.ico')
    assert os.path.exists(ico), (
        f'打包产物缺少图标资源：{ico}\n'
        f'→ 检查 客户管理工具-both.spec 的 Analysis(datas=...) 是否包含 app_icon.ico')
    assert os.path.getsize(ico) > 1000, f'图标文件异常（过小）：{os.path.getsize(ico)} B'

    from PyQt6.QtGui import QIcon, QPixmap
    ic = QIcon(ico)
    assert not ic.isNull(), 'QIcon 无法加载打包内的 app_icon.ico'
    sizes = [(s.width(), s.height()) for s in ic.availableSizes()]
    assert sizes, 'QIcon 未解析出任何尺寸（ico 可能损坏）'
    pm = QPixmap(ico)
    assert not pm.isNull() and pm.width() > 0, 'QPixmap 无法加载打包内的图标'
    print(f'[OK] dist 图标资源：_internal/app_icon.ico {os.path.getsize(ico)} B，'
          f'QIcon 含尺寸 {sizes}，QPixmap {pm.width()}×{pm.height()}')


def test_icon_helpers_work_in_source(qt_app):
    """源码运行下 app_icon() / app_icon_pixmap(30) 必须可用（守住资源定位链路）。"""
    from ui_v2.icon_util import app_icon, app_icon_pixmap, resource_path
    path = resource_path('app_icon.ico')
    assert os.path.exists(path), f'resource_path 未定位到图标：{path}'
    assert not app_icon().isNull(), 'app_icon() 返回空 QIcon'
    pm = app_icon_pixmap(30)
    assert pm is not None and not pm.isNull(), 'app_icon_pixmap(30) 返回 None/空图'
    assert pm.width() == 30, f'品牌区图标宽度应为 30，实际 {pm.width()}'
    # 125% 缩放屏（dpr=1.25）：必须出 38 物理像素并声明 dpr，否则显示时被放大 → 模糊
    hi = app_icon_pixmap(30, 1.25)
    assert hi is not None and not hi.isNull(), 'app_icon_pixmap(30, 1.25) 返回空图'
    assert hi.width() == 38, f'dpr=1.25 时应出 38 物理像素，实际 {hi.width()}'
    assert abs(hi.devicePixelRatio() - 1.25) < 1e-6, 'dpr=1.25 未写回 devicePixelRatio'
    assert abs(hi.deviceIndependentSize().width() - 30) < 0.6, '逻辑尺寸应仍是 30'
    print(f'[OK] 图标链路（源码）：resource_path → {os.path.basename(path)}；'
          f'app_icon() 非空；app_icon_pixmap(30) → {pm.width()}×{pm.height()}；'
          f'dpr1.25 → {hi.width()}px 物理/@1.25')


# ==========================================================================
# 4. 三条入口的真实启动探针
# ==========================================================================
_PROBE = r'''
import os, sys, tempfile, sqlite3
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['QT_QPA_FONTDIR'] = r'C:\Windows\Fonts'
sys.path.insert(0, r'{project}')
from PyQt6.QtWidgets import QApplication
QApplication.exec = lambda self: 0          # 不进事件循环
import database as db
real = db.DB_PATH
tmp = tempfile.mkdtemp()
tdb = os.path.join(tmp, 'c.db')
s = sqlite3.connect('file:' + real + '?mode=ro', uri=True)
d = sqlite3.connect(tdb); s.backup(d); d.close(); s.close()
db.DB_PATH = tdb
db.get_base_dir = lambda: tmp              # 备份/日志写到临时目录
calls = []
import main_classic
_ob = main_classic.build_window
def _wb():
    w = _ob(); calls.append(type(w).__name__); return w
main_classic.build_window = _wb
from ui_v2 import app_window as aw
_V2 = aw.MainWindowV2
class _V2Wrap(_V2):
    def __init__(self, *a, **k):
        super().__init__(*a, **k); calls.append('MainWindowV2')
aw.MainWindowV2 = _V2Wrap
sys.argv = ['app'] + {args}
import {entry}
try:
    {entry}.main()
except SystemExit:
    pass
print('WINDOW_CLASS=' + ','.join(calls))
'''


def _run_probe(tmp_path, entry, args):
    src = _PROBE.format(project=PROJECT_DIR, entry=entry, args=repr(args))
    script = os.path.join(str(tmp_path), f'probe_{entry}_{len(args)}.py')
    with open(script, 'w', encoding='utf-8') as f:
        f.write(src)
    r = subprocess.run([PYEXE, script], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', cwd=PROJECT_DIR)
    return r


def test_entry_point_default_is_v2(tmp_path):
    """python main.py 默认应构造新界面 MainWindowV2。"""
    r = _run_probe(tmp_path, 'main', [])
    assert r.returncode == 0, r.stderr[-2000:]
    assert 'WINDOW_CLASS=MainWindowV2' in r.stdout, (r.stdout, r.stderr[-1500:])
    print('[OK] 入口探针：`python main.py` → MainWindowV2（新界面为默认）')


def test_entry_point_classic_flag(tmp_path):
    """python main.py --classic 应构造经典版 MainWindow。"""
    r = _run_probe(tmp_path, 'main', ['--classic'])
    assert r.returncode == 0, r.stderr[-2000:]
    assert 'WINDOW_CLASS=MainWindow' in r.stdout and 'MainWindowV2' not in r.stdout, r.stdout
    print('[OK] 入口探针：`python main.py --classic` → MainWindow（经典版）')


def test_entry_point_main_classic_py(tmp_path):
    """python main_classic.py 应构造经典版 MainWindow（与 --classic 等价）。"""
    r = _run_probe(tmp_path, 'main_classic', [])
    assert r.returncode == 0, r.stderr[-2000:]
    assert 'WINDOW_CLASS=MainWindow' in r.stdout and 'MainWindowV2' not in r.stdout, r.stdout
    print('[OK] 入口探针：`python main_classic.py` → MainWindow（经典版，与 --classic 等价）')


# ==========================================================================
# 5. 经典版 5 个页面功能正常
# ==========================================================================
def test_classic_five_pages_functional(qt_app, fresh_db):
    from main_window import MainWindow
    from pages.stats import StatsPage
    from pages.customers import CustomerPage
    from pages.products import ProductPage
    from pages.orders import OrderPage
    from pages.profit_view import CreateViewPage
    from . import _helpers as H

    w = MainWindow()
    pages = w.pages
    assert set(pages.keys()) == {'stats', 'customers', 'products', 'orders', 'view'}
    assert isinstance(pages['stats'], StatsPage)
    assert isinstance(pages['customers'], CustomerPage)
    assert isinstance(pages['products'], ProductPage)
    assert isinstance(pages['orders'], OrderPage)
    assert isinstance(pages['view'], CreateViewPage)
    for key in ('customers', 'products', 'orders', 'view', 'stats'):
        w.switch_page(key)
    assert pages['customers'].table.rowCount() == len(H.raw_customers())
    assert pages['products'].table.rowCount() == len(H.raw_products())
    assert pages['orders'].table.rowCount() == len(H.raw_orders())
    pages['view'].load_data()
    pages['stats'].load_stats()
    w.close()
    print(f'[OK] 经典版 5 页功能正常：客户 {len(H.raw_customers())} / 货品 '
          f'{len(H.raw_products())} / 流水 {len(H.raw_orders())} 行与库一致，图表页刷新 OK')
