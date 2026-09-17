# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('customer.db', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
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
        # ---- 新增：去掉被 pandas/matplotlib 顺带拉进来、本程序用不到的包 ----
        'botocore', 'boto3', 's3fs',
        'aiohttp', 'twisted', 'trio', 'httpx', 'dnspython',
        'async_timeout', 'multidict', 'yarl', 'frozenlist',
        'sqlalchemy', 'fsspec', 'xlsxwriter',
        'ipywidgets', 'ipykernel', 'jupyter_client', 'jupyter_core',
        'pygments', 'rich', 'jedi', 'parso', 'traitlets',
        'prompt_toolkit', 'wcwidth', 'decorator',
        'gunicorn', 'pytest', '_pytest', 'pluggy',
        'pydantic', 'pydantic_core',
    ],
    noarchive=False,
    optimize=0,
)

# ---- Qt 二进制裁剪：只保留 QtWidgets/QtCore/QtGui 所需 ----
# 本程序是纯窗口 + 光栅图表，不需要软件 OpenGL 回退库、PDF 模块、Qt 翻译文件。
def _drop(name):
    return any(s in name for s in ('opengl32sw', 'Qt6Pdf', 'translations'))

a.binaries = [b for b in a.binaries if not _drop(b[0])]
a.datas = [d for d in a.datas if not _drop(d[0])]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='客户管理工具',
    icon='app_icon.ico',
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
    exe,
    a.binaries,
    a.datas,
    a.zipfiles,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='客户管理工具',
)
