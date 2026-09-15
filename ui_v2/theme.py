# -*- coding: utf-8 -*-
"""v2 设计令牌与全局样式表。

令牌逐条照抄设计稿 `E:\\tmp\\uipreview\\preview.html` 的 `:root` CSS 变量，
只把带透明度的 `rgba()` 折算成等价十六进制（Qt 的 QSS 对小数 alpha 支持不稳）。
本模块**只能被 ui_v2 使用**：根目录 theme.py 属于经典版，两边不得互相 import。
"""
import re

# ============ 设计令牌（对齐 preview.html :root）============
BG = '#f4f2ee'            # --bg
PANEL = '#ffffff'         # --panel
PANEL_2 = '#fbfaf8'       # --panel-2
TEXT = '#1c1b19'          # --text
ACCENT = '#2f7a63'        # --accent
ACCENT_2 = '#4a9c7d'      # --accent-2
ACCENT_SOFT = '#e9f2ee'   # --accent-soft
UP = '#1e8e5a'            # --up
DOWN = '#b8442f'          # --down
WARN = '#b07d2b'          # --warn
GOLD = '#c9a227'          # --gold

# rgba 折算（深色 28,27,25 叠加在白底上的视觉等价色）
LINE = '#e6e4e0'          # --line  rgba(28,27,25,.09)
LINE_2 = '#f0eeeb'        # --line-2 rgba(28,27,25,.055)
MUTED = '#7b7a77'         # --muted  rgba(28,27,25,.58)
FAINT = '#a9a7a4'         # --faint  rgba(28,27,25,.38)

# 圆角
R_LG = 14
R_MD = 10
R_SM = 7

FONT_SANS = "'Microsoft YaHei','PingFang SC','Inter','Segoe UI',sans-serif"
FONT_SERIF = "'Songti SC','SimSun','Noto Serif SC',Georgia,serif"

# 玉种环形图配色（对齐设计稿 path 上的 6 种 fill）
JADE_COLORS = ['#2f7a63', '#6fae97', '#a8cbbd', '#c9a227', '#b9c9c3', 'rgba(28,27,25,.22)']
JADE_COLORS_HEX = ['#2f7a63', '#6fae97', '#a8cbbd', '#c9a227', '#b9c9c3', '#b0aeaa']


def _hex(color):
    """把设计稿里的 rgba(28,27,25,a) 折算成等价 hex，供 matplotlib / QColor 使用。"""
    m = re.match(r'rgba\(28,\s*27,\s*25,\s*([0-9.]+)\)', color)
    if not m:
        return color
    a = float(m.group(1))
    r = round(255 * (1 - a) + 28 * a)
    g = round(255 * (1 - a) + 27 * a)
    b = round(255 * (1 - a) + 25 * a)
    return '#%02x%02x%02x' % (r, g, b)


V2_STYLESHEET = f"""
* {{
    font-family: {FONT_SANS};
    font-size: 13px;
    color: {TEXT};
}}
QMainWindow, #v2Root {{
    background: {BG};
}}
QWidget#pageContainer {{ background: {BG}; }}
QScrollArea {{ background: {BG}; border: none; }}
QScrollArea > QWidget > QWidget {{ background: {BG}; }}

/* ======== 侧边导航 ======== */
#sideNav {{
    background: {PANEL};
    border-right: 1px solid {LINE};
}}
#navBrandName {{ font-size: 14.5px; font-weight: 700; color: {TEXT}; }}
#navBrandSub {{ font-size: 11px; color: {FAINT}; letter-spacing: 1px; }}
.navBtn {{
    text-align: left;
    border: none;
    background: transparent;
    color: {MUTED};
    font-size: 13.5px;
    padding: 9px 12px;
    border-radius: {R_SM}px;
}}
.navBtn:hover {{ background: {PANEL_2}; color: {TEXT}; }}
.navBtn_active {{ background: {ACCENT_SOFT}; color: {ACCENT}; font-weight: 600; }}
#dataStatusKey {{ font-size: 11px; color: {FAINT}; letter-spacing: 1px; }}
#dataStatusValue {{ font-size: 12.5px; color: {MUTED}; }}

/* ======== 顶栏 ======== */
#topBar {{ background: {PANEL}; border-bottom: 1px solid {LINE}; }}
#topSearch {{
    border: 1px solid {LINE};
    border-radius: {R_MD}px;
    background: {PANEL_2};
    padding: 8px 12px;
    font-size: 13.5px;
    color: {TEXT};
}}
#topSearch:focus {{ border-color: {ACCENT_2}; background: {PANEL}; }}

/* ======== chips ======== */
.chip {{
    border: 1px solid {LINE};
    border-radius: 999px;
    background: {PANEL};
    padding: 6px 13px;
    font-size: 12.5px;
    color: {MUTED};
}}
.chip:hover {{ border-color: {ACCENT_2}; color: {ACCENT}; }}
.chip_on {{ background: {ACCENT_SOFT}; border-color: {ACCENT_2}; color: {ACCENT}; font-weight: 600; }}

/* ======== 按钮 ======== */
.btn_primary {{
    border: none;
    border-radius: {R_MD}px;
    padding: 8px 18px;
    font-size: 13.5px;
    font-weight: 600;
    color: #ffffff;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT}, stop:1 {ACCENT_2});
}}
.btn_primary:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #35907a, stop:1 #55ab8a);
}}
.btn_outline {{
    background: {PANEL};
    color: {TEXT};
    border: 1px solid {LINE};
    border-radius: {R_MD}px;
    padding: 7px 16px;
}}
.btn_outline:hover {{ border-color: {ACCENT_2}; color: {ACCENT}; }}
.btn_danger {{
    background: {PANEL};
    color: {DOWN};
    border: 1px solid {DOWN};
    border-radius: {R_MD}px;
    padding: 7px 16px;
}}
.btn_danger:hover {{ background: #f7ece9; }}
.btn_warning {{
    background: {PANEL};
    color: {WARN};
    border: 1px solid {WARN};
    border-radius: {R_MD}px;
    padding: 7px 16px;
}}
.btn_warning:hover {{ background: #f7f1e6; }}

/* SidePanel 兼容（复用 widgets/side_panel.py 的 class 名） */
#sidePanel {{ background: {PANEL}; border-left: 1px solid {LINE}; }}
#sidePanelHeader {{ background: {PANEL}; border-bottom: 1px solid {LINE_2}; }}
#sidePanelFooter {{ background: {PANEL}; border-top: 1px solid {LINE_2}; }}
#sidePanelClose {{ background: transparent; border: none; border-radius: 8px; font-size: 16px; color: {MUTED}; }}
#sidePanelClose:hover {{ background: {PANEL_2}; color: {TEXT}; }}

/* ======== 卡片 ======== */
.card {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: {R_LG}px; }}
.cardCore {{ background: #fbf7ee; border: 1px solid #e7d8ab; border-radius: {R_LG}px; }}
.cardTight {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: {R_LG}px; }}
.cardTitle {{ font-size: 15px; font-weight: 700; color: {TEXT}; }}
.cardSub {{ font-size: 12px; color: {FAINT}; }}

/* ======== KPI ======== */
.kpi {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: {R_LG}px; }}
.kpiHero {{
    border: none;
    border-radius: {R_LG}px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #26463c, stop:1 #469a7b);
}}
.kpiLabel {{ font-size: 12px; color: {FAINT}; letter-spacing: 1px; }}
.kpiLabelHero {{ font-size: 12px; color: #cfe3d9; letter-spacing: 1px; }}
.kpiValue {{ font-size: 26px; font-weight: 700; color: {TEXT}; }}
.kpiValueHero {{ font-size: 31px; font-weight: 700; color: #ffffff; }}
.kpiFoot {{ font-size: 11.5px; color: {MUTED}; }}
.kpiFootHero {{ font-size: 11.5px; color: #d6e7e0; }}

/* ======== 表格 ======== */
QTableWidget {{
    background: {PANEL};
    border: none;
    gridline-color: {LINE_2};
    font-size: 13px;
    color: {TEXT};
    outline: none;
}}
/* cellWidget 的实际可用高度 = 行高 - 上下 padding，这里留小一点，
   否则「占比」列里 迷你条 + 百分比 竖排会被压缩到重叠 */
QTableWidget::item {{ padding: 4px 12px; border-bottom: 1px solid {LINE_2}; }}
QTableWidget::item:selected {{ background: {ACCENT_SOFT}; color: {ACCENT}; }}
QTableCornerButton::section {{ background: {PANEL}; border: none; }}
QHeaderView {{ background: {PANEL}; }}
QHeaderView::section {{
    background: {PANEL};
    color: {FAINT};
    font-weight: 600;
    font-size: 11.5px;
    padding: 8px 12px;
    border: none;
    border-bottom: 1px solid {LINE};
}}

/* ======== 洞察块 ======== */
.insight {{
    border-left: 3px solid {ACCENT};
    background: {ACCENT_SOFT};
    border-radius: 0 {R_MD}px {R_MD}px 0;
    padding: 14px 16px;
    font-size: 13px;
    color: {TEXT};
}}

/* ======== 告警条 ======== */
.alertBar {{
    background: #f9ece9;
    border: 1px solid #e8c4bb;
    border-radius: {R_MD}px;
    font-size: 12.5px;
    color: #7d3325;
}}

/* ======== 头像 ======== */
.avatar {{
    border-radius: 13px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT}, stop:1 #8bbcaa);
    color: #ffffff;
    font-size: 17px;
    font-weight: 700;
}}
.avatarGold {{
    border-radius: 13px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {GOLD}, stop:1 #e0cf95);
    color: #ffffff;
    font-size: 17px;
    font-weight: 700;
}}

/* ======== 待办 ======== */
.todoItem {{ border-radius: {R_SM}px; }}
.todoItem:hover {{ background: {PANEL_2}; }}
.todoTitle {{ font-size: 13px; color: {TEXT}; }}
.todoSub {{ font-size: 11.5px; color: {FAINT}; }}
.todoGo {{ font-size: 14px; color: {FAINT}; }}
.todoBadgeD {{ background: #f3ded9; color: {DOWN}; border-radius: 7px; font-size: 11.5px; font-weight: 700; }}
.todoBadgeW {{ background: #f2e9d8; color: {WARN}; border-radius: 7px; font-size: 11.5px; font-weight: 700; }}
.todoBadgeG {{ background: {ACCENT_SOFT}; color: {ACCENT}; border-radius: 7px; font-size: 11.5px; font-weight: 700; }}

/* ======== 详情面板 ======== */
#detailTitle {{ font-size: 15px; font-weight: 700; color: {TEXT}; }}
#detailMeta {{ font-size: 11.5px; color: {MUTED}; }}
.dlKey {{ font-size: 12.5px; color: {FAINT}; }}
.dlValue {{ font-size: 12.5px; font-weight: 600; color: {TEXT}; }}
.miniListRow {{ border-radius: {R_SM}px; }}
.miniListRow:hover {{ background: {PANEL_2}; }}
.miniListDate {{ font-size: 11.5px; color: {FAINT}; }}
.miniListAmt {{ font-size: 12.5px; font-weight: 600; color: {TEXT}; }}

/* ======== 成交轨迹 ======== */
.trailDot {{ background: {ACCENT}; border-radius: 3px; }}
.trailDotGap {{ background: {DOWN}; border-radius: 3px; }}
.trailDate {{ font-size: 10.5px; color: {FAINT}; }}
.trailAmt {{ font-size: 13.5px; font-weight: 700; color: {TEXT}; }}
.trailAmtGap {{ font-size: 13.5px; font-weight: 700; color: {DOWN}; }}

/* ======== 标签 ======== */
.tagCore {{ background: #f2e8cf; color: #8a6f14; border-radius: 5px; padding: 1px 7px; font-size: 10.5px; font-weight: 600; }}
.tagNew {{ background: {ACCENT_SOFT}; color: {ACCENT}; border-radius: 5px; padding: 1px 7px; font-size: 10.5px; font-weight: 600; }}
.tagCold {{ background: #efece8; color: {FAINT}; border-radius: 5px; padding: 1px 7px; font-size: 10.5px; font-weight: 600; }}
.tagStock {{ background: {ACCENT_SOFT}; color: {ACCENT}; border-radius: 5px; padding: 1px 7px; font-size: 10.5px; font-weight: 600; }}
.tagSold {{ background: #efece8; color: {FAINT}; border-radius: 5px; padding: 1px 7px; font-size: 10.5px; font-weight: 600; }}
.tagLoss {{ background: #f3ded9; color: {DOWN}; border-radius: 5px; padding: 1px 7px; font-size: 10.5px; font-weight: 600; }}
.tagWarn {{ background: #f2e9d8; color: {WARN}; border-radius: 5px; padding: 1px 7px; font-size: 10.5px; font-weight: 600; }}

/* ======== 其它 ======== */
.emptyHint {{ color: {FAINT}; font-size: 13px; }}
.shareBig {{ font-size: 32px; font-weight: 700; color: {WARN}; }}
.shareBigLabel {{ font-size: 11.5px; color: {MUTED}; }}
.filterTitle {{ font-size: 13px; color: {TEXT}; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #cfccc7; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #b3b0aa; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; }}
QScrollBar::handle:horizontal {{ background: #cfccc7; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
"""

# 复用 widgets/image_dialog.py 时传入，风格与经典版弹窗一致（不改旧文件默认行为）
V2_DIALOG_STYLE = V2_STYLESHEET + f"""
QDialog {{ background: {PANEL}; }}
QDialog QLabel#dialogTitle {{ font-size: 18px; font-weight: 700; color: {TEXT}; }}
"""
