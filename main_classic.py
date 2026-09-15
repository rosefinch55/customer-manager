# -*- coding: utf-8 -*-
"""经典版入口：只构造旧 MainWindow（根目录 main_window.py），界面一行不改。

用法：
    python main_classic.py
    python main.py --classic        # 完全等价

关于打包：桌面「经典版」快捷方式给**同一个 exe** 加 `--classic` 参数即可，
不必再打第二份 _internal（省约 140MB）。
"""
import sys
import traceback

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QColor, QPalette

from utils import log_error


def _excepthook(exc_type, exc_value, exc_tb):
    """全局兜底：未捕获异常写日志，不让程序无声闪退"""
    log_error('未捕获异常', ''.join(traceback.format_exception(exc_type, exc_value, exc_tb)))
    sys.__excepthook__(exc_type, exc_value, exc_tb)


def apply_classic_palette(app):
    """经典版调色板（与重构前 main.py 逐字一致，保证旧界面观感不变）。"""
    p = app.palette()
    p.setColor(QPalette.ColorRole.Base, QColor('#ffffff'))
    p.setColor(QPalette.ColorRole.Window, QColor('#f7f7f5'))
    p.setColor(QPalette.ColorRole.Highlight, QColor('#f0eeec'))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor('#2d2d2b'))
    p.setColor(QPalette.ColorRole.Text, QColor('#2d2d2b'))
    p.setColor(QPalette.ColorRole.Button, QColor('#ffffff'))
    p.setColor(QPalette.ColorRole.ButtonText, QColor('#2d2d2b'))
    p.setColor(QPalette.ColorRole.WindowText, QColor('#2d2d2b'))
    app.setPalette(p)


def startup_database(parent=None):
    """先备份再迁移：迁移出问题也能从 backups/ 找回数据。"""
    import database as db
    try:
        db.backup_database()
        db.ensure_schema()
    except Exception as e:
        log_error('数据库初始化失败', traceback.format_exc())
        QMessageBox.critical(
            parent, '启动警告',
            f'数据库初始化失败：{e}\n程序将继续打开，但数据可能不完整。')


def build_window():
    """构造经典版主窗口（延迟导入，避免新界面路径下加载旧代码）。"""
    from main_window import MainWindow
    return MainWindow()


def main():
    sys.excepthook = _excepthook
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    apply_classic_palette(app)
    startup_database()
    window = build_window()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
