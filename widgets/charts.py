# -*- coding: utf-8 -*-
"""matplotlib 图表绘制：盈利排行、月度趋势、销售排行、RFM 图
所有页面共用的图表样式与绘制逻辑集中在这里，保证视觉统一。
"""
import pandas as pd
import matplotlib
matplotlib.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun']
matplotlib.rcParams['axes.unicode_minus'] = False
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, MaxNLocator
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout

TEXT = '#2d2d2b'
SUBTLE = '#787671'
GRID = '#e6e6e6'
GREEN = '#1ea64a'
RED = '#cc3333'
PURPLE = '#5645d4'
SALES_COLORS = ['#b8adf0', '#9d8ce9', '#826be1', '#6b54d9', '#5645d4']


def fmt_money(value):
    """金额简写：>=1 万显示 x.x万，否则千分位整数"""
    v = float(value)
    if abs(v) >= 10000:
        return f'{v / 10000:.1f}万'
    return f'{v:,.0f}'


def _money_axis(v, _pos):
    return fmt_money(v)


def _short(text, limit=10):
    """轴标签防长名挤压：超长截断加省略号"""
    s = str(text)
    return s if len(s) <= limit else s[:limit - 1] + '…'


def make_canvas(figsize=(5, 3), min_height=280):
    """创建统一风格的 Figure + Qt 画布"""
    fig = Figure(figsize=figsize, dpi=100)
    fig.patch.set_facecolor('#ffffff')
    canvas = FigureCanvas(fig)
    canvas.setMinimumHeight(min_height)
    return fig, canvas


def make_chart_card(title, canvas):
    """图表卡片容器（标题 + 画布）"""
    card = QFrame()
    card.setObjectName('dataCard')
    lay = QVBoxLayout(card)
    lay.setContentsMargins(16, 16, 16, 16)
    lbl = QLabel(title)
    lbl.setStyleSheet('font-size: 14px; font-weight: 600; color: #2d2d2b;')
    lay.addWidget(lbl)
    lay.addWidget(canvas)
    return card


def _style_ax(ax):
    ax.set_facecolor('#ffffff')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['bottom'].set_color(GRID)
    ax.spines['left'].set_color(GRID)
    ax.tick_params(axis='both', colors=SUBTLE, labelsize=9)


def _draw_empty(ax, text='暂无数据'):
    """空数据占位，避免白屏"""
    for side in ('top', 'right', 'bottom', 'left'):
        ax.spines[side].set_visible(False)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.text(0.5, 0.5, text, ha='center', va='center', fontsize=12,
            color=SUBTLE, transform=ax.transAxes)


def draw_profit_barh(fig, df, top_n=10):
    """客户盈利排行横向条形图：仅画盈利≠0 的客户，Top N，带数值标签"""
    fig.clear()
    ax = fig.add_subplot(111)
    profit_df = df[df['盈利金额'].astype(float) != 0] if not df.empty else df
    if profit_df.empty:
        _draw_empty(ax, '暂无盈利数据')
    else:
        show_df = profit_df.head(top_n).sort_values('盈利金额', ascending=True)
        names = [_short(n) for n in show_df['昵称'].tolist()]
        vals = show_df['盈利金额'].astype(float).tolist()
        colors = [GREEN if v >= 0 else RED for v in vals]
        bars = ax.barh(range(len(names)), vals, color=colors, height=0.6, edgecolor='none')
        ax.set_yticks(range(len(names)))
        ax.set_yticklabels(names, fontsize=9, color=TEXT)
        lo, hi = min(0, min(vals)), max(0, max(vals))
        span = (hi - lo) or 1
        for bar, v in zip(bars, vals):
            if v >= 0:
                ax.text(bar.get_width() + span * 0.012, bar.get_y() + bar.get_height() / 2,
                        fmt_money(v), va='center', fontsize=8, color=TEXT)
            else:
                ax.text(bar.get_width() - span * 0.012, bar.get_y() + bar.get_height() / 2,
                        fmt_money(v), va='center', ha='right', fontsize=8, color=TEXT)
        ax.set_xlim(lo - span * 0.14 if lo < 0 else 0, hi + span * 0.14)
        ax.axvline(x=0, color=GRID, linewidth=0.8)
        ax.xaxis.set_major_formatter(FuncFormatter(_money_axis))
        _style_ax(ax)
        if len(profit_df) > top_n:
            ax.set_title(f'仅显示前 {top_n} 名，完整名单见下方表格',
                         fontsize=9, color=SUBTLE, pad=6)
    fig.tight_layout()


def draw_monthly_trend(fig, monthly, max_point_labels=15):
    """月度营业额 & 利润折线图：自动补齐缺失月份，趋势不断档、不误导"""
    fig.clear()
    ax = fig.add_subplot(111)
    if monthly.empty:
        _draw_empty(ax, '暂无消费数据')
    else:
        monthly = monthly.set_index('月份').astype(float)
        full_idx = pd.period_range(monthly.index.min(), monthly.index.max(), freq='M')
        monthly = monthly.reindex([str(p) for p in full_idx], fill_value=0.0)
        months = monthly.index.tolist()
        revenue = monthly['营业额'].tolist()
        profits = monthly['利润'].tolist()
        xs = list(range(len(months)))
        ax.plot(xs, revenue, color=PURPLE, linewidth=2, marker='o', markersize=5,
                markerfacecolor='#ffffff', markeredgecolor=PURPLE, markeredgewidth=1.5,
                label='营业额')
        ax.fill_between(xs, revenue, alpha=0.08, color=PURPLE)
        ax.plot(xs, profits, color=GREEN, linewidth=2, marker='s', markersize=5,
                markerfacecolor='#ffffff', markeredgecolor=GREEN, markeredgewidth=1.5,
                label='利润')
        ax.fill_between(xs, profits, alpha=0.08, color=GREEN)
        if len(months) <= max_point_labels:
            for x, v in zip(xs, revenue):
                ax.annotate(fmt_money(v), (x, v), textcoords='offset points',
                            xytext=(0, 7), ha='center', fontsize=7, color=PURPLE)
            for x, v in zip(xs, profits):
                ax.annotate(fmt_money(v), (x, v), textcoords='offset points',
                            xytext=(0, -11), ha='center', fontsize=7, color=GREEN)
        ax.set_xticks(xs)
        if len(months) > 12:
            step = (len(months) + 11) // 12
            ticks = xs[::step]
            ax.set_xticks(ticks)
            ax.set_xticklabels([months[i] for i in ticks], fontsize=9, rotation=30, ha='right')
        else:
            ax.set_xticklabels(months, fontsize=9, rotation=30, ha='right')
        ax.legend(fontsize=9, loc='upper right', frameon=False)
        ax.yaxis.set_major_formatter(FuncFormatter(_money_axis))
        ax.axhline(y=0, color=GRID, linewidth=0.8)
        ax.margins(y=0.18)
        _style_ax(ax)
    fig.tight_layout()


def draw_sales_barh(fig, sales, top_n=5):
    """商品销售额 Top N 横向条形图"""
    fig.clear()
    ax = fig.add_subplot(111)
    sold = sales[sales['总销售额'].astype(float) > 0] if not sales.empty else sales
    if sold.empty:
        _draw_empty(ax, '暂无销售数据')
    else:
        show_df = sold.sort_values('总销售额', ascending=False).head(top_n)
        show_df = show_df.sort_values('总销售额', ascending=True)
        names = [_short(n) for n in show_df['商品名'].tolist()]
        vals = show_df['总销售额'].astype(float).tolist()
        colors = SALES_COLORS[len(SALES_COLORS) - len(vals):]
        bars = ax.barh(range(len(names)), vals, color=colors, height=0.55, edgecolor='none')
        ax.set_yticks(range(len(names)))
        ax.set_yticklabels(names, fontsize=9, color=TEXT)
        hi = max(vals)
        for bar, v in zip(bars, vals):
            ax.text(bar.get_width() + hi * 0.012, bar.get_y() + bar.get_height() / 2,
                    fmt_money(v), va='center', fontsize=8, color=TEXT)
        ax.set_xlim(0, hi * 1.14)
        ax.xaxis.set_major_formatter(FuncFormatter(_money_axis))
        _style_ax(ax)
    fig.tight_layout()


def draw_rfm_bars(fig, cats, vals, colors):
    """RFM 客户分类分布柱状图"""
    fig.clear()
    ax = fig.add_subplot(111)
    if not cats:
        _draw_empty(ax, '暂无客户数据')
    else:
        bars = ax.barh(range(len(cats)), vals, color=colors, height=0.6, edgecolor='none')
        ax.set_yticks(range(len(cats)))
        ax.set_yticklabels(cats, fontsize=9, color=TEXT)
        ax.invert_yaxis()
        for bar, v in zip(bars, vals):
            ax.text(bar.get_width() + max(vals) * 0.02, bar.get_y() + bar.get_height() / 2,
                    f'{v}人', va='center', fontsize=9, color=TEXT)
        # 扩展上限，防止人数标签被裁切
        ax.set_xlim(0, max(vals) * 1.15 + 0.5)
        # 人数为整数，避免 0.5 人这种小数刻度
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        _style_ax(ax)
    fig.tight_layout()


def draw_rfm_donut(fig, cats, vals, colors):
    """RFM 客户分类占比环形图：图例放右侧，彻底避免长标签相互重叠"""
    fig.clear()
    ax = fig.add_subplot(111)
    if not cats:
        _draw_empty(ax, '暂无客户数据')
    else:
        total = sum(vals)
        wedges, _texts, _autotexts = ax.pie(
            vals,
            autopct=lambda p: f'{p:.0f}%' if p >= 4 else '',
            colors=colors, startangle=90, pctdistance=0.78,
            wedgeprops=dict(width=0.42, edgecolor='#ffffff', linewidth=1.5),
            textprops={'fontsize': 8, 'color': TEXT},
        )
        ax.text(0, 0.08, str(total), ha='center', va='center', fontsize=18,
                fontweight='bold', color=TEXT)
        ax.text(0, -0.2, '客户总数', ha='center', va='center', fontsize=9, color=SUBTLE)
        ax.legend(wedges, [f'{c}  {v}人' for c, v in zip(cats, vals)],
                  loc='center left', bbox_to_anchor=(1.02, 0.5),
                  fontsize=9, frameon=False)
        ax.set_aspect('equal')
        # 手动给右侧图例留位，不用 tight_layout（会把图例裁掉）
        ax.set_position([0.0, 0.02, 0.5, 0.96])
