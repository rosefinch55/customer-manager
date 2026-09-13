# -*- coding: utf-8 -*-
"""MainWindow：主窗口，导航与页面切换"""
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QMessageBox, QFileDialog, QFrame, QStackedWidget
)
from PyQt6.QtCore import Qt
import database as db
from theme import STYLESHEET
from utils import show_error
from widgets.side_panel import SidePanel
from pages.customers import CustomerPage
from pages.products import ProductPage
from pages.orders import OrderPage
from pages.stats import StatsPage
from pages.profit_view import CreateViewPage


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('客户数据管理工具')
        self.setMinimumSize(1200, 750)
        self.setStyleSheet(STYLESHEET)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        top_nav = QFrame()
        top_nav.setObjectName('topNav')
        nav_layout = QHBoxLayout(top_nav)
        nav_layout.setContentsMargins(16, 0, 16, 0)
        nav_layout.setSpacing(6)

        logo = QLabel('📊 客户管理')
        logo.setObjectName('navLogo')
        nav_layout.addWidget(logo)
        nav_layout.addSpacing(24)

        self.nav_buttons = {}
        nav_items = [
            ('stats', '📊 统计概览'),
            ('customers', '👥 客户管理'),
            ('products', '📦 商品管理'),
            ('orders', '🧾 消费记录'),
            ('view', '🔗 盈利视图'),
        ]

        for key, text in nav_items:
            btn = QPushButton(text)
            btn.setProperty('class', 'topNavBtn')
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, k=key: self.switch_page(k))
            nav_layout.addWidget(btn)
            self.nav_buttons[key] = btn

        nav_layout.addStretch()

        export_btn = QPushButton('📤 导出Excel')
        export_btn.setObjectName('exportBtn')
        export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        export_btn.clicked.connect(self.export_data)
        nav_layout.addWidget(export_btn)

        main_layout.addWidget(top_nav)

        content = QFrame()
        content.setObjectName('contentArea')
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        page_container = QWidget()
        page_layout = QVBoxLayout(page_container)
        page_layout.setContentsMargins(0, 0, 0, 0)

        self.side_panel = SidePanel('', self)

        self.stacked = QStackedWidget()
        self.pages = {
            'stats': StatsPage(),
            'customers': CustomerPage(self),
            'products': ProductPage(self),
            'orders': OrderPage(self),
            'view': CreateViewPage(self),
        }
        for key, page in self.pages.items():
            self.stacked.addWidget(page)

        page_layout.addWidget(self.stacked)
        content_layout.addWidget(page_container, 1)
        content_layout.addWidget(self.side_panel)

        main_layout.addWidget(content, 1)
        self.switch_page('stats')

    def switch_page(self, key):
        self.side_panel.close_panel()
        for k, btn in self.nav_buttons.items():
            btn.setProperty('class', 'topNavBtn')
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if key in self.nav_buttons:
            self.nav_buttons[key].setProperty('class', 'topNavBtn topNavBtn_active')
            self.nav_buttons[key].style().unpolish(self.nav_buttons[key])
            self.nav_buttons[key].style().polish(self.nav_buttons[key])

        if key == 'stats':
            self.pages['stats'].load_stats()
        elif key == 'customers':
            self.pages['customers'].load_data()
        elif key == 'products':
            self.pages['products'].load_data()
        elif key == 'orders':
            self.pages['orders'].load_data()
        elif key == 'view':
            self.pages['view'].load_data()

        idx = list(self.pages.keys()).index(key)
        self.stacked.setCurrentIndex(idx)

    def export_data(self):
        filepath, _ = QFileDialog.getSaveFileName(
            self, '导出Excel', '客户数据导出.xlsx',
            'Excel文件 (*.xlsx)'
        )
        if filepath:
            try:
                db.export_to_excel(filepath)
                QMessageBox.information(self, '成功', f'数据已导出到:\n{filepath}')
            except Exception as e:
                show_error(self, '导出失败', e)
