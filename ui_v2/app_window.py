# -*- coding: utf-8 -*-
"""MainWindowV2：新界面外壳。

左侧导航（品牌区 + 5 导航项 + 底部数据状态）+ 顶栏（全局搜索 + 时间范围 chip +
导出 Excel + ＋ 记一笔）+ QStackedWidget 页面容器 + 复用侧边表单面板。

持有 AppState 并下发给每个页面；跨页跳转统一走 goto()。
"""
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
    QStackedWidget, QLineEdit, QMessageBox, QFileDialog, QApplication
)
from PyQt6.QtCore import Qt

import database as db
from utils import show_error
from ui_v2.components.side_panel_v2 import SidePanelV2
from ui_v2 import theme
from ui_v2.icon_util import app_icon, app_icon_pixmap
from ui_v2.state import AppState
from ui_v2.pages.overview import OverviewPage
from ui_v2.pages.customers import CustomerPage
from ui_v2.pages.products import ProductPage
from ui_v2.pages.orders import OrderPage
from ui_v2.pages.analysis import AnalysisPage

NAV_ITEMS = [
    ('overview', '◈', '概览'),
    ('customers', '◍', '客户'),
    ('products', '◇', '货品'),
    ('orders', '≡', '流水'),
    ('analysis', '◐', '分析'),
]


class MainWindowV2(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('mainWindowV2')
        self.setWindowTitle('玉鉴 · 客户管理')
        # 标题栏图标：不设则用系统默认图标，任务栏也会跟着变成 python 图标
        self.setWindowIcon(app_icon())
        self.setMinimumSize(1080, 680)
        self._apply_window_size()
        self.setStyleSheet(theme.V2_STYLESHEET)

        self.state = AppState(self)

        # 可注入：Excel 导出路径 & 提示弹窗（测试用，避免 QFileDialog 阻塞）
        self.export_path_override = None
        self.notify = self._default_notify

        self._current_key = 'overview'
        self._nav_buttons = {}

        central = QWidget()
        central.setObjectName('v2Root')
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_side_nav())

        right = QWidget()
        right.setObjectName('pageContainer')
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rl.addWidget(self._build_top_bar())

        self.stack = QStackedWidget()
        self.stack.setObjectName('pageStack')
        self.pages = {
            'overview': OverviewPage(self.state, self),
            'customers': CustomerPage(self.state, self),
            'products': ProductPage(self.state, self),
            'orders': OrderPage(self.state, self),
            'analysis': AnalysisPage(self.state, self),
        }
        for key, _icon, _txt in NAV_ITEMS:
            self.stack.addWidget(self.pages[key])
        rl.addWidget(self.stack, 1)
        root.addWidget(right, 1)

        self.side_panel = SidePanelV2('', self)
        root.addWidget(self.side_panel)

        self.goto('overview')

    # ------------------------------------------------------------------
    def _apply_window_size(self):
        """最小 1080×680；屏幕够大就用 1280×780（比原 1152×720 各加 128/60，给流水页
        「成交时间」、货品页「编号」留出完整列宽），屏幕不够再按可用区域 92% 兜底，
        下限不低于最小尺寸。"""
        screen = QApplication.primaryScreen()
        if screen is None:
            self.resize(1280, 780)
            return
        avail = screen.availableGeometry()
        if avail.width() >= 1280 and avail.height() >= 780:
            w, h = 1280, 780
        else:
            w = max(self.minimumWidth(), int(avail.width() * 0.92))
            h = max(self.minimumHeight(), int(avail.height() * 0.92))
            # 小屏兜底也别小于原设计尺寸，避免列又被挤窄
            w = min(max(w, 1152), avail.width())
            h = min(max(h, 720), avail.height())
        self.resize(w, h)
        self.move(avail.center().x() - w // 2, avail.center().y() - h // 2)

    # ------------------------------------------------------------------
    def _build_side_nav(self):
        nav = QFrame()
        nav.setObjectName('sideNav')
        nav.setFixedWidth(212)
        lay = QVBoxLayout(nav)
        lay.setContentsMargins(12, 24, 12, 12)
        lay.setSpacing(28)

        brand = QWidget()
        bl = QHBoxLayout(brand)
        bl.setContentsMargins(10, 0, 10, 0)
        bl.setSpacing(10)
        # 品牌图标：优先用 app_icon.ico 缩放渲染；资源缺失才退回绿色渐变方块
        mark = QLabel()
        mark.setFixedSize(30, 30)
        # 按屏幕缩放比出图（125% 缩放下若只给 30 物理像素，会被拉到 37.5 显示 → 发虚）
        pm = app_icon_pixmap(30, mark.devicePixelRatioF())
        if pm is not None and not pm.isNull():
            mark.setPixmap(pm)
            mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
            mark.setStyleSheet('background: transparent;')
        else:
            mark.setStyleSheet(
                'background: qlineargradient(x1:0, y1:0, x2:1, y2:1, '
                'stop:0 #2f7a63, stop:0.5 #8bbcaa, stop:1 #4a9c7d); border-radius: 9px;')
        bl.addWidget(mark)
        txt = QWidget()
        tl = QVBoxLayout(txt)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(0)
        nm = QLabel('客户管理')
        nm.setObjectName('navBrandName')
        sub = QLabel('玉鉴')
        sub.setObjectName('navBrandSub')
        tl.addWidget(nm)
        tl.addWidget(sub)
        bl.addWidget(txt)
        bl.addStretch()
        lay.addWidget(brand)

        nav_list = QWidget()
        nl = QVBoxLayout(nav_list)
        nl.setContentsMargins(0, 0, 0, 0)
        nl.setSpacing(2)
        for key, icon, text in NAV_ITEMS:
            btn = QPushButton(f'{icon}  {text}')
            btn.setObjectName(f'nav_{key}')
            btn.setProperty('class', 'navBtn')
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, k=key: self.goto(k))
            nl.addWidget(btn)
            self._nav_buttons[key] = btn
        lay.addWidget(nav_list)

        lay.addStretch()

        foot = QFrame()
        fl = QVBoxLayout(foot)
        fl.setContentsMargins(12, 12, 12, 0)
        fl.setSpacing(4)
        k = QLabel('数据状态')
        k.setObjectName('dataStatusKey')
        v = QLabel('自动备份正常 · 已就绪')
        v.setObjectName('dataStatusValue')
        fl.addWidget(k)
        fl.addWidget(v)
        foot.setStyleSheet(f'border-top: 1px solid {theme.LINE_2};')
        lay.addWidget(foot)
        return nav

    def _build_top_bar(self):
        bar = QFrame()
        bar.setObjectName('topBar')
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(24, 16, 24, 16)
        lay.setSpacing(12)

        self.search_box = QLineEdit()
        self.search_box.setObjectName('topSearch')
        self.search_box.setPlaceholderText('搜客户、货品、单号 —— 试试「客户A」')
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self.on_search)
        lay.addWidget(self.search_box, 1)

        self.time_chip = QPushButton(self.state.range_label())
        self.time_chip.setObjectName('timeRangeChip')
        self.time_chip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.time_chip.setProperty('class', 'chip')
        self.time_chip.clicked.connect(self.on_time_range)
        lay.addWidget(self.time_chip)

        self.export_btn = QPushButton('导出 Excel')
        self.export_btn.setObjectName('exportBtn')
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.setProperty('class', 'chip')
        self.export_btn.clicked.connect(self.export_data)
        lay.addWidget(self.export_btn)

        self.add_btn = QPushButton('＋ 记一笔')
        self.add_btn.setObjectName('addRecordBtn')
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.setProperty('class', 'btn_primary')
        self.add_btn.clicked.connect(self.open_record_form)
        lay.addWidget(self.add_btn)
        return bar

    # ------------------------------------------------------------------
    # 提示
    # ------------------------------------------------------------------
    def _default_notify(self, title, msg):
        QMessageBox.information(self, title, msg)

    # ------------------------------------------------------------------
    # 跨页跳转
    # ------------------------------------------------------------------
    def goto(self, page_key, **filters):
        if page_key not in self.pages:
            return
        if 'customer_filter' in filters:
            self.state.set_customer_filter(filters['customer_filter'])
        if 'product_filter' in filters:
            self.state.set_product_filter(filters['product_filter'])
        if 'order_loss_only' in filters:
            self.state.set_order_loss_only(filters['order_loss_only'])
        if filters.get('keyword') is not None:
            self.search_box.setText(filters['keyword'])
            self.state.set_search(filters['keyword'])
        self._set_active(page_key)

    def switch_page(self, page_key):
        self.goto(page_key)

    def _set_active(self, page_key):
        self._current_key = page_key
        # 换页时关闭右侧编辑面板：否则新页面右边会挂着一张属于上一页的表单
        self.close_panel()
        for key, btn in self._nav_buttons.items():
            btn.setProperty('class', 'navBtn_active' if key == page_key else 'navBtn')
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.stack.setCurrentWidget(self.pages[page_key])
        self.pages[page_key].refresh()

    # ------------------------------------------------------------------
    # 顶栏交互
    # ------------------------------------------------------------------
    def on_search(self, text):
        prev = self._current_key
        self.state.set_search(text)
        if text and prev in ('overview', 'analysis'):
            # 在概览/分析页输入搜索词时，自动跳到最可能有结果的客户页（照抄设计稿 JS）
            self.goto('customers')
        elif prev not in ('customers', 'products', 'orders'):
            # 这几页已由 searchChanged 触发刷新，其它页补一次
            self.pages[prev].refresh()

    def on_time_range(self):
        self.state.cycle_months()
        self.time_chip.setText(self.state.range_label())
        self.time_chip.setProperty('class', 'chip_on' if self.state.months > 0 else 'chip')
        self.time_chip.style().unpolish(self.time_chip)
        self.time_chip.style().polish(self.time_chip)

    def open_record_form(self):
        self.pages['orders'].open_add_form()

    def open_panel(self, title, fields, data, on_save):
        self.side_panel.open_for(title, fields, data, on_save=on_save)

    def close_panel(self):
        """关闭右侧编辑面板。切页 / 点列表换行时调用，避免「编辑态残留」。"""
        if self.side_panel.isVisible():
            self.side_panel.close_panel()

    def panel_open(self):
        return self.side_panel.isVisible()

    def export_data(self):
        path = self.export_path_override
        if not path:
            path, _ = QFileDialog.getSaveFileName(
                self, '导出Excel', '客户数据导出.xlsx', 'Excel文件 (*.xlsx)')
        if not path:
            return False
        try:
            db.export_to_excel(path)
            self.notify('成功', f'数据已导出到:\n{path}')
            return True
        except Exception as e:
            show_error(self, '导出失败', e)
            return False
