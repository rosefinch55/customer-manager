# -*- coding: utf-8 -*-
"""列宽运行时量测：宽度必须按**当前机器的真实字体 + 真实单元格内边距**算。

历史教训（本文件被反复回补的原因）：
硬编码列宽、或硬编码「单元格左右 padding」，只要与实际渲染有出入，长文本就会被
ElideRight 吃掉尾巴 ——「¥2,0…」「2026-09…」，且**开发机永远复现不了**。

三次错误尝试：
  1) 硬编码像素列宽 → 用户机字体更宽就断；
  2) 硬编码「左右共 24px」，后来又猜「≈30px」→ 都是猜的，没有依据；
  3) 用 ``QStyle.SE_ItemViewItemText`` 实测 → 在 QStyleSheetStyle 下量出的矩形
     等于整格宽，**单侧扣除恒为 0**，判据反而更乐观，直接漏判（实测已验证）。

现在的做法（有据可依）：
  * **扣除量不猜也不"量"** —— 直接从 ``theme.V2_STYLESHEET`` 解析
    ``QTableWidget::item { padding: Apx Bpx }`` 的 B（左右内边距），QSS 改了这里
    自动跟着改；
  * **宽度闭环** —— 用与绘制同款的 ``QFontMetrics.elidedText`` 回验，谁会被省略就
    给谁加宽；
  * **cellWidget 列单独量** —— 名字/标签是 ``setCellWidget`` 塞进格的，不走
    QStyledItemDelegate，改用控件自身的 ``sizeHint()``（ElidedLabel 的 sizeHint
    等于完整文本宽）；
  * **留白要吃掉** —— 合计小于可视宽时把余量按权重分给每一列（``fill_viewport``）；
    超出时按 ``min_widths`` 收缩，**绝不压到会截断的宽度以下**。
"""
import re

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFontMetrics
from PyQt6.QtWidgets import QWidget

SAFETY = 6            # 抗字体 hinting / 像素取整的安全余量
MIN_VIEWPORT = 100    # viewport 小于此值说明控件尚未布局，量测结果不可信
_FALLBACK_PAD_X = 12.0

_pad_x = None


def cell_pad_x():
    """``QTableWidget::item`` 的**单侧**水平 padding（从实际 QSS 解析，缺省 12）。"""
    global _pad_x
    if _pad_x is not None:
        return _pad_x
    pad = _FALLBACK_PAD_X
    try:
        from ui_v2 import theme
        ss = getattr(theme, 'V2_STYLESHEET', '') or ''
        m = re.search(r'QTableWidget::item\s*\{([^{}]*)\}', ss)
        if m:
            pm = re.search(r'padding\s*:\s*([\d.]+)px(?:\s+([\d.]+)px)?', m.group(1))
            if pm:
                pad = float(pm.group(2) or pm.group(1))
    except Exception:
        pass
    _pad_x = pad
    return _pad_x


def _reserve():
    """列宽里**不可用于文本**的像素总量（左右扣除 + 安全余量）。"""
    return 2.0 * cell_pad_x() + SAFETY


def col_width(table, header, samples=(), minimum=0, extra=10):
    """兼容旧接口：只按字体量宽，不做闭环回验（新代码请用 ``fit_width``）。"""
    fm = QFontMetrics(table.font())
    need = fm.horizontalAdvance(header)
    for s in samples:
        w = fm.horizontalAdvance(str(s))
        if w > need:
            need = w
    return max(int(minimum), int(need + _reserve()) + extra)


def fit_width(table, header, samples=(), minimum=0, extra=4, cap=None,
              step=2, max_rounds=120):
    """自校验列宽：按字体量出宽度，再用**省略号判定**闭环回验，不够就继续加宽。

    判据里的可用宽 = 列宽 − ``_reserve()``（真实 padding + 安全余量），因此闭环
    结论与 Qt 真正绘制时的省略行为一致。
    """
    fm = QFontMetrics(table.font())
    reserve = _reserve()

    need = fm.horizontalAdvance(header)
    texts = [str(s) for s in samples]
    for s in texts:
        w = fm.horizontalAdvance(s)
        if w > need:
            need = w

    def elides(cand):
        avail = int(cand - reserve)
        if avail <= 0:
            return True
        if fm.elidedText(header, Qt.TextElideMode.ElideRight, avail) != header:
            return True
        return any(fm.elidedText(s, Qt.TextElideMode.ElideRight, avail) != s
                   for s in texts)

    width = max(int(minimum), int(need + reserve) + extra)
    rounds = 0
    while elides(width) and rounds < max_rounds:
        nxt = width + step
        if cap is not None and nxt > cap:
            break
        width = nxt
        rounds += 1
    if cap is not None:
        width = min(width, cap)
    return int(width)


def widget_width(table, col, extra=8, minimum=0, cap=None):
    """cellWidget 列的**内容宽**：控件 ``sizeHint().width()`` 的最大值 + 实测外边距。

    ``setCellWidget`` 塞进去的控件不是铺满整格的，Qt 会留一圈内缩；这个量直接从
    ``列宽 − 控件实际宽`` 实测（不猜）。返回 ``None`` 表示该列还没有 cellWidget。
    """
    need = 0
    offset = 0
    for r in range(table.rowCount()):
        w = table.cellWidget(r, col)
        if w is None:
            continue
        try:
            w.ensurePolished()
            # 子控件（TagLabel 等）也要 polish：QSS 的 padding/font-size 不 polish
            # 就不进 sizeHint，量出来会偏小 —— 实测「在库 1」标签因此被裁。
            for ch in w.findChildren(QWidget):
                ch.ensurePolished()
            lay = w.layout()
            if lay is not None:
                lay.activate()
        except RuntimeError:
            continue
        need = max(need, w.sizeHint().width())
        if w.width() > 0:
            offset = max(offset, int(table.columnWidth(col)) - int(w.width()))
    if need <= 0:
        return None
    # setCellWidget 的控件被 Qt 放进「文字矩形」里，四周内缩正好等于 item 的左右
    # padding（实测列宽 − 控件宽 = 24 = 2×12）。控件还没布局时量不到，用 2×padding
    # 兜底，否则算出来的列会少了这 24px，把标签压变形。
    chrome = max(offset, int(round(2 * cell_pad_x())))
    w = int(need + chrome + extra)
    if cap is not None:
        w = min(w, cap)
    return max(int(minimum), w)


def fill_viewport(table, widths, weights=None, shrink_order=(), floor=90,
                  min_widths=None):
    """让各列合计正好铺满可视宽：消除右侧大片留白，也避免横向滚动条。

    * **有余量**：按 ``weights``（分配权重，缺省用各列现宽）比例分摊到每一列。
      不能全给某一列 —— 历史上把货品列一路撑到 552px，名称左对齐后右侧空出
      385px，反而被用户判为「列宽不合适」。均匀铺满才像一张完整的表。
    * **超出**：按 ``shrink_order`` 依次压缩，每列最多压到 ``min_widths[列]``
      （= 不截断的最小宽），**绝不会把某列压到会出省略号**。若压完仍放不下，
      就保持最小宽、由表格出横向滚动条 —— 宁可滚动，不可截断。

    就地修改 ``widths``，返回最终总宽。
    """
    vp = table.viewport().width()
    if vp <= MIN_VIEWPORT:            # 未布局：可视宽不可信，原样保留
        return int(sum(widths.values()))

    spare = vp - sum(widths.values()) - 2      # 留 2px 防取整后闪出横向滚动条

    if spare > 0:
        keys = sorted(widths)
        base = weights or {k: max(int(widths[k]), 1) for k in keys}
        base = {k: max(int(base.get(k, widths[k])), 1) for k in keys}
        total_base = sum(base.values()) or 1
        acc = 0
        for i, k in enumerate(keys):
            if i == len(keys) - 1:
                add = spare - acc                # 末列吸收取整残差，保证精确铺满
            else:
                add = int(spare * base[k] / total_base)
                acc += add
            widths[k] = int(widths[k] + add)
    else:
        need = -spare
        lo = min_widths or {}
        for c in shrink_order:
            if need <= 0:
                break
            low = int(lo.get(c, floor))
            room = int(widths.get(c, 0)) - low
            if room <= 0:
                continue
            take = min(room, need)
            widths[c] = int(widths[c] - take)
            need -= take
    return int(sum(widths.values()))
