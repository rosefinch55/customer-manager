# -*- coding: utf-8 -*-
"""离屏渲染测试：把各页图表导出 PNG 供人工核对，不弹窗"""
import os
import sys
import tempfile

os.environ['QT_QPA_PLATFORM'] = 'offscreen'

from PyQt6.QtWidgets import QApplication
import database as db

db.ensure_schema()  # 报表查询依赖迁移后的快照列

from main_window import MainWindow

app = QApplication(sys.argv)
win = MainWindow()
out = tempfile.mkdtemp(prefix='charts_')

# 盈利视图页
view = win.pages['view']
view.load_data()
view.bar_fig.savefig(os.path.join(out, '1_盈利排行.png'), dpi=110, bbox_inches='tight')
view.line_fig.savefig(os.path.join(out, '2_月度趋势.png'), dpi=110, bbox_inches='tight')
view.rfm_bar_fig.savefig(os.path.join(out, '3_RFM分布.png'), dpi=110, bbox_inches='tight')
view.rfm_pie_fig.savefig(os.path.join(out, '4_RFM占比.png'), dpi=110, bbox_inches='tight')

# 统计概览页
stats = win.pages['stats']
stats.load_stats()
stats.month_fig.savefig(os.path.join(out, '5_统计页月度.png'), dpi=110, bbox_inches='tight')
stats.sales_fig.savefig(os.path.join(out, '6_统计页销售Top5.png'), dpi=110, bbox_inches='tight')

print('OUTPUT_DIR=' + out)
for f in sorted(os.listdir(out)):
    print(f, os.path.getsize(os.path.join(out, f)), 'bytes')
