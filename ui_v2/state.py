# -*- coding: utf-8 -*-
"""AppState：新界面的单一事实源。

采用「MainWindow 持有 AppState」而非全局单例：便于测试注入、避免类级可变状态。
每个页面订阅这里的信号重渲染，页面的可编程接口（apply_filter/set_loss_only…）
本质上只是改这里的字段再触发信号。
"""
from PyQt6.QtCore import QObject, pyqtSignal


class AppState(QObject):
    """全局搜索词 / 时间范围 / 各页筛选 / 当前选中项。

    信号语义：
      - searchChanged(str)  ：全局搜索词变化（跨客户/货品/流水三页）
      - monthsChanged(int)  ：时间范围变化（0=全部, 12/6/3 个月）
      - filtersChanged()    ：任一页的本地筛选变化
      - selectionChanged()  ：选中项变化（详情重渲染）
    """
    searchChanged = pyqtSignal(str)
    monthsChanged = pyqtSignal(int)
    filtersChanged = pyqtSignal()
    selectionChanged = pyqtSignal()

    # 时间范围档位：全部 / 近 12 / 近 6 / 近 3 个月（循环切换，默认「全部」）
    RANGE_OPTIONS = [(0, '全部时间'), (12, '近 12 个月'), (6, '近 6 个月'), (3, '近 3 个月')]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.search = ''
        self.months = 0
        self.customer_filter = 'all'      # all|core|active|sleep|never|disabled
        self.product_filter = 'all'       # all|stock|sold|nojade|noorigin
        self.order_loss_only = False
        self.order_keyword = ''
        self.show_disabled_customers = False   # 客户页各视图是否包含停用客户（默认不含）
        self.selected_customer_id = None
        self.selected_product_id = None
        self.selected_order_seq = None

    # ------------------------------------------------------------------
    # 全局搜索 / 时间范围
    # ------------------------------------------------------------------
    def set_search(self, text):
        text = (text or '').strip()
        if text != self.search:
            self.search = text
            self.searchChanged.emit(self.search)

    def set_months(self, months):
        months = int(months)
        if months != self.months:
            self.months = months
            self.monthsChanged.emit(self.months)

    def cycle_months(self):
        """按 全部 → 12 → 6 → 3 → 全部 循环，返回新的 months。"""
        keys = [k for k, _ in self.RANGE_OPTIONS]
        i = keys.index(self.months) if self.months in keys else 0
        new = keys[(i + 1) % len(keys)]
        self.set_months(new)
        return new

    def range_label(self):
        return dict(self.RANGE_OPTIONS).get(self.months, '全部时间')

    # ------------------------------------------------------------------
    # 页面筛选
    # ------------------------------------------------------------------
    def set_customer_filter(self, key):
        if key != self.customer_filter:
            self.customer_filter = key
            self.filtersChanged.emit()

    def set_product_filter(self, key):
        if key != self.product_filter:
            self.product_filter = key
            self.filtersChanged.emit()

    def set_order_loss_only(self, flag):
        flag = bool(flag)
        if flag != self.order_loss_only:
            self.order_loss_only = flag
            self.filtersChanged.emit()

    def reset_filters(self):
        """跨页跳转前清搜索；各页筛选由调用方显式注入。"""
        changed = False
        if self.search:
            self.search = ''
            self.searchChanged.emit('')
            changed = True
        self.filtersChanged.emit()
        return changed

    # ------------------------------------------------------------------
    # 选中项
    # ------------------------------------------------------------------
    def set_selected_customer(self, cid):
        if cid != self.selected_customer_id:
            self.selected_customer_id = cid
            self.selectionChanged.emit()

    def set_selected_product(self, pid):
        if pid != self.selected_product_id:
            self.selected_product_id = pid
            self.selectionChanged.emit()

    def set_selected_order(self, seq):
        if seq != self.selected_order_seq:
            self.selected_order_seq = seq
            self.selectionChanged.emit()
