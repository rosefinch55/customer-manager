# -*- coding: utf-8 -*-
"""客户管理工具：程序入口。

界面组件位于 widgets/，页面位于 pages/，主窗口在 main_window.py，
数据访问层在 database.py。
"""
import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QColor, QPalette

from main_window import MainWindow


def main():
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
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == '__main__':
    main()
