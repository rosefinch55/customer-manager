# -*- mode: python ; coding: utf-8 -*-
"""双 exe 打包 spec：新界面（main.py）+ 经典版（main_classic.py）。

为什么单独一个 spec：两个可双击的图标要落在**同一目录**、共享同一份 _internal
（省掉第二套约 140MB 依赖）。做法是两份 Analysis + 两个 EXE + 一个 COLLECT。
excludes / Qt 二进制裁剪沿用 客户管理工具.spec，避免体积反弹。
"""
import os

# PyInstaller 注入 SPECPATH（spec 所在目录 = 项目根）。缺失时回退到 CWD。
HERE = os.path.abspath(globals().get('SPECPATH', os.getcwd()))

EXCLUDES = [
    'PyQt5',
    'torch', 'torchvision', 'torchaudio',
    'tensorflow', 'keras',
    'sklearn', 'scipy',
    'IPython', 'jupyter', 'notebook', 'nbformat', 'nbconvert',
    'zmq', 'pyzmq',
    'sympy',
    'tkinter', '_tkinter', 'tcl', 'tk',
    'lxml',
    'cryptography',
    'certifi',
    'urllib3', 'requests', 'charset_normalizer', 'idna',
    'pycparser',
    'psutil',
    'chardet',
    'nacl',
    'gi',
    'gi.repository',
    'cv2', 'opencv',
    'google', 'grpc',
    'yaml', 'pyyaml',
    # ---- 去掉被 pandas/matplotlib 顺带拉进来、本程序用不到的包 ----
    'botocore', 'boto3', 's3fs',
    'aiohttp', 'twisted', 'trio', 'httpx', 'dnspython',
    'async_timeout', 'multidict', 'yarl', 'frozenlist',
    'sqlalchemy', 'fsspec', 'xlsxwriter',
    'ipywidgets', 'ipykernel', 'jupyter_client', 'jupyter_core',
    'pygments', 'rich', 'jedi', 'parso', 'traitlets',
    'prompt_toolkit', 'wcwidth', 'decorator',
    'gunicorn', 'pytest', '_pytest', 'pluggy',
    'pydantic', 'pydantic_core',
]


def _drop(name):
    """Qt 二进制裁剪：纯窗口 + 光栅图表不需要软件 OpenGL 回退库 / PDF / 翻译文件。"""
    return any(s in name for s in ('opengl32sw', 'Qt6Pdf', 'translations'))


def _merge(*tocs):
    """按目标名合并多份 TOC 并去重（两份 Analysis 的依赖高度重叠）。"""
    seen = {}
    for toc in tocs:
        for entry in toc:
            seen[entry[0]] = entry
    return list(seen.values())


# ---------------- 新界面（默认） ----------------
a_main = Analysis(
    [os.path.join(HERE, 'main.py')],
    pathex=[HERE],
    binaries=[],
    # 图标必须作为**数据文件**打进来：icon= 只把 ico 嵌进 exe 资源（任务栏/资源管理器看得见），
    # 但程序内 app_icon()/app_icon_pixmap() 是去 sys._MEIPASS 下读 app_icon.ico 文件的
    # （标题栏图标 + 品牌区 logo）。漏了它就出现「源码跑正常、打包后图标全没了」。
    datas=[(os.path.join(HERE, 'customer.db'), '.'),
           (os.path.join(HERE, 'app_icon.ico'), '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)
a_main.binaries = [b for b in a_main.binaries if not _drop(b[0])]
a_main.datas = [d for d in a_main.datas if not _drop(d[0])]

# ---------------- 经典版 ----------------
a_classic = Analysis(
    [os.path.join(HERE, 'main_classic.py')],
    pathex=[HERE],
    binaries=[],
    # 经典版同样带上 ico：_merge 会去重，不增加体积；经典版窗口也读同一份资源
    datas=[(os.path.join(HERE, 'app_icon.ico'), '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)
a_classic.binaries = [b for b in a_classic.binaries if not _drop(b[0])]
a_classic.datas = [d for d in a_classic.datas if not _drop(d[0])]

pyz_main = PYZ(a_main.pure)
pyz_classic = PYZ(a_classic.pure)

exe_main = EXE(
    pyz_main,
    a_main.scripts,
    [],
    exclude_binaries=True,
    name='客户管理工具',
    icon=os.path.join(HERE, 'app_icon.ico'),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

exe_classic = EXE(
    pyz_classic,
    a_classic.scripts,
    [],
    exclude_binaries=True,
    name='客户管理工具-经典版',
    icon=os.path.join(HERE, 'app_icon.ico'),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe_main,
    exe_classic,
    _merge(a_main.binaries, a_classic.binaries),
    _merge(a_main.datas, a_classic.datas),
    _merge(a_main.zipfiles, a_classic.zipfiles),
    strip=False,
    upx=True,
    upx_exclude=[],
    name='客户管理工具',
)
