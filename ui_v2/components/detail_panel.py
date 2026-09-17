# -*- coding: utf-8 -*-
"""DetailPanel：右侧详情面板（客户与货品共用）。

一次渲染一位客户 / 一件货品的完整档案，含成交历史/成交记录与操作按钮区。
objectName：`detail_customer` / `detail_product`；测试用 current() 取回当前渲染的数据字典。
"""
from PyQt6.QtWidgets import (
    QFrame, QLabel, QVBoxLayout, QHBoxLayout, QWidget, QPushButton
)
from PyQt6.QtCore import Qt

from ui_v2 import theme
from ui_v2.components.section import (
    fmt_money, fmt_money_full, fmt_gram, make_avatar, KVRow, MiniListRow,
    clean_text, disp, TagLabel,
)


def _clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w:
            # 先 setParent(None) 再 deleteLater：避免旧控件在删除事件被处理前仍以旧几何绘制。
            w.setParent(None)
            w.deleteLater()
        sub = item.layout()
        if sub is not None:
            _clear_layout(sub)


class DetailPanel(QFrame):
    def __init__(self, entity, parent=None, min_width=320):
        super().__init__(parent)
        self.entity = entity
        self.setObjectName(f'detail_{entity}')
        self.setProperty('class', 'card')
        # 默认 320；货品页列多（7 列），需要把详情收窄给左列表腾出商品名宽度
        self.setMinimumWidth(min_width)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.setSpacing(0)

        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(0)
        outer.addLayout(self.body)

        self._actions = QHBoxLayout()
        self._actions.setContentsMargins(0, 16, 0, 0)
        self._actions.setSpacing(8)
        outer.addLayout(self._actions)

        outer.addStretch()
        self._detail = None

    # ------------------------------------------------------------------
    def add_actions(self, buttons):
        for b in buttons:
            self._actions.addWidget(b)
        self._actions.addStretch()

    def current(self):
        """返回当前渲染的数据字典（未渲染时 None）。

        键名沿用**数据库中文列名**，直接来自顾客/货品统计行 `to_dict()`：
          · 客户：客户ID / 昵称 / 性别 / 备注 / 已停用 / 单数 / 累计消费 /
                  最近成交日期 / 距今天数 / 占比
          · 货品：编号 / 商品名 / 玉种 / 产状 / 产地 / 克重 / 价格 / 成本 / 库存 / 置办时间 /
                  图片 / 售出件数 / 销售额 / 利润 / 最近成交日期
        注意：没有 `name` 这类英文字段，测试断言请按上表中文键取值。
        """
        return self._detail

    def clear(self):
        _clear_layout(self.body)
        self._detail = None

    def _base(self, avatar_text, gold, title, meta, tag=None):
        head = QWidget()
        hl = QHBoxLayout(head)
        hl.setContentsMargins(0, 0, 0, 16)
        hl.setSpacing(13)
        hl.addWidget(make_avatar(avatar_text, gold=gold))
        box = QWidget()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(2)
        t = QLabel(title)
        t.setObjectName('detailTitle')
        # 标题行：名字 + 状态标签（如「已停用」）同行；没有标签时保持原样
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(8)
        rl.addWidget(t)
        if tag is not None:
            rl.addWidget(tag)
        rl.addStretch()
        bl.addWidget(row)
        m = QLabel(meta)
        m.setObjectName('detailMeta')
        bl.addWidget(m)
        hl.addWidget(box, 1)
        self.body.addWidget(head)

        self._dl = QVBoxLayout()
        self._dl.setContentsMargins(0, 16, 0, 0)
        self._dl.setSpacing(11)
        self.body.addLayout(self._dl)

    def _dl_row(self, key, value, color=None):
        vw = None
        if color:
            vw = QLabel(str(value))
            vw.setStyleSheet(f'font-size: 12.5px; font-weight: 600; color: {color};')
        self._dl.addWidget(KVRow(key, value, value_widget=vw))

    def _section_label(self, text):
        lbl = QLabel(text)
        lbl.setStyleSheet(f'font-size: 12px; color: {theme.FAINT}; letter-spacing: 1px;')
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(0, 20, 0, 8)
        wl.addWidget(lbl)
        self.body.addWidget(wrap)

    def _mini_list(self, orders, empty_text):
        box = QWidget()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(1)
        if not orders:
            lbl = QLabel(empty_text)
            lbl.setStyleSheet(f'color: {theme.FAINT}; font-size: 12.5px;')
            bl.addWidget(lbl)
        else:
            for o in orders:
                bl.addWidget(MiniListRow(
                    o.get('date', '—'), o.get('name', ''), o.get('amount_text', '—'),
                    is_loss=o.get('loss', False), qty=o.get('qty', 0)))
        self.body.addWidget(box)

    # ------------------------------------------------------------------
    def render_customer(self, row, orders):
        """row: 客户统计一行；orders: [{'date','name','amount_text','loss'}]（倒序）。"""
        self.clear()
        self._detail = dict(row)
        cid = str(row.get('客户ID', ''))
        name = clean_text(row.get('昵称'))
        gender = '男' if int(row.get('性别', 1) or 0) == 1 else '女'

        # 已停用客户：标题行挂灰色「已停用」标签（数据零 QSS 改动，复用 cold 灰系）
        disabled_tag = None
        if int(row.get('已停用', 0) or 0) == 1:
            disabled_tag = TagLabel('已停用', 'cold')
            disabled_tag.setObjectName('tag_customer_disabled')
        self._base(name[:1] or '客', False, name, f'客户 {cid} · {gender}',
                   tag=disabled_tag)

        amount = row.get('累计消费', 0) or 0
        self._dl_row('累计消费', fmt_money(amount))
        self._dl_row('成交笔数', f"{int(row.get('单数', 0) or 0)} 笔")
        share = float(row.get('占比', 0) or 0)
        self._dl_row('营业额占比', f'{share:.1f}%', color=theme.WARN if share > 50 else None)
        days = row.get('距今天数')
        days_txt = '—' if days is None or (isinstance(days, float) and days != days) else f'{int(days)} 天前'
        self._dl_row('最近成交', days_txt,
                     color=theme.DOWN if (days is not None and not isinstance(days, str)
                                          and days == days and days > 300) else None)
        self._dl_row('备注', disp(row.get('备注')))

        self._section_label('成交历史')
        self._mini_list(orders, '这段时间没有成交')

    def render_product(self, row, orders):
        """row: 货品统计一行；orders: [{'date','name','amount_text','loss','qty'}]。"""
        self.clear()
        self._detail = dict(row)
        pid = str(row.get('编号', ''))
        name = clean_text(row.get('商品名'))
        jade = clean_text(row.get('玉种')).strip()
        form = clean_text(row.get('产状')).strip()
        origin = clean_text(row.get('产地')).strip()

        meta = f'货品 {pid}' + (f' · {jade}' if jade else '')
        self._base('玉', True, name, meta)

        price = float(row.get('价格', 0) or 0)
        cost = float(row.get('成本', 0) or 0)
        self._dl_row('售价', fmt_money(price))

        if cost > 0:
            margin = price - cost
            self._dl_row('单件毛利', fmt_money(margin))
            self._dl_row('毛利率', f'{(margin / price * 100):.1f}%' if price else '—')
        else:
            # 成本 0 = 本来就没有成本（自有货/赠品/鉴定），不预警，毛利按全额算
            self._dl_row('成本', '无成本')
            # 用富文本把「全额」做成灰色后缀，和金额之间留出间距 + 分隔点，避免挤成一团
            self._dl_row('单件毛利',
                         f'{fmt_money(price)}'
                         f'<span style="color:{theme.FAINT}; font-weight:400"> · 全额</span>')

        # 玉种/产状/产地三个维度分开显示：产状是产出形态（山料/籽料…），玉种是什么玉，
        # 产地是哪里出的——2026-09 用户纠正「你搞混了」后三者彻底分离
        self._dl_row('玉种', jade or '—')
        self._dl_row('产状', form or '—')
        self._dl_row('产地', origin or '—')
        self._dl_row('克重', fmt_gram(row.get('克重')))
        self._dl_row('置办时间', disp(row.get('置办时间')))

        stock = row.get('库存')
        try:
            stock_i = int(stock) if stock is not None and stock == stock else 0
        except (TypeError, ValueError):
            stock_i = 0
        self._dl_row('当前状态', f'在库 {stock_i} 件' if stock_i > 0 else '已售出')

        self._section_label('成交记录')
        self._mini_list(orders, '未售出')
