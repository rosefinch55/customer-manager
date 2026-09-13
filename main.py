# -*- coding: utf-8 -*-
"""客户管理工具：程序入口。

界面组件位于 widgets/，页面位于 pages/，主窗口在 main_window.py，
数据访问层在 database.py。

启动顺序：自动备份数据库 → 检查并迁移表结构 → 打开主窗口。
"""
import sys
import traceback

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QColor, QPalette

import database as db
from main_window import MainWindow
from utils import log_error


def _excepthook(exc_type, exc_value, exc_tb):
    """全局兜底：未捕获异常写日志，不让程序无声闪退"""
    log_error('未捕获异常', ''.join(traceback.format_exception(exc_type, exc_value, exc_tb)))
    sys.__excepthook__(exc_type, exc_value, exc_tb)


def main():
    sys.excepthook = _excepthook

    app = QApplication(sys.argv)
    app.setStyle('Fusion')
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

    # 先备份再迁移：迁移出问题也能从 backups/ 找回数据
    try:
        db.backup_database()
        db.ensure_schema()
    except Exception as e:
        log_error('数据库初始化失败', traceback.format_exc())
        QMessageBox.critical(None, '启动警告',
                             f'数据库初始化失败：{e}\n程序将继续打开，但数据可能不完整。')

    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == '__main__':
    main()
