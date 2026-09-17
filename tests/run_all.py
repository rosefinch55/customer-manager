# -*- coding: utf-8 -*-
"""tests.run_all：一条命令跑全量回归。

用法：
    python -m tests.run_all                 # pytest 全量 + 工程师的两套 smoke + 图表渲染
    python -m tests.run_all --pytest-only   # 只跑自建 pytest 套件
    python -m tests.run_all -k customer     # 透传参数给 pytest

退出码：任一步失败即非 0，便于 CI / 用户自查。
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
PY = sys.executable

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
# 无头渲染必须能看到系统字体，否则截图全是方框
if os.path.isdir(r'C:\Windows\Fonts'):
    os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')


def _run(title, cmd):
    print('\n' + '=' * 78)
    print(f'>>> {title}')
    print('    ' + ' '.join(cmd))
    print('=' * 78)
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=PROJECT, env=os.environ.copy())
    dt = time.time() - t0
    ok = proc.returncode == 0
    print(f'<<< {title}: {"PASS" if ok else "FAIL"} ({dt:.1f}s)')
    return title, ok


def main(argv):
    pytest_only = '--pytest-only' in argv
    passthrough = [a for a in argv if a != '--pytest-only']

    # --basetemp 必须落在 E 盘，且**每次用全新目录名**：
    # 本机沙箱对「一次性删除 >50 个文件」抛守卫。测试会把整个 dist/（~300MB、
    # 1000+ 文件）拷进 tmp_path 启动 EXE，pytest 开跑时会清空的旧 basetemp 正好
    # 触发该守卫 → 用例 setup 直接崩（假失败，与代码无关）。
    # 用带时间戳的唯一目录名 → 目标不存在、无需删除 → 不触发守卫 → 干净跑完。
    # 本机环境硬事实，见 CLAUDE.md「测试」一节。
    basetemp = os.path.join('E:/tmp', 'pytesttmp_' + time.strftime('%Y%m%d_%H%M%S'))
    # pytest 的临时根（含 garbage-N 清扫）也整体迁到 E 盘：2026-09-16 一次失败的
    # pytest 会话在 C:\...\Temp\pytest-of-ASUS\garbage-* 积压了 ~1000 个文件，
    # 之后每次 pytest 进程收尾都会尝试清理 → 撞沙箱守卫 → 后续冒烟被连带打断。
    # 改根后 pytest 只在 E:/tmp 下活动，永远不碰 C 盘那个垃圾堆。
    os.environ.setdefault('PYTEST_DEBUG_TEMPROOT', 'E:/tmp')
    results = []
    results.append(_run(
        'pytest 自建回归套件',
        [PY, '-m', 'pytest', 'tests', '-v', '-p', 'no:cacheprovider',
         '--basetemp=' + basetemp] + passthrough))
    if not pytest_only:
        results.append(_run('经典版冒烟 smoke_test.py', [PY, 'smoke_test.py']))
        results.append(_run('新界面冒烟 smoke_test_v2.py', [PY, 'smoke_test_v2.py']))
        results.append(_run('图表渲染 test_charts_render.py', [PY, 'test_charts_render.py']))

    print('\n' + '=' * 78)
    print('汇总')
    print('=' * 78)
    for title, ok in results:
        print(f'  [{"PASS" if ok else "FAIL"}] {title}')
    failed = [t for t, ok in results if not ok]
    if failed:
        print(f'\n*** 失败 {len(failed)} 项：{failed} ***')
        return 1
    print('\n*** 全量回归全部通过 ***')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
