# 客户管理工具 · 新界面（v2）系统设计方案

> 作者：高见远（架构师） · 阶段：**设计 only**（不写实现代码、不改 `.py`、不动 `dist/`、不 commit）
> 视觉/交互事实源：`E:\tmp\uipreview\preview.html`（用户已确认稿）
> 目标：把该设计稿落成 PyQt6 实现方案 + 可测试性契约 + 有序任务分解；旧界面完整保留为「经典版」。

---

## Part A · 系统设计

### 1. 实现思路

#### 1.1 难点分析

| 难点 | 说明 | 对策 |
|------|------|------|
| **双界面并存、互不干扰** | 旧界面是「扁平绝对导入」结构（`from pages.x` / `from widgets.y` / `from theme`），直接塞进子目录会全部 `ImportError` | 迁移到 `ui_classic/` 后，用 **`sys.path` 前置垫片**启动，旧代码零改动即可运行（见 1.3）；新界面独立成 `ui_v2/` 包 |
| **既要复用又不破坏经典版** | `widgets/charts.py` 被旧 3 个页面共用；新界面还要继续用 matplotlib | 新图**只新增函数、不改旧函数签名**，追加到同一 `widgets/charts.py`（经典版调用点完全不受影响） |
| **业务语义零改动** | 迁移/快照/库存联动/自动备份必须原样 | 本方案**不动任何既有 `database.py` 函数**，只**追加**新查询；**不改 schema**（仍是 v2，老 exe 读同库仍可起） |
| **不弹阻塞模态框可测** | 用户明确要求「所有增删查改、所有业务流程接口都要跑通，不能点着没反应」 | 新页面从第一天起把「确认/提示」抽成**可注入回调** `self.confirm/self.notify`；并暴露**页面级可编程 API**（见 §8） |
| **视觉令牌落地** | 设计稿是 Web CSS 令牌 | `ui_v2/theme.py` 承载 v2 令牌 + 样式表，并**沿用旧 class 名**（`.btn_primary` 等）以复用 `widgets/side_panel.py` |

#### 1.2 技术选型（无新增依赖）

- 沿用 **PyQt6 6.11 + SQLite3 + pandas + matplotlib + openpyxl + Pillow**，全部已装（解释器 `D:\8102240429\python\python.exe`）。
- 图表继续 **matplotlib**（`FigureCanvasQTAgg`），**不引入** pyqtgraph / QtCharts。
- 无网络、无后端，仍是单机桌面应用。
- 架构模式：**QMainWindow 壳 + QStackedWidget 多页 + 单向数据流（AppState → 页面重渲染）**，贴近 MVC 的「视图订阅状态」变体。

#### 1.3 `ui_classic/` 迁移方案（关键决策）

**做法：只把「旧界面三件套」移入 `ui_classic/`，`widgets/` 作为共享基础设施原地保留。**

`git mv`（原样移动，零逻辑改动）：

| 原路径 | 新路径 | 说明 |
|--------|--------|------|
| `main_window.py` | `ui_classic/main_window.py` | 旧壳 |
| `theme.py` | `ui_classic/theme.py` | 旧样式（`PAGE_COLORS/STYLESHEET/DIALOG_STYLE`） |
| `pages/`（5 个 .py） | `ui_classic/pages/` | 旧 5 页 |

`widgets/`、`database.py`、`image_store.py`、`utils.py`、`customer.db` **原地不动**，作为**共享基础设施**：

- `widgets/charts.py`：**两套界面共用**（它不 `import theme`，天然无耦合）。
- `widgets/side_panel.py` + `widgets/combo.py`：**两套界面共用的表单面板**（`SidePanel` 只依赖 `LimitedCombo`，不依赖 theme；按钮样式靠全局样式表的 class 名，v2 样式表会提供同名 class）。
- `widgets/banner.py`、`cards.py`、`dialogs.py`、`image_dialog.py`：历史 UI 组件，**仅被经典版页面加载**；新界面不导入它们（其 `from theme import DIALOG_STYLE` 在经典版下解析到 `ui_classic/theme.py`）。

**经典版启动垫片**（`main_classic.py`）：把 `ui_classic/` 插到 `sys.path[0]`，`pages/ widgets/ theme/ main_window` 这些名字只在 `ui_classic/` 下存在 → 旧代码里所有绝对导入**逐字解析成功**，无需改动一行旧代码：

```
sys.path.insert(0, PROJECT_ROOT)        # 提供 database / utils / image_store / widgets
sys.path.insert(0, UI_CLASSIC_DIR)      # 提供 pages / theme / main_window
```

> 冲突排查：`theme`/`pages`/`main_window` 只在 `ui_classic/` 下存在；`widgets`/`database`/`utils`/`image_store` 只在根下存在 → 无同名遮蔽。

**为什么 `widgets/` 不整体搬进 `ui_classic/`**：`charts.py` 新界面必须复用；若整体搬入则新界面要么复制一份图表代码、要么写再导出 shim，均不如「共享基础设施原地保留」干净。此点作为**待明确事项 #2** 留待用户确认。

#### 1.4 与现有 `pages/widgets` 的衔接

- 新界面**重新实现 5 个页面**（布局/交互与旧版完全不同），不复用旧页面类。
- 复用点：`widgets/charts.py`（图表）、`widgets/side_panel.py`（新增/编辑表单）、`widgets/image_dialog.py`（货品图片，见待明确 #3）、`utils.py`（`safe_str/make_number_item/show_error/log_error`）、`image_store.py`、`database.py`。
- 新页面**不**使用 `PageBanner`（旧彩色横幅），改用自己的卡片/侧栏风格。

---

### 2. 完整文件清单

图例：🆕 新增 ｜ ✏️ 修改 ｜ 📦 原样移动 ｜ ✅ 原样保留

#### 2.1 入口与骨架

| 路径 | 状态 | 一句话职责 |
|------|------|-----------|
| `main.py` | ✏️ | 默认入口：全局 excepthook + v2 调色板 + 启动备份/迁移 → 打开**新界面** `ui_v2.app_window.MainWindowV2` |
| `main_classic.py` | 🆕 | 经典版入口：`sys.path` 垫片 + 旧调色板 + 启动备份/迁移 → 打开 `ui_classic/main_window.py` 的 `MainWindow` |
| `ui_classic/main_window.py` | 📦 | 旧壳（顶部横向 Tab + QStackedWidget + SidePanel），原样 |
| `ui_classic/theme.py` | 📦 | 旧样式令牌与样式表，原样 |
| `ui_classic/pages/{stats,customers,products,orders,profit_view}.py` | 📦 | 旧 5 页，原样（**唯一例外**：`products.py` 删除零成本校验，见 §2.4） |

#### 2.2 新界面包 `ui_v2/`

| 路径 | 状态 | 一句话职责 |
|------|------|-----------|
| `ui_v2/__init__.py` | 🆕 | 包标记 |
| `ui_v2/theme.py` | 🆕 | v2 设计令牌（色/圆角/阴影/字体）+ `V2_STYLESHEET` + `V2_DIALOG_STYLE`（含兼容 class 名） |
| `ui_v2/state.py` | 🆕 | `AppState`：全局搜索词 / 时间范围 / 各页筛选 / 选中项，带 Qt 信号，供各页订阅 |
| `ui_v2/data_api.py` | 🆕 | 页面唯一数据出入口：封装 `db` 查询 + pandas 派生（占比/复购/玉种/产地/连续月度），**无 Qt**，可离线测试 |
| `ui_v2/app_window.py` | 🆕 | 新壳 `MainWindowV2`：左侧导航 + 顶栏 + QStackedWidget；持有 `AppState`；跨页跳转与筛选注入 |
| `ui_v2/components/__init__.py` | 🆕 | 包标记 |
| `ui_v2/components/card.py` | 🆕 | 通用卡片容器（标题 + 副标题 + 内容），对应设计稿 `.card` |
| `ui_v2/components/side_nav.py` | 🆕 | 左侧导航：品牌区 + 5 导航项 + 底部数据状态 |
| `ui_v2/components/top_bar.py` | 🆕 | 顶栏：全局搜索框 + 时间范围 chip + 导出 Excel + 「＋ 记一笔」 |
| `ui_v2/components/chip_bar.py` | 🆕 | 筛选 chips 条（可点、带计数、单选高亮） |
| `ui_v2/components/kpi_card.py` | 🆕 | KPI 卡（常规 + hero 主色大卡两种形态） |
| `ui_v2/components/detail_panel.py` | 🆕 | 右侧详情面板（头像/字段列表/成交历史列表/操作按钮），客户与货品共用 |
| `ui_v2/components/todo_card.py` | 🆕 | 概览「待处理」清单，项可点击并携带跳转条件 |
| `ui_v2/pages/__init__.py` | 🆕 | 包标记 |
| `ui_v2/pages/base.py` | 🆕 | `BasePage`：注入 `confirm/notify`、订阅 `AppState`、统一可测试接口骨架 |
| `ui_v2/pages/overview.py` | 🆕 | 概览页：KPI 行 + 核心客户预警 + 待办 + 月度组合图 + 玉种环形 |
| `ui_v2/pages/customers.py` | 🆕 | 客户页：左列表（筛选 chips + 表格）+ 右详情（含成交历史） |
| `ui_v2/pages/products.py` | 🆕 | 货品页：左列表 + 右货品档案（含成交记录）+ 底部说明 |
| `ui_v2/pages/orders.py` | 🆕 | 流水页：成交流水表（亏损单标红）+ 说明 |
| `ui_v2/pages/analysis.py` | 🆕 | 分析页：客户消费占比 + 复购分布 + 产地分布 |

#### 2.3 共享基础设施（原地保留 ✅）

| 路径 | 状态 | 说明 |
|------|------|------|
| `widgets/charts.py` | ✏️ | **追加** 5 个新绘制函数（§6），旧函数签名不动 |
| `widgets/side_panel.py` | ✅ | 表单面板，两套界面共用（v2 样式表提供同名 class 名） |
| `widgets/combo.py` | ✅ | `LimitedCombo` |
| `widgets/banner.py`/`cards.py`/`dialogs.py` | ✅ | 经典版专用，新界面不引用 |
| `widgets/image_dialog.py` | ✏️（可选） | 若复用则加**向后兼容** `style=None` 参数（见待明确 #3） |
| `database.py` | ✏️ | **只追加** 3 个新查询函数（§4），既有函数零改动、schema 不升版 |
| `image_store.py` / `utils.py` | ✅ | 原样 |
| `customer.db` | ✅ | 用户真实数据，不动 |

#### 2.4 文档与测试

| 路径 | 状态 | 说明 |
|------|------|------|
| `bug-log.md` | ✏️ | 改写 `opt-014`（C4）描述：**移除**零成本提示；补记本次界面重构 |
| `ui_classic/pages/products.py` | ✏️ | **移除** `_confirm_zero_cost` 及两处调用（用户拍板：成本 0 就是没有成本） |
| `smoke_test.py` | ✏️ | 旧冒烟测试加 `ui_classic` 垫片（导入路径适配），断言逻辑不变 |
| `test_charts_render.py` | ✏️ | 同上适配 |
| `smoke_test_v2.py` | 🆕 | 新界面离屏冒烟 + 端到端（见 §8） |
| `docs/system_design.md` / `docs/class-diagram.mermaid` / `docs/sequence-diagram.mermaid` | 🆕 | 本设计产物 |

---

### 3. 组件树

```
MainWindowV2 (QMainWindow, objectName=qMainWindowV2)
└─ centralWidget (QWidget)  ── QHBoxLayout
   ├─ SideNav               [#sideNav, 固定宽 ~212px]
   │  ├─ brandBox           [#navBrand] 玉色圆标记 + "客户管理 / JADE LEDGER"
   │  ├─ navList            [#navList]
   │  │   ├─ nav_overview   "◈ 概览"
   │  │   ├─ nav_customers  "◍ 客户"
   │  │   ├─ nav_products   "◇ 货品"
   │  │   ├─ nav_orders     "≡ 流水"
   │  │   └─ nav_analysis   "◐ 分析"
   │  └─ dataStatus         [#dataStatus] "自动备份正常 · 已就绪"
   └─ rightCol (QWidget)    ── QVBoxLayout
      ├─ TopBar             [#topBar]  ── QHBoxLayout
      │  ├─ globalSearch    [#topSearch]  QLineEdit(⌕ + 占位符 + ⌘K)
      │  ├─ timeRangeChip   [#timeRangeChip] QPushButton "全部时间"
      │  ├─ exportBtn       [#exportBtn] "导出 Excel"
      │  └─ addRecordBtn    [#addRecordBtn, btn_primary] "＋ 记一笔"
      └─ pageStack          [#pageStack] QStackedWidget
         ├─ OverviewPage    [#page_overview]
         │  ├─ kpiRow  ── QHBoxLayout
         │  │   ├─ KpiCard hero        [#kpi_revenue]  累计营业额(单数/毛利/毛利率)
         │  │   ├─ KpiCard             [#kpi_customers] 成交客户(近30天活跃)
         │  │   ├─ KpiCard             [#kpi_products] 货品档案(在库)
         │  │   └─ KpiCard             [#kpi_recent]   近两月营业额(沉睡客户)
         │  ├─ splitRow ── QHBoxLayout
         │  │   ├─ coreCard            [#card_core]
         │  │   │   ├─ row1            avatar + name + meta + shareBig
         │  │   │   ├─ alertBar        红色预警条 "已 N 天未成交"
         │  │   │   └─ trailRow        成交轨迹点(每笔月份/金额 + 末格红色 gap)
         │  │   └─ TodoCard            [#card_todo] 3 项，项名 todo_0/1/2
         │  ├─ splitRow ── QHBoxLayout
         │  │   ├─ Card                [#card_monthly] 标题 + 图例 + 洞察 + miniStats
         │  │   │   └─ canvas_monthly  FigureCanvas(柱=营业额 / 线=利润 / 连续月轴)
         │  │   └─ Card                [#card_jade]
         │  │       ├─ canvas_jade     FigureCanvas(玉种环形)
         │  │       └─ legendGrid      QGridLayout 双列图例(其他N种/未标注)
         ├─ CustomerPage     [#page_customers]
         │  ├─ leftCard       [#card_customer_list]
         │  │   ├─ ChipBar           [#chips_customers] 全部/核心/近30天活跃/沉睡/从没成交
         │  │   ├─ table_customers   [#table_customers] 编号/昵称(+标签)/单数/累计/占比(迷你条)/最近成交
         │  │   └─ empty_customers   [#empty_customers]
         │  └─ DetailPanel    [#detail_customer] 头像/字段列表/成交历史/编辑·删除
         ├─ ProductPage      [#page_products]
         │  ├─ leftCard       [#card_product_list]
         │  │   ├─ ChipBar           [#chips_products] 全部/在库/已售/未标玉种/未标产地
         │  │   ├─ table_products    [#table_products] 编号/商品名/玉种/产地/克重/售价/状态
         │  │   └─ empty_products    [#empty_products]
         │  ├─ DetailPanel    [#detail_product] 货品档案/成交记录/图片·编辑·删除
         │  └─ insightCard    说明"玉种/产地/克重已独立成列"
         ├─ OrderPage        [#page_orders]
         │  ├─ table_orders          [#table_orders] 序号/客户/货品(+亏损标签)/数量/小计/成交时间
         │  ├─ empty_orders          [#empty_orders]
         │  └─ insightCard
         └─ AnalysisPage     [#page_analysis]
            ├─ Card canvas_share      [#chart_share]      客户消费占比横条(真实0–100%)
            ├─ splitRow
            │  ├─ Card canvas_repurchase [#chart_repurchase] 复购分布柱 + 洞察
            │  └─ Card canvas_origin     [#chart_origin]     产地分布柱 + 洞察
   └─ SidePanel (复用 widgets/side_panel.py, #sidePanel, 默认隐藏)  新增/编辑表单
```

> 复用 `SidePanel` 的后浮动式表单；`MainWindowV2` 与经典版一样在右侧挂 `SidePanel`。

---

### 4. 数据结构与接口

#### 4.1 `AppState`（`ui_v2/state.py`）

```
class AppState(QObject):
    searchChanged   = pyqtSignal(str)     # 全局搜索词
    monthsChanged   = pyqtSignal(int)     # 时间范围：0=全部, 12/6/3
    filtersChanged  = pyqtSignal()        # 任一页筛选变化

    search: str = ''
    months: int = 0
    customer_filter: str = 'all'          # all|core|active|sleep|never
    product_filter: str = 'all'           # all|stock|sold|nojade|noorigin
    order_loss_only: bool = False
    selected_customer_id: str|None = None
    selected_product_id:  str|None = None

    set_search(text); set_months(m); set_customer_filter(k); set_product_filter(k)
    set_order_loss_only(b); reset_filters(); range_label() -> str
```

#### 4.2 页面可编程接口（见 §8 测试契约的完整版）

统一基类 `BasePage(QWidget)` 提供：`refresh()` / `apply_search(text)` / `set_time_range(months)` / `snapshot() -> dict`。
各页在此基础上扩展（`apply_filter/select_*/row_count/...`）。

#### 4.3 `database.py` 需要新增的查询函数（仅追加，不改既有语义）

现有可复用：`get_all_customers / get_all_products / get_all_orders / get_monthly_summary / get_profit_view / get_next_id / get_next_seq / get_*_order_count`。
**新增 3 个**（口径与 `get_profit_view` 的快照算法完全一致，保证数字自洽）：

| 函数 | 入参 | 返回列 |
|------|------|--------|
| `get_orders_detail(months=None, loss_only=False, keyword='', customer_id=None, product_id=None)` | 时间范围（月）/ 仅亏损 / 关键词 / 指定客户 / 指定货品 | `序号, 客户ID, 客户昵称, 消费商品编号, 商品名, 数量, 成交单价, 小计, 成本小计, 毛利, 消费时间` |
| `get_customer_stats(months=None)` | 时间范围（月） | `客户ID, 昵称, 性别, 备注, 单数, 累计消费, 最近成交日期, 距今天数` |
| `get_product_stats()` | 无 | `消费商品编号, 商品名, 玉种, 产地, 克重, 价格, 成本每件, 库存, 置办时间, 图片, 售出件数, 销售额, 利润, 最近成交日期` |

**SQL 口径（关键，保证与既有报表一致）**：

```sql
-- get_orders_detail 核心表达式（快照优先，商品已删则回退当前价，与 get_profit_view 同口径）
小计     = o.消费商品个数 * COALESCE(o.成交单价, p.价格, 0)
成本小计 = o.消费商品个数 * COALESCE(o.成交成本, p.成本每件, 0)
毛利     = 小计 - 成本小计
-- LEFT JOIN 客户表 / 商品表；ORDER BY o.消费时间 DESC, o.序号 DESC
-- months 非空时:  WHERE o.消费时间 >= date('now','localtime','-'||months||' months')
-- loss_only:      AND (COALESCE(o.成交单价,0) - COALESCE(o.成交成本,0)) < 0
-- keyword:        LIKE 匹配 序号/客户昵称/商品名/客户ID/商品编号
```

`距今天数 = CAST(JULIANDAY('now','localtime') - JULIANDAY(MAX(o.消费时间)) AS INTEGER)`（对齐 `get_rfm_data` 的 R）。

**无需新增/无需升版的派生项**（在 `ui_v2/data_api.py` 用 pandas 计算，避免过度新增 SQL）：
- 客户**营业额占比** = 累计消费 / Σ累计消费（受时间范围影响）；
- **玉种结构**分布（含「其他 N 种」「未标注」合并规则）；
- **产地分布**；
- **复购次数分布**（按 `单数` 分箱）；
- **连续月份序列**（复用 `get_monthly_summary()` + `reindex` 补齐无成交月为 0，与 `draw_monthly_trend` 同逻辑）。

#### 4.4 `ui_v2/data_api.py` 接口（无 Qt，可离线测）

```
customer_stats(months=0) -> DataFrame[+ 占比]
product_stats()          -> DataFrame
orders_detail(months=0, loss_only=False, keyword='', customer_id=None, product_id=None) -> DataFrame
overview_kpis(months_last=2) -> dict{revenue, orders, profit, margin_rate,
     customers, active30, products, in_stock, recent_revenue, dormant}
core_customer() -> dict{id,name,orders,amount,share,days,trail:[{month,amount}]}
todo_items()    -> list[{n, kind('w'|'d'|'g'), text, sub, go, cust_filter?|order_filter?}]
monthly_series() -> DataFrame[月份, 营业额, 利润]（连续月轴，补 0）
jade_distribution()      -> list[(label, count, is_other|is_unlabeled)]
origin_distribution()    -> list[(label, count)]
repurchase_distribution() -> list[(label, count)]   # 1次/2次/3次/≥4次
```

---

### 5. 状态管理方案

**单一事实源：`AppState`（QObject + 信号），由 `MainWindowV2` 持有并下发给每个页面。**

| 状态 | 归属 | 传播方式 | 重置时机 |
|------|------|----------|----------|
| 全局搜索词 `search` | AppState | `searchChanged` → 三页（客户/货品/流水）各自用 `data_api.*(keyword=...)` 重渲染 | 跨页待办跳转时清空（照抄设计稿 JS） |
| 时间范围 `months` | AppState | `monthsChanged` → 客户页、流水页、分析页重渲染 | 用户点 chip 循环切换；不自动重置 |
| 客户页筛选 `customer_filter` | AppState | `filtersChanged` → 客户页 | 待办项注入；从「全部」开始 |
| 货品页筛选 `product_filter` | AppState | `filtersChanged` → 货品页 | 默认「全部」 |
| 流水亏损过滤 `order_loss_only` | AppState | `filtersChanged` → 流水页 | 待办项注入；切页不自动清 |
| 选中项 `selected_*_id` | AppState | 页面内部刷新详情 | 列表变化后若选中项被过滤掉，回退到首行（照抄设计稿） |

**跨页跳转**（待办项 → 带条件跳转）：

```
OverviewPage.todo_clicked(go, cust_filter?, order_filter?)
   → MainWindowV2.goto(go, customer_filter=..., order_loss_only=...)
       → state.set_search('')          # 清搜索
       → state.set_*_filter(...)       # 注入条件
       → nav 高亮 + pageStack.setCurrentIndex + page.refresh()
```

> 采用「MainWindow 持有 AppState」而非全局单例：便于测试注入、避免类级可变状态。

---

### 6. 图表清单

`widgets/charts.py` 现有函数（**签名/行为一律不动**）：`make_canvas` / `make_chart_card` / `draw_profit_barh` / `draw_monthly_trend` / `draw_sales_barh` / `draw_rfm_bars` / `draw_rfm_donut`（经典版继续用）。

新界面新增 5 个绘制函数（**追加到同文件**，纯新增，不影响旧调用点）：

| 图 | 位置 | 是否复用现成 | 处理 |
|----|------|-------------|------|
| 月度营业额与利润（**柱=营业额 + 线=利润**，连续月轴，1月与首月标年份） | 概览 | 部分（连续月轴逻辑可复用 `draw_monthly_trend` 的 reindex 思路，但形态是柱+线） | **新增** `draw_monthly_combo(fig, monthly)` |
| 玉种结构环形图 + 中心件数 | 概览 | 借鉴 `draw_rfm_donut` 结构 | **新增** `draw_jade_donut(fig, labels, vals, colors)`（图例由 Qt `legendGrid` 渲染，非图内） |
| 客户消费占比横向条形（**真实 0–100%，不归一化**，前 8） | 分析 | 借鉴 `draw_profit_barh` | **新增** `draw_customer_share_barh(fig, df, top_n=8)`（`xlim=(0,100)`，右端标注 %） |
| 复购次数分布柱状 + "N人"标签 | 分析 | 借鉴 `draw_sales_barh`（转竖）/`draw_rfm_bars` | **新增** `draw_repurchase_bars(fig, labels, vals)` |
| 产地分布柱状（未标注灰色） | 分析 | 同上 | **新增** `draw_origin_bars(fig, labels, vals, colors)` |

**复用**：`make_canvas()`、`make_chart_card()`（均不 `import theme`，天然共享）。
**兼容保证**：只增不改 → 经典版 `from widgets.charts import draw_monthly_trend, ...` 全部照旧可用。

---

### 7. 有序任务列表

> 约束：≤5 个任务；每任务 ≥3 个相关文件；T01 为基础设施；依赖尽量收敛。
> 每个任务给出「改哪些文件 + 完成判据」。**本阶段不执行，仅排程。**

#### T01 · 项目骨架与双入口隔离（P0）
- **改动文件**
  - 📦 `git mv main_window.py theme.py pages/ → ui_classic/`
  - 🆕 `main_classic.py`（sys.path 垫片 + 经典启动）
  - ✏️ `main.py`（切到 v2 调色板 + 新壳入口）
  - 🆕 `ui_v2/__init__.py`、`ui_v2/theme.py`、`ui_v2/state.py`、`ui_v2/app_window.py`（空壳：导航 + 顶栏 + 空 QStackedWidget）
- **依赖**：无
- **完成判据**
  1. `QT_QPA_PLATFORM=offscreen` 下 `python main_classic.py` 能构造经典 `MainWindow`，5 页行数正常（等价旧 `smoke_test.py` 断言）；
  2. `python -c "import ui_v2.app_window"` 无错；
  3. `main.py` 能起 v2 空壳（导航/顶栏可见、切口无异常）。

#### T02 · 数据接口层与图表扩充（P0）
- **改动文件**
  - ✏️ `database.py`（**追加** `get_orders_detail` / `get_customer_stats` / `get_product_stats`，不动既有函数）
  - ✏️ `widgets/charts.py`（**追加** §6 的 5 个绘制函数，不改旧函数）
  - 🆕 `ui_v2/data_api.py`（封装 db + pandas 派生）
- **依赖**：T01
- **完成判据**
  1. 新查询返回列名与 §4.3 完全一致；`get_orders_detail` 的 `小计/毛利` 与 `get_profit_view` 对同一批数据**求和相等**；
  2. `smoke_test.py` 既有 13 项断言**全绿**（证明既有语义未变）；
  3. `data_api.jade_distribution()` / `repurchase_distribution()` 在真实库上返回非空且合计等于总件数/总客户数。

#### T03 · 概览页 + 客户页（P1）
- **改动文件**
  - 🆕 `ui_v2/pages/base.py`、`ui_v2/components/{card,kpi_card,chip_bar,detail_panel,todo_card}.py`
  - 🆕 `ui_v2/pages/overview.py`、`ui_v2/pages/customers.py`
- **依赖**：T01、T02
- **完成判据**
  1. 概览页 KPI 四项数值与 `data_api.overview_kpis()` 一致；核心客户占比=全量第一且小数位正确；待办 3 项可点击跳转并注入筛选；
  2. 客户页 chips 计数正确、点行右侧详情切换、成交历史（含亏损标签）正确；
  3. 两页控件 objectName 与 §8 命名规范一致，且 `page.snapshot()` 可被无鼠标读取。

#### T04 · 货品页 + 流水页 + 分析页（P1）
- **改动文件**
  - 🆕 `ui_v2/pages/products.py`、`ui_v2/pages/orders.py`、`ui_v2/pages/analysis.py`
  - ✏️（可选，待明确 #3）`widgets/image_dialog.py`（加 `style=None` 向后兼容参数）
- **依赖**：T01、T02
- **完成判据**
  1. 货品页 chips 计数正确、成本 0 显示「无成本 + 全额毛利」**不打任何警告**、成交记录含「× 数量」（数量>1）；
  2. 流水页亏损单整行淡红 + 「亏损」标签；`loss_only` 过滤行数 = `data_api` 计算值；
  3. 分析页三图数值与 `data_api` 派生一致，占比图按真实 0–100% 绘制。

#### T05 · 接线、可测试性收口与经典版修正（P0）
- **改动文件**
  - ✏️ `ui_v2/app_window.py`（nav/topbar/state 全量接线、跨页跳转、`goto()`）
  - ✏️ `main.py`（最终切换 + 导出 Excel 复用 `db.export_to_excel`）
  - ✏️ `ui_classic/pages/products.py`（**移除**零成本校验 `_confirm_zero_cost` 及两处调用）
  - ✏️ `bug-log.md`（改写 opt-014/C4 描述 + 记录本次重构）
  - ✏️ `smoke_test.py` / `test_charts_render.py`（补 `ui_classic` 垫片）
  - 🆕 `smoke_test_v2.py`（离线端到端，见 §8）
- **依赖**：T03、T04
- **完成判据**
  1. `smoke_test.py`（经典）+ `smoke_test_v2.py`（新版）**双绿**；
  2. 端到端脚本在无鼠标、无阻塞弹窗下跑通：新增/编辑/删除客户·货品·流水、记一笔、时间范围切换、全局搜索、待办跳转、图片挂载；
  3. 零成本商品在**经典版与新界面**均不再弹提示；
  4. 经典版 A/B 对照：`main_classic.py` 与迁移前行为一致。

#### 任务依赖图

```mermaid
graph TD
    T01[T01 骨架与双入口隔离] --> T02[T02 数据接口层与图表扩充]
    T01 --> T03[T03 概览页+客户页]
    T01 --> T04[T04 货品页+流水页+分析页]
    T02 --> T03
    T02 --> T04
    T03 --> T05[T05 接线·测试收口·经典版修正]
    T04 --> T05
```

---

### 8. ★ 可测试性契约（重点交付物）

目标：**不经鼠标、不弹阻塞模态框，即可驱动并断言全部增删查改与业务流程。**

#### 8.1 `setObjectName` 命名规范（控件唯一可定位）

| 类别 | 规则 | 示例 |
|------|------|------|
| 导航项 | `nav_<page>` | `nav_overview` `nav_customers` `nav_products` `nav_orders` `nav_analysis` |
| 顶栏控件 | 固定名 | `topSearch` `timeRangeChip` `exportBtn` `addRecordBtn` |
| 页面根 | `page_<page>` | `page_customers` |
| 列表表格 | `table_<page>` | `table_customers` `table_products` `table_orders` |
| 筛选 chips 容器 | `chips_<page>` | `chips_customers` |
| 单个 chip | `chip_<page>_<filter>` | `chip_customers_sleep` `chip_products_noorigin` |
| 详情面板 | `detail_<entity>` | `detail_customer` `detail_product` |
| 空态标签 | `empty_<page>` | `empty_customers` |
| KPI 卡 / 值 | `kpi_<name>` / `kpiValue_<name>` | `kpi_revenue` / `kpiValue_revenue` |
| 待办项 | `todo_<index>`，动态属性 `go=<page>`、`filter=<x>` | `todo_0`（`go=customers, filter=sleep`） |
| 图表画布 | `canvas_<name>` | `canvas_monthly` `canvas_jade` `canvas_share` `canvas_repurchase` `canvas_origin` |
| 表单面板 | 复用 `#sidePanel`；字段按 `SidePanel.widgets[<字段名>]` 取 | `panel.widgets['昵称']` |

> 规范强制点：所有页面 `setObjectName` 在**构造时一次性设定**；chips 用 `objectName` 而非仅 `data-*`，保证 `findChild(name)` 可命中。

#### 8.2 页面级可编程 API（无鼠标驱动全部交互）

```
class BasePage(QWidget):
    def __init__(self, state: AppState, nav=None):
        self.confirm = self._default_confirm   # (title, msg) -> bool，测试可替换
        self.notify  = self._default_notify     # (title, msg) -> None
    def refresh(self) -> None                  # 按当前 AppState 重渲染
    def apply_search(self, text: str) -> None  # 等价键盘输入搜索
    def set_time_range(self, months: int) -> None
    def snapshot(self) -> dict                 # 见 8.4

# 客户页
CustomerPage.apply_filter(key)                 # 'all'|'core'|'active'|'sleep'|'never'
CustomerPage.select_customer(cid)              # 右侧详情随之切换
CustomerPage.row_count() -> int
CustomerPage.visible_ids() -> list[str]
CustomerPage.current_detail() -> dict|None
# 货品页
ProductPage.apply_filter(key)                  # 'all'|'stock'|'sold'|'nojade'|'noorigin'
ProductPage.select_product(pid); row_count(); visible_ids(); current_detail()
# 流水页
OrderPage.set_loss_only(bool); search(text); row_count() -> int; visible_seqs() -> list[str]
# 概览页
OverviewPage.kpis() -> dict
OverviewPage.todo_items() -> list[dict]
OverviewPage.trigger_todo(index) -> None       # 等价点击待办项（含跨页跳转）
OverviewPage.core_customer() -> dict
OverviewPage.monthly_series() -> list[dict]
OverviewPage.jade_distribution() -> list
# 分析页
AnalysisPage.share_data() / repurchase_data() / origin_data() -> list
# 壳
MainWindowV2.goto(page_key, **filters)          # 不经鼠标完成切页 + 注入筛选
```

#### 8.3 业务动作必须以「不弹阻塞模态框」方式可驱动

**统一机制**：`BasePage` 暴露 `self.confirm(title,msg)->bool` 与 `self.notify(title,msg)->None`，默认实现才是 `QMessageBox`。测试注入 `page.confirm = lambda t,m: True; page.notify = lambda t,m: None` 即可无人值守跑通。

| 业务动作 | 可测调用方式 | 必测行为 |
|----------|-------------|----------|
| 新增客户 | `page.save_new_customer(vals)` 或 `panel.open_for(...); panel.widgets['昵称'].setText('x'); panel.save_btn.click()` | 入库 + 表格行数 +1 + `get_next_id` 递增 |
| 编辑客户 | `page.save_edit_customer(cid, vals)` | 字段更新 + `修改时间` 变化 |
| 删除客户 | `page.delete_customer(cid, confirm=page.confirm)`（默认 confirm 被替换为恒真） | 有消费记录时强警告文案正确、确认后级联删除 |
| 新增/编辑/删除货品 | 同上族 `save_new_product/save_edit_product/delete_product` | 库存联动 + 图片目录清理 (`image_store.delete_product_images`) |
| 记一笔（新增流水） | `page.save_new_order(vals)`＋`page.product_stock_cache` 已载入 | 扣库存 + 快照写入 + 亏损校验可注入 |
| 编辑流水（换商品/改数量） | `page.save_edit_order(...)` | 差额/换货回补与重取快照 |
| 亏损确认 | `page._confirm_loss(unit_price, unit_cost, qty)` → 走 `self.confirm` | 亏损单可被「确认」放行 |
| 时间范围切换 | `page.set_time_range(12)` 或 `state.set_months(12)` | 客户金额/流水行数随之重算 |
| 全局搜索 | `page.apply_search('客户A')` 或 `state.set_search('客户A')` | 三页命中行数正确 |
| 待办带条件跳转 | `window.goto('customers', customer_filter='sleep')` | 切页 + chips 高亮 + 行数=沉睡数 |
| 图片挂载 | `ProductPage.attach_image(pid, path)`（内部直调 `image_store.add_image` + `update_product_images`，**不经 QFileDialog**） | 图片列表 +1、主图/缩略图落盘 |
| 导出 Excel | `window.export_data()` 需可注入保存路径：`window.export_path_override='/tmp/x.xlsx'`（避免 `QFileDialog`） | 文件生成且含 6 个 sheet |

> **约束给工程师**：新页面**禁止**在业务流程里直接 `QMessageBox.question/information`；一律经 `self.confirm/self.notify`。文件选择一律经可注入的路径解析（`self.export_path_override`、`attach_image(path)`）。

#### 8.4 可断言状态读接口（每页暴露）

| 页面 | 读接口 | 返回 |
|------|--------|------|
| 通用 | `snapshot()` | `{page, row_count, filter, search, months, selected_id}` |
| 客户页 | `row_count() / current_filter() / selected_customer_id() / current_detail() / visible_ids()` | 行数 / 筛选 / 选中 / 详情 dict / 可见编号列表 |
| 货品页 | `row_count() / current_filter() / current_detail() / visible_ids()` | 同上 |
| 流水页 | `row_count() / visible_seqs() / loss_only()` | 行数 / 序号列表 / 是否仅亏损 |
| 概览页 | `kpis() / todo_items() / core_customer() / monthly_series() / jade_distribution()` | 见 §4.4 结构 |
| 分析页 | `share_data() / repurchase_data() / origin_data()` | 列表 |

#### 8.5 测试脚手架约定

- `smoke_test_v2.py`：`QT_QPA_PLATFORM=offscreen`；构造 `AppWindowV2` + 注入恒真 `confirm`；写路径测试对齐 `smoke_test.py`（`db.DB_PATH` 指向临时副本，跑完还原）。
- 测试可直接断言 `data_api.*`（纯函数）与页面读接口一致，避免「UI 与数据两层各自为真」。

---

### 9. 依赖包与待明确事项

#### 9.1 依赖包变更：**无**
```
# 无新增、无升级。继续使用本机已装：
PyQt6, pandas, matplotlib, numpy, openpyxl, Pillow
```

#### 9.2 待明确事项（请 team-lead 与用户确认，勿自行猜测）

1. **经典版打包与快捷方式**：经典版需要独立 exe（`dist/客户管理工具-经典版.exe`）+ 第二个 `.spec`；桌面快捷方式由谁创建？（本阶段不动 `dist/`、不打包）
2. **`widgets/` 迁移粒度**：接受「只移 `pages/theme/main_window`、`widgets/` 作为共享基础设施原地保留」这一决策吗？（替代方案：整体搬入 `ui_classic/` + 为图表写再导出 shim）
3. **图片弹窗复用方式**：接受对 `widgets/image_dialog.py` 做一次「加 `style=None` 参数」的**向后兼容**改动来复用？还是在新界面放一份适配主题的副本？
4. **时间范围档位与默认**：确认档位为「全部 / 近 12 / 近 6 / 近 3 个月」循环切换、默认「全部」。
5. **复购分箱**：确认分箱为「1 次 / 2 次 / 3 次 / ≥4 次」还是照抄设计稿的「1次 / 2次 / 4次」。
6. **玉种「其他 N 种」阈值**：件数少于多少合并为「其他」？（设计稿未给具体阈值；「未标注」单列灰色已明确）
7. **全局搜索跨页行为**：确认在概览/分析页输入搜索词时**自动跳转到客户页**（设计稿 JS 如此）。
8. **毛利口径**：确认 KPI 的毛利/毛利率 = `Σ(小计) − Σ(成本小计)`（与 `get_profit_view` 一致）。
9. **窗口尺寸**：新界面默认/最小尺寸？（现经典版 1200×750）
10. **经典版入口位置**：仅桌面快捷方式，还是同时保留开始菜单入口？

---

## Appendix · 类图与调用时序

见 `docs/class-diagram.mermaid` 与 `docs/sequence-diagram.mermaid`（同步内嵌于下方）。

### 类图

```mermaid
classDiagram
    class AppState {
        +str search
        +int months
        +str customer_filter
        +str product_filter
        +bool order_loss_only
        +str selected_customer_id
        +str selected_product_id
        +set_search(text)
        +set_months(m)
        +set_customer_filter(k)
        +set_product_filter(k)
        +set_order_loss_only(b)
        +range_label() str
    }

    class MainWindowV2 {
        +AppState state
        +dict pages
        +SidePanel side_panel
        +goto(page_key, **filters)
        +switch_page(key)
        +export_data()
    }

    class SideNav
    class TopBar
    class Card
    class KpiCard
    class ChipBar
    class DetailPanel
    class TodoCard

    class BasePage {
        +confirm(title,msg) bool
        +notify(title,msg)
        +refresh()
        +apply_search(text)
        +set_time_range(months)
        +snapshot() dict
    }
    class OverviewPage {
        +kpis() dict
        +todo_items() list
        +trigger_todo(i)
        +core_customer() dict
        +monthly_series() list
        +jade_distribution() list
    }
    class CustomerPage {
        +apply_filter(key)
        +select_customer(cid)
        +row_count() int
        +visible_ids() list
        +current_detail() dict
    }
    class ProductPage {
        +apply_filter(key)
        +select_product(pid)
        +attach_image(pid, path)
        +current_detail() dict
    }
    class OrderPage {
        +set_loss_only(b)
        +search(text)
        +row_count() int
        +visible_seqs() list
    }
    class AnalysisPage {
        +share_data() list
        +repurchase_data() list
        +origin_data() list
    }

    class DataAPI {
        <<module ui_v2.data_api>>
        +customer_stats(months)
        +product_stats()
        +orders_detail(...)
        +overview_kpis(months_last)
        +core_customer()
        +todo_items()
        +monthly_series()
        +jade_distribution()
        +origin_distribution()
        +repurchase_distribution()
    }

    class Database {
        <<module database>>
        +get_orders_detail(...)
        +get_customer_stats(months)
        +get_product_stats()
        +get_monthly_summary()
        +get_all_*()
    }

    class Charts {
        <<module widgets.charts>>
        +draw_monthly_combo(fig, monthly)
        +draw_jade_donut(fig, labels, vals, colors)
        +draw_customer_share_barh(fig, df, top_n)
        +draw_repurchase_bars(fig, labels, vals)
        +draw_origin_bars(fig, labels, vals, colors)
    }

    MainWindowV2 --> AppState : holds
    MainWindowV2 *-- SideNav
    MainWindowV2 *-- TopBar
    MainWindowV2 o-- BasePage : pages
    MainWindowV2 *-- SidePanel
    BasePage <|-- OverviewPage
    BasePage <|-- CustomerPage
    BasePage <|-- ProductPage
    BasePage <|-- OrderPage
    BasePage <|-- AnalysisPage
    OverviewPage *-- KpiCard
    OverviewPage *-- TodoCard
    OverviewPage *-- Card
    CustomerPage *-- ChipBar
    CustomerPage *-- DetailPanel
    ProductPage *-- ChipBar
    ProductPage *-- DetailPanel
    CustomerPage ..> DataAPI
    ProductPage ..> DataAPI
    OrderPage ..> DataAPI
    OverviewPage ..> DataAPI
    AnalysisPage ..> DataAPI
    DataAPI ..> Database
    OverviewPage ..> Charts
    AnalysisPage ..> Charts
```

### 调用时序

```mermaid
sequenceDiagram
    actor U as 用户
    participant M as MainWindowV2
    participant S as AppState
    participant O as OverviewPage
    participant T as TodoCard
    participant C as CustomerPage
    participant DA as DataAPI
    participant DB as database
    participant CH as widgets.charts

    Note over M: 启动（main.py）
    M->>DB: backup_database() + ensure_schema()
    M->>S: 初始化 AppState()
    M->>O: 构造 + refresh()
    O->>DA: overview_kpis()/core_customer()/monthly_series()/jade_distribution()
    DA->>DB: get_orders_detail()/get_customer_stats()/get_monthly_summary()/get_product_stats()
    DB-->>DA: DataFrames
    DA-->>O: 派生结果(占比/连续月/结构)
    O->>CH: draw_monthly_combo / draw_jade_donut
    CH-->>O: 画布就绪

    Note over U,M: 待办项带条件跳转
    U->>T: 点击「沉睡 N 位」
    T->>M: goto('customers', customer_filter='sleep')
    M->>S: set_search('') + set_customer_filter('sleep')
    M->>C: refresh()
    C->>DA: customer_stats(months)
    DA->>DB: get_customer_stats(months)
    DB-->>DA: 客户统计
    DA-->>C: 行数据(含占比)
    C-->>U: 客户列表(仅沉睡) + chips 高亮

    Note over U,M: 记一笔（新增流水，无阻塞弹窗）
    U->>M: 点击 addRecordBtn
    M->>M: side_panel.open_for('新增消费记录', fields)
    U->>M: 填表 + 保存
    M->>DA: (校验库存/亏损)
    M->>M: confirm()  # 测试可注入恒真
    M->>DB: get_next_seq() + add_order()  # 扣库存 + 快照
    M->>M: side_panel.close_panel(); 当前页 refresh()

    Note over U,M: 时间范围切换
    U->>M: 点击 timeRangeChip(全部→近12个月)
    M->>S: set_months(12)
    S-->>C: monthsChanged(12)
    S-->>M: 当前页 refresh()
    M->>DA: customer_stats(12)/orders_detail(12)
    DA->>DB: 带时间过滤查询
    DB-->>DA: 过滤后数据
    DA-->>M: 重算金额/占比
```

---

**设计结论**：方案在「零新增依赖、零 schema 变更、既有业务函数零改动」的前提下，实现双界面并存、5 页新交互、图表复用与**可编程测试接缝**。请确认 §9.2 待明确事项后进入实现阶段。
