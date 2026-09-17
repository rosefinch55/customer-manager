# -*- coding: utf-8 -*-
"""客户管理工具：程序入口。

默认打开**新界面**（ui_v2）；`python main.py --classic` 转交经典版（旧界面）。
经典版也可用 `python main_classic.py` 直接启动 —— 二者完全等价。

启动顺序：自动备份数据库 → 检查并迁移表结构 → 打开主窗口。
"""
import sys
import traceback

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QColor, QPalette

from utils import log_error
from ui_v2.icon_util import app_icon, set_app_user_model_id


def _excepthook(exc_type, exc_value, exc_tb):
    """全局兜底：未捕获异常写日志，不让程序无声闪退"""
    log_error('未捕获异常', ''.join(traceback.format_exception(exc_type, exc_value, exc_tb)))
    sys.__excepthook__(exc_type, exc_value, exc_tb)


def _apply_v2_palette(app):
    """新界面调色板：贴合设计稿的暖白底 #f4f2ee / 深墨字 #1c1b19。"""
    p = app.palette()
    p.setColor(QPalette.ColorRole.Base, QColor('#ffffff'))
    p.setColor(QPalette.ColorRole.Window, QColor('#f4f2ee'))
    p.setColor(QPalette.ColorRole.Highlight, QColor('#e9f2ee'))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor('#2f7a63'))
    p.setColor(QPalette.ColorRole.Text, QColor('#1c1b19'))
    p.setColor(QPalette.ColorRole.Button, QColor('#ffffff'))
    p.setColor(QPalette.ColorRole.ButtonText, QColor('#1c1b19'))
    p.setColor(QPalette.ColorRole.WindowText, QColor('#1c1b19'))
    app.setPalette(p)


def main():
    sys.excepthook = _excepthook

    classic = '--classic' in sys.argv[1:]

    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    # 图标：先声明 AppUserModelID，再设**应用级**图标（只设窗口级的话，
    # 任务栏仍会显示宿主 python.exe 的图标）。详见 icon_util.set_app_user_model_id。
    set_app_user_model_id()
    app.setWindowIcon(app_icon())

    if classic:
        # 经典版：完全走旧路径，界面一行不改
        import main_classic
        main_classic.apply_classic_palette(app)
        main_classic.startup_database()
        window = main_classic.build_window()
    else:
        # 新界面（默认）
        import main_classic
        _apply_v2_palette(app)
        main_classic.startup_database()
        from ui_v2.app_window import MainWindowV2
        window = MainWindowV2()

    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
