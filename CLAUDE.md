# 客户管理工具 · Agent 上下文（先读这一份）

> 给 AI 助手的快速上手文件。读完这一份就能干活，**不需要通读所有源码**。
> 深入资料按需再读：`README.md`（功能与架构）· `bug-log.md`（全部历史缺陷）· `docs/`（设计文档）· `tests/TEST_PLAN.md`（测试计划）。

---

## 一句话

**PyQt6 + SQLite 的单机桌面 CRM**，和田玉生意（一物一件、调货过手、无库存预警需求），单人使用、单机离线、无后端、无网络依赖。

## 环境硬事实（本机实测，违反会浪费时间）

| 项 | 事实 |
|---|---|
| **解释器** | `D:\8102240429\python\python.exe`（Python 3.14）——**本机唯一装了 PyQt6 的**。受管 python / uv python 都没装依赖，别用 |
| 无头渲染 | 必须 `QT_QPA_PLATFORM=offscreen QT_QPA_FONTDIR="C:\Windows\Fonts"`；不带字体目录时 `QFontDatabase.families()` 返回 **0**、截图全是方框（对照实验确认过，不是代码 bug） |
| bash | `cat/head/tail/grep/ls` 不可用（shim 报错），文本处理用 node 或 Python |
| 快捷方式 | **无法自动创建 .lnk**（win32com / PowerShell COM 都被安全策略拦），别尝试 |
| pytest | `--basetemp` 必须落在 **E 盘且用带时间戳的唯一目录**（如 `E:/tmp/pytesttmp_20260915_194652`）。**别用固定路径**：固定目录一旦积压 >50 文件，pytest 启动时清理它会被沙箱「批量删除」守卫拦死 → 一批用例 setup 直接崩 / 退出码 1（**测试其实全过**，看输出点数判断）。`tests/run_all.py` 已自动生成唯一目录 |
| node | `fs.renameSync` 跨盘（C:↔E:）会 EXDEV；跨盘用 `copyFileSync + unlinkSync` |
| robocopy | `/MIR` 会把目标变成和源一样（全删）——**方向绝对要确认** |

## 怎么跑（全部实测可用）

```bash
PY="D:/8102240429/python/python.exe"

# 启动（源码）
python main.py            # 新界面（默认）
python main.py --classic  # 经典版（旧界面）
python main_classic.py    # 经典版（独立入口）

# 测试
$PY -m pytest tests -p no:cacheprovider -q --tb=short --basetemp="E:/tmp/pytesttmp_<每次唯一>"   # 78 用例；basetemp 必须唯一，见上表
$PY smoke_test.py          # 经典版冒烟（13 项）
QT_QPA_PLATFORM=offscreen QT_QPA_FONTDIR="C:\Windows\Fonts" $PY smoke_test_v2.py   # 新界面冒烟
$PY -m tests.run_all       # 全量四阶段（pytest + 两套冒烟 + 图表渲染），约 6 分钟

# 无头截图自查（改 UI 后必须做，见「测试契约」）
QT_QPA_PLATFORM=offscreen QT_QPA_FONTDIR="C:\Windows\Fonts" $PY <截图脚本>
```

## 架构（改代码前必读）

```
main.py               入口：默认新界面；--classic 走经典版
main_classic.py       经典版独立入口
database.py           ★ 唯一数据访问层，两套界面共用；SCHEMA_VERSION=3
image_store.py        货品图片压缩（Pillow）；图片存 data/images/<编号>/，DB 只存文件名
theme.py / pages/ / main_window.py / widgets/{banner,cards,dialogs,side_panel}.py
                      ── 经典版界面，【禁止修改】（test_hygiene 护着）
widgets/charts.py     matplotlib 图表，两套界面共用；旧函数签名不许改，只能追加
ui_v2/                ★ 新界面（默认）：theme/state/data_api/app_window + components/ + pages/
tests/                pytest 回归套件（78 用例）+ run_all.py + TEST_PLAN.md
```

### 铁律（每一条都有历史教训，别踩）

1. **双界面并存，旧界面零改动**：`main_window.py`/`theme.py`/`pages/*.py` 一个字节都不能动（`tests/test_hygiene.py::test_old_interface_files_untouched` 护着）。新功能一律加在 `ui_v2/`，数据层变更落 `database.py`（两套界面自动共享）。
2. **`ui_v2/` 不准 `import theme`**（根 theme 是经典版的），要用 `from ui_v2 import theme`。
3. **schema 升版规则**：改表结构必须 `SCHEMA_VERSION += 1` + 新增 `_migrate_to_vN(conn)` + 在 `ensure_schema()` 里加 `if version < N` 分支。迁移必须**幂等**（先查 `PRAGMA table_info`）、**只 ADD COLUMN 不 DROP/RENAME**、**向后兼容**（老 exe 内置旧版本号，`if version >= 旧版本: return` 早退 + 显式列名 SELECT 不受新增列影响）。每次升版后：报表数字必须**逐分不变**。
4. **金额与计数两条口径硬规则（Rule 1/2）**：
   - **金额类**（营业额/毛利/占比/月度/分析/RFM/导出）→ **含停用客户**（流水永久保留，钱照旧算）
   - **客户计数类**（成交客户数/近30天活跃/沉睡/待办里的 N）→ **排除停用客户**——否则「概览说 6 位、点进去 5 行」会变成新的奇怪东西。**待办数字必须 == 点击跳转后的行数**。
5. **搜索是字面量匹配**：三页（客户/货品/流水）必须一致。`database.get_orders_detail` 用 `instr(lower(列), lower(?))`，**不要用 LIKE**（`%`/`_` 通配符坑，历史上流水页搜 `%` 返回过全表）。
6. **成本 0 = 没有成本**（自有货/赠品/鉴定服务），不是漏填——不预警、不标黄，毛利按全额算。
7. **停用客户**：删客户=停用（软删除），**流水永久保留、库存不回补**；`delete_customer` 是护栏（有流水抛 ValueError），没有真删入口。停用客户**不进待办/KPI 计数**，但**能被搜索到**、金额照旧计入。
8. **图片绝不进数据库**：压缩后存 `data/images/<商品编号>/`，`商品表.图片` 只存逗号分隔文件名。DB 体积实测入库 16 张图增长 0 字节。
9. **滚轮**：matplotlib 画布会吞滚轮事件（光标停在图表上页面滚不动）。所有图表画布已装 `WheelToScrollFilter`（`section.py` 的 `forward_wheel(canvas, scroll_area)`）——新增图表页面时**必须装**。
10. **不新增第三方依赖**；图表用 matplotlib，不引入 pyqtgraph/QtCharts。
11. **表格列宽不许硬编码、也不许"猜"padding**（耗时三轮的真教训，详见 `ui_v2/columns.py` 顶部注释）：
    - 扣除量从 `theme.V2_STYLESHEET` **解析** `QTableWidget::item` 的 padding（12px/侧），别写死 24/30，更别用
      `QStyle.SE_ItemViewItemText` 去量——在 QSS 下它量出的矩形等于整格宽，**单侧扣除恒为 0**，判据反而更乐观、直接漏判。
    - **`ElidedLabel`/`TagLabel` 的 `sizeHint()` 必须 +2px**：`horizontalAdvance()` 是取整后的整数，真实文本宽常是小数；
      标签按整数宽布局时 `elidedText(文本, 整数)` 拿整数比小数（40 vs 40.4）判「放不下」→ **无论列多宽都出省略号**。
      这是「加宽列一直无效」的根因，别再去调列宽。
    - `cellWidget` 列（名字 + 行内标签）不走 delegate：用 `columns.widget_width()` 量控件 `sizeHint` + chrome(=2×padding)，
      且必须**补一轮延迟重算**（标签 QSS 字体未 polish 前 `sizeHint` 偏小，会把「在库 1」这类标签裁掉）。
    - 判据不能只看 `elidedText`：cellWidget 列要读渲染后的真实结果——`ElidedLabel` **只在被截断时**才挂 `toolTip()`。

### 明确不做的（用户已砍掉，别自作主张加回）

库存预警/补货提醒 · 客户生日提醒 · 客户联系方式字段（手机/微信）· 真删客户 · 会员积分 · 营销自动化 · 多用户/云端 · Excel 导入 · 器型/尺寸/证书号 · 任何需要联网或 API 的功能（含大模型实时建议——用户明确说过：接 API 就删掉建议模块）。

## 测试契约（改 UI 必须遵守）

用户原话：「**不要又出现这样奇怪的东西**」——上一版筛选按钮是装饰、点了没反应，被用户骂过。

- **控件必须有 `objectName`**：导航 `nav_<page>`、顶栏 `topSearch/timeRangeChip/exportBtn/addRecordBtn`、页面 `page_<x>`、表格 `table_<x>`、筛选 `chip_<x>_<filter>`、详情 `detail_<entity>`、KPI `kpi_<name>/kpiValue_<name>`、待办 `todo_<i>`、图表 `canvas_<name>`
- **页面暴露编程 API**：`refresh()` / `apply_search()` / `set_time_range()` / `snapshot()` / `row_count()` / `visible_ids()` / `current_filter()` / `current_detail()` 等。`current_detail()` 返回的键是**数据库中文列名**（如 `客户ID/昵称/占比`），docstring 里必须写全
- **不许弹阻塞模态框**：页面暴露可注入的 `confirm`/`notify`（默认才是 QMessageBox）；导出走 `export_path_override`；图片走 `attach_image(path)`
- **改 UI 后的完成判据**（缺一不可）：
  1. 无头渲染 5 个页面各存 PNG
  2. **用 Read 逐张打开自己看**：无文字重叠、无控件越界、无截断、无 `nan`、无横向滚动
  3. 几何断言（`smoke_test_v2.py` 里已有 9 条：核心客户卡/待办卡/图表卡/占比列/表格防横滚）
  4. 逐个可交互控件证明「操作 → 可观测变化」（装饰性控件 = 用户差评点）

## 打包部署（两个 exe 共享一份 _internal）

```bash
$PY -m PyInstaller --noconfirm "客户管理工具-both.spec"   # 双 Analysis + 双 EXE + 单 COLLECT
```

产物在 `dist/客户管理工具/`（COLLECT 目录），**部署 = 拷到 `dist/` 根**：
1. 先把现有 `dist/客户管理工具.exe` 与 `客户管理工具-经典版.exe` 备份到 `dist/备份-<日期>/`
2. 拷 `客户管理工具.exe`、`客户管理工具-经典版.exe`、`_internal/` 到 `dist/` 根
3. **删掉 `dist/客户管理工具/` COLLECT 目录**——不删的话，误双击里面的 exe 会在那个目录生成第二份 customer.db（数据分叉陷阱）
4. `_internal` 复制用 **robocopy /MIR**（node cpSync 拷 1028 文件会被 SIGTERM 中断，实测只拷了 32 个）
5. 验证：两个 exe 各 offscreen 启动 15 秒不退出、无 traceback；桌面快捷方式指向的 `dist\客户管理工具.exe` 仍在原路径
6. `dist/customer.db` 是**用户数据**，部署时绝不覆盖；新版首次启动会把 dist 库 v3→v4（自带备份）
   - 2026-09-17 实测：本次 PyInstaller 产物**直接落在 `dist/` 根**（未见 COLLECT 子目录），与第 2/3 步等效，
     验收以「dist 根的新 exe 与 _internal 时间戳一致 + EXE 能起」为准

## 当前状态（2026-09-17 交付）

- **本次交付**：玉种/产状分离（schema v4）+ 列宽/克重/面板联动/图标修复 + 品牌区「玉鉴」+ 图标打包修复 + **列宽三次修复（真根因定版）**
- **新界面**：
  - **列宽全部改由代码实算，不再有任何硬编码宽度**（见铁律 11）：三表列一律 `Fixed`，宽度 = 按当前字体 +
    从 QSS 解析的 `::item` padding 算出的"不截断宽"，再 `fill_viewport` 按权重把余量铺满可视宽（消灭右侧死区）；
    收缩受 `min_widths` 约束、**绝不压到会截断**（压不下就出滚动条，宁滚不截）。cellWidget 列走 `widget_width()`。
  - 货品 7 列：商品名 / 编号 / 玉种 / 产状 / 克重 / 售价 / 状态；流水 6 列：序号 / 客户 / 货品 / 数量 / 小计 / 成交时间
  - 实测（H=487/488 窗口）：客户 sum 551/552 · 货品 617/619 · 流水 968/970，**0 截断 · 0 压缩 · 无横向滚动条**
  - 产地移出表格（改在编辑表单与右侧详情面板看填）；克重为「填写」勾选框（不勾 = NULL，显示 —）
  - 右侧编辑面板在切换列表行或切页时自动收起；标题栏/任务栏/品牌区均为玉器图标（**任务栏必须 set_app_user_model_id**，见 ui_v2/icon_util.py）
- **数据库**：`dist/customer.db` 与源码 `customer.db` 均已 v4；商品表 23 件中 **14 件有产状**（籽料 7 / 山料 5 / 山流水 2，未指定 9）
  - 两库已**完全一致**（2026-09-17 合入）：16 客户 / 23 商品 / 24 流水；正式库已含用户 09-16 晚在源码版补录的玉种/产地（14 件）与 3 条新增数据
- **git**：`3cc08b4`（图标 DPR 出图）· `bf180ec`（**列宽真根因定版**）· `9d96fa1`（列宽二次修复）；回滚点 `8e92ceb` / `66a6c2c` / `d64b957` / `4fc0a04` / `ac7308f`
  - 本地 main **领先 origin 16 个提交未推**；2026-09-17 实测 **git 连得上 github.com**（`git ls-remote origin` 成功，origin/main = `4c97b063`），
    **唯一卡点是登录凭据**：`credential.helper=helper-selector`（Git Credential Manager，需选账号）、`~/.ssh` 只有 known_hosts 无密钥；
    非交互 shell 会报 `could not read Username ... terminal prompts disabled`
    → 在自己的终端里跑一次 `git push origin main` 走完登录即可（之后凭据会被 GCM 记住）
  - 注：`curl https://github.com` 在本机报 `schannel CRYPT_E_NO_REVOCATION_CHECK`（吊销检查连不上），这是 curl 走 schannel 的问题，
    **不代表网络不通** —— 判连通性要用 `git ls-remote`，别用 curl 下结论
  - `.gitignore` 已加 `customer.db.*` / `*.bak*` / `验收证据-*/` / `scripts/temp/shots/`——含真实客户信息，严禁入库
- 备份链在 `dist/`：`备份-20260917/`（7 列首版）· `备份-20260917-图标修复前/`（7 列+图标坏）· `customer.db.pre-v4升级备份-20260917`（v4 升级前）· `customer.db.bak-合入前-20260917` + `customer.db.bak-商品合入前-20260917`（数据合入前，旧值全在里面）· 更早见 `备份-20260915/`
- 桌面 `客户管理工具.exe.lnk` → `dist\客户管理工具.exe`（本次替换已自动生效）；经典版从 `dist/客户管理工具-经典版.exe` 打开

## 踩坑记录（都真实发生过）

1. **占位符与变量名重名**：模板替换用 `str.replace`（替换所有出现位置），占位符名不能和页面里的标识符重合——`__TODAY__` 把 `window.__TODAY__` 也替换了，生成 `window.2026-09-14` 直接语法错误
2. **Edit 工具子串误匹配**：old_string 的缩进比文件少 4 空格时，会匹配到行的后半段，替换后把 8 空格缩进破坏成 4 空格 → IndentationError。**改缩进敏感的代码块前先 Read 精确行**
3. **占比条形图不许归一化**：按「相对最高值」缩放会让 74.7% 画满整条、看着像 100%（失真）。必须按真实 0–100% 画
4. **环形图与图例的颜色必须同源**：分别定义会出现图例是灰、扇区是金的错位
5. **标注要设 zorder**：matplotlib 里 zorder=5 的折线会穿过 zorder=3 的文字标注，把数字挡住
6. **中文 webfont 别上**：`@fontsource/noto-serif-sc` 单字重 1.5MB，无头渲染会卡在字体加载超时，移动端首屏也慢——用系统宋体（`Songti SC/SimSun`）零下载
7. **测试失败先怀疑测试自己**：选择器写错（tbody 套 tbody）、断言键名写错（用 `name` 而实际是 `昵称`）都造成过假失败
