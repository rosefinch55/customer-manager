# -*- coding: utf-8 -*-
"""BasePage：新界面所有页面的基类。

承载两件事：
1. **可测试性契约**：`confirm/notify` 可注入（默认才弹 QMessageBox），页面级可编程 API
   （refresh / apply_search / set_time_range / snapshot…）让测试不经鼠标即可驱动全部交互。
2. **状态订阅**：页面按需订阅 AppState 的 search/months 信号重渲染。

这些不是测试后门 —— confirm/notify 注入本身也是良好设计，便于统一交互反馈。
"""
from PyQt6.QtWidgets import QWidget


class BasePage(QWidget):
    PAGE_KEY = 'base'

    def __init__(self, state, app_window=None, parent=None):
        super().__init__(parent)
        self.state = state
        self.app_window = app_window
        # 可注入：默认实现才弹阻塞模态框，测试替换为恒真/静默即可无人值守
        self.confirm = self._default_confirm
        self.notify = self._default_notify
        self.setObjectName(f'page_{self.PAGE_KEY}')

    # ------------------------------------------------------------------
    # 默认可注入实现
    # ------------------------------------------------------------------
    def _default_confirm(self, title, msg):
        from PyQt6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self, title, msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        return reply == QMessageBox.StandardButton.Yes

    def _default_notify(self, title, msg):
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.information(self, title, msg)

    # ------------------------------------------------------------------
    # 页面级可编程 API
    # ------------------------------------------------------------------
    def refresh(self):
        raise NotImplementedError

    def apply_search(self, text):
        self.state.set_search(text)

    def set_time_range(self, months):
        self.state.set_months(int(months))

    def current_filter(self):
        return 'all'

    def row_count(self):
        return 0

    def selected_id(self):
        return None

    def snapshot(self):
        """纯数据字典，供测试断言当前页状态。"""
        return {
            'page': self.PAGE_KEY,
            'row_count': self.row_count(),
            'filter': self.current_filter(),
            'search': self.state.search,
            'months': self.state.months,
            'selected_id': self.selected_id(),
        }

    # ------------------------------------------------------------------
    # 与壳协作
    # ------------------------------------------------------------------
    def open_panel(self, title, fields, data, on_save):
        if self.app_window is not None:
            self.app_window.open_panel(title, fields, data, on_save)

    def close_panel(self):
        """关闭右侧编辑面板（点左侧列表换行时调用，防「编辑态残留」）。"""
        if self.app_window is not None:
            self.app_window.close_panel()

    def panel_open(self):
        return bool(self.app_window is not None and self.app_window.panel_open())

    def _connect_state(self, search=False, months=False):
        if search:
            self.state.searchChanged.connect(lambda *_a: self.refresh())
        if months:
            self.state.monthsChanged.connect(lambda *_a: self.refresh())
