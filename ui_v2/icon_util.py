# -*- coding: utf-8 -*-
"""图标资源定位：源码运行与 PyInstaller 打包后统一取到同一份 app_icon.ico。

PyInstaller 单目录打包后，资源被解包到 sys._MEIPASS；源码运行时就在项目根。
两个位置都试一遍，避免「打包后图标丢失」这类只在 exe 里复现的坑。
"""
import os
import sys


def resource_path(name):
    """返回随包分发资源的绝对路径（按候选顺序取第一个真实存在的）。

    候选：exe 同级 → sys._MEIPASS（PyInstaller onedir 解包目录 _internal）→ 项目根。
    都不存在时返回首选路径，由调用方兜底（QIcon 空 / pixmap None）。
    历史坑：spec 的 datas 漏打 app_icon.ico → _MEIPASS 下查无此文件，
    标题栏 + 任务栏 + 品牌区三处图标会同时消失，且**只在打包后复现**。
    """
    cands = []
    if getattr(sys, 'frozen', False):
        cands.append(os.path.join(os.path.dirname(sys.executable), name))
    if hasattr(sys, '_MEIPASS'):
        cands.append(os.path.join(sys._MEIPASS, name))
    here = os.path.dirname(os.path.abspath(__file__))
    cands.append(os.path.join(os.path.dirname(here), name))
    for p in cands:
        if os.path.exists(p):
            return p
    return cands[0]


def app_icon():
    """应用图标 QIcon（文件缺失时返回空 QIcon，不抛异常）。"""
    from PyQt6.QtGui import QIcon
    return QIcon(resource_path('app_icon.ico'))


def set_app_user_model_id(app_id='JadeLedger.CustomerCRM'):
    """Windows 任务栏图标的关键一步 —— 源码运行时**必须**调用。

    坑：任务栏图标默认取**宿主 exe 自带**的图标资源。源码运行时宿主就是
    python.exe，于是底边栏永远是那条蟒蛇，无论 setWindowIcon 设了什么。
    只有进程显式声明 AppUserModelID 后，Windows 才会改用窗口自身图标
    （WM_GETICON）。打包成 exe 后宿主即自家 exe，这一步则非必需但无害。
    必须在创建/显示任何窗口之前调用。
    """
    if sys.platform != 'win32':
        return False
    try:
        import ctypes
        fn = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        fn.argtypes = [ctypes.c_wchar_p]
        fn.restype = ctypes.HRESULT
        return fn(app_id) == 0
    except Exception:
        return False       # 非 Windows / 老系统：降级，不影响启动


def app_icon_pixmap(size):
    """按指定像素尺寸渲染品牌区小图标；源图缺失时返回 None 让调用方降级。"""
    from PyQt6.QtGui import QPixmap
    path = resource_path('app_icon.ico')
    if not os.path.exists(path):
        return None
    pm = QPixmap(path)
    if pm.isNull():
        return None
    from PyQt6.QtCore import Qt
    return pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                     Qt.TransformationMode.SmoothTransformation)
