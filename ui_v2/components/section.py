# -*- coding: utf-8 -*-
"""section：新界面通用小组件与格式化助手。

集中放置「格式化 + 小控件」，避免五个页面各写一份 money/gram/标签逻辑而出现
同一笔金额在不同页面显示不一致。
"""
import math

from PyQt6.QtWidgets import (QLabel, QWidget, QHBoxLayout, QVBoxLayout, QFrame,
                             QSizePolicy, QApplication)
from PyQt6.QtCore import Qt, QRect, QObject, QEvent, QSize
from PyQt6.QtGui import QPainter, QColor, QLinearGradient, QBrush

from ui_v2 import theme


# ===================================================================
# 格式化（对齐设计稿 JS 的 money()/gram()）
# ===================================================================
def fmt_money(v):
    """金额简写：>=1 万显示 x.xx万（去尾零），否则千分位整数；空值显示 —。"""
    if v is None:
        return '—'
    try:
        val = float(v)
    except (TypeError, ValueError):
        return '—'
    if math.isnan(val):
        return '—'
    if abs(val) >= 10000:
        s = f'{val / 10000:.2f}'.rstrip('0').rstrip('.')
        return f'¥{s}万'
    return f'¥{round(val):,}'


def fmt_money_full(v):
    """完整金额（详情页字段用），保留两位小数。"""
    if v is None:
        return '—'
    try:
        val = float(v)
    except (TypeError, ValueError):
        return '—'
    if math.isnan(val):
        return '—'
    return f'¥{val:,.2f}'


def fmt_gram(v):
    if v is None:
        return '—'
    try:
        val = float(v)
    except (TypeError, ValueError):
        return '—'
    if math.isnan(val):
        return '—'
    return f'{round(val, 2)} g'


def short_text(text, limit=10):
    s = str(text)
    return s if len(s) <= limit else s[:limit - 1] + '…'


def clean_text(value):
    """把 None / NaN / NaT / 字面量 'nan''NaT''None' 统一归一成空串。

    显示层的最后一道闸：数值列里残留的 float('nan') 若直接 str() 会变成字符串 'nan'
    漏到界面上，这里统一吃掉。
    """
    if value is None:
        return ''
    # float('nan') 是唯一「不等于自身」的值，可据此识别 NaN / NaT
    if isinstance(value, float) and value != value:
        return ''
    text = str(value)
    return '' if text in ('nan', 'NaT', 'None') else text


def disp(value, empty='—'):
    """显示层统一空值兜底：空 / NaN / NaT → empty（默认『—』）。所有文本单元格都走它。"""
    text = clean_text(value)
    return text if text != '' else empty


def repolish(widget):
    """改过 QSS 的 class 属性后必须 unpolish+polish，样式才会重算。"""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


# ===================================================================
# 小控件
# ===================================================================
class ElidedLabel(QLabel):
    """单行省略标签：宽度不够时尾部「…」截断，被截断才挂 tooltip 补全名。

    表格里用 setCellWidget 塞的自定义控件不走 QStyledItemDelegate，Qt 不会帮着省略，
    列一窄就直接把字硬切掉（客户名被切成「羊」「一二」）。名字这种「看全才有用」的
    字段必须省略号 + 悬停可见全文。

    sizeHint / minimumSizeHint 必须**只看完整文本**：QLabel 的 sizeHint 是按当前 text
    算的，若让它跟着省略号走，会出现「先被压小 → 省略 → sizeHint 变小 → 布局只给这么
    点宽 → 永远只有一个『…』」的自锁（实测 14 行里 8 行只剩一个点）。
    """

    def __init__(self, text='', parent=None):
        super().__init__(parent)
        self._full = text or ''
        self.setText(self._full)

    def sizeHint(self):
        # +2 是**必须的取整余量**：horizontalAdvance 返回的是取整后的整数，真实
        # 文本宽往往是 40.4 这种小数；QLabel 若正好按 40 给宽，elidedText 拿 40
        # 去比 40.4 会判定"放不下"→ 明明列很宽也照样出「Sher…」。实测
        # elidedText(s, adv) 会截断、elidedText(s, adv+2) 才回原文。
        return QSize(self.fontMetrics().horizontalAdvance(self._full) + 2,
                     super().sizeHint().height())

    def minimumSizeHint(self):
        # 允许布局把它压到 0：窄的时候靠省略号而不是撑破单元格
        return QSize(0, super().minimumSizeHint().height())

    def setText(self, text):
        self._full = text or ''
        self._apply_elide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_elide()

    def _apply_elide(self):
        """按当前实际宽度重算省略文本；宽度还没定下来（<=0）时先不动。"""
        w = self.width()
        if w <= 0:
            return
        elided = self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight, w)
        if super().text() != elided:
            super().setText(elided)
        self.setToolTip(self._full if elided != self._full else '')


class TagLabel(QLabel):
    """设计稿里的 .tag-* 小标签。kind ∈ core/new/cold/stock/sold/loss/warn。"""

    def __init__(self, text='', kind='new', parent=None):
        super().__init__(text, parent)
        self.setProperty('class', f'tag{kind.capitalize()}')
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def sizeHint(self):
        # 同 ElidedLabel：多留 2px 取整余量，否则标签内文字会被硬裁（QLabel 不省略）
        s = super().sizeHint()
        return QSize(s.width() + 2, s.height())


def make_avatar(text, gold=False, size=44):
    lbl = QLabel(text)
    lbl.setProperty('class', 'avatarGold' if gold else 'avatar')
    lbl.setFixedSize(size, size)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


class MiniBar(QWidget):
    """客户占比迷你条：轨道 + 渐变填充，宽度代表真实 0–100%。"""

    def __init__(self, pct=0.0, parent=None):
        super().__init__(parent)
        self._pct = max(0.0, min(100.0, float(pct)))
        self.setFixedHeight(5)
        self.setMinimumWidth(40)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_pct(self, pct):
        self._pct = max(0.0, min(100.0, float(pct)))
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor('#efece8')))
        painter.drawRoundedRect(rect, 2.5, 2.5)
        w = int(rect.width() * self._pct / 100.0)
        if w > 0:
            grad = QLinearGradient(0, 0, w, 0)
            grad.setColorAt(0.0, QColor(theme.ACCENT))
            grad.setColorAt(1.0, QColor('#6fae97'))
            painter.setBrush(QBrush(grad))
            painter.drawRoundedRect(QRect(0, 0, w, rect.height()), 2.5, 2.5)


class KVRow(QWidget):
    """详情面板的「键 ———— 值」一行。"""

    def __init__(self, key, value, value_widget=None, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        k = QLabel(key)
        k.setProperty('class', 'dlKey')
        lay.addWidget(k)
        lay.addStretch()
        if value_widget is not None:
            lay.addWidget(value_widget)
        else:
            v = QLabel(str(value))
            v.setProperty('class', 'dlValue')
            v.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lay.addWidget(v)


class MiniListRow(QFrame):
    """成交历史/成交记录里的一行：日期 + 名称(+标签) + 金额。"""

    def __init__(self, date_text, name_text, amount_text, is_loss=False, qty=0, parent=None):
        super().__init__(parent)
        self.setProperty('class', 'miniListRow')
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 7, 8, 7)
        lay.setSpacing(10)

        d = QLabel(date_text)
        d.setProperty('class', 'miniListDate')
        d.setFixedWidth(74)
        lay.addWidget(d)

        name = QLabel(name_text)
        name.setTextFormat(Qt.TextFormat.RichText)
        if qty and qty > 1:
            name.setText(f'{name_text} <span style="color:{theme.FAINT};font-size:11px">× {qty}</span>')
        lay.addWidget(name)

        lay.addStretch()

        amt = QLabel(amount_text)
        amt.setProperty('class', 'miniListAmt')
        if is_loss:
            amt.setStyleSheet(f'color: {theme.DOWN};')
        lay.addWidget(amt)


class WheelToScrollFilter(QObject):
    """把子控件吞掉的滚轮事件转发给外层滚动区。

    WHY：matplotlib 的画布（FigureCanvasQTAgg）会接受滚轮事件（为缩放/平移预留），
    导致光标停在图表上时整页滚不动 —— 用户实测「鼠标在图表上就不能下滑」。
    应用里的图表不需要滚轮交互，所以把滚轮原样转交给外层 QScrollArea 的视口，
    恢复整页滚动。过滤器以 widget 为父对象，随控件一起销毁，无需手动清理。
    """

    def __init__(self, scroll_area, parent=None):
        super().__init__(parent)
        self._scroll_area = scroll_area

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Wheel:
            QApplication.sendEvent(self._scroll_area.viewport(), ev)
            return True
        return QObject.eventFilter(self, obj, ev)


def forward_wheel(widget, scroll_area):
    """给 widget 装上滚轮转发过滤器；返回过滤器对象（父对象即 widget，自动随其销毁）。"""
    f = WheelToScrollFilter(scroll_area, parent=widget)
    widget.installEventFilter(f)
    return f
