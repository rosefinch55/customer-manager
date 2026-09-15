# QA 测试报告（新界面 CRM v2）

- 作者：严过关（Yan，测试专家）
- 被测：`main` 分支（新界面默认 + 经典版保留）
- 结论：**62 / 62 通过，路由判定 = NoOne（无需返工）**
- 权威执行：`python -m tests.run_all` → 见 `E:\tmp\qa_evidence\run_all.txt`（exit=0）

---

## 1. 总览

| 项 | 值 |
|---|---|
| 自建回归套件 | **62 passed / 0 failed / 0 error**（186.55s） |
| 工程师经典版冒烟 `smoke_test.py` | PASS |
| 工程师新界面冒烟 `smoke_test_v2.py` | PASS |
| 图表渲染 `test_charts_render.py` | PASS |
| 缺失/跳过用例 | 0 |
| 阻断级缺陷 | **0** |
| 轻微缺陷 | 1（见 §5 缺陷 #1，不阻断） |
| 真实库是否被污染 | **否**（sha256 与行数测试前后一致） |

套件文件：`tests/{conftest.py,_helpers.py,test_ui_interactions.py,test_crud.py,test_business_flows.py,test_migration_compat.py,test_edge_cases.py,test_hygiene.py,run_all.py}`

---

## 2. 实际执行命令与原始输出（节选）

### 2.1 全量（一条命令）

```bash
$ python -m tests.run_all
...
>>> pytest 自建回归套件  : PASS (191.7s)
>>> 经典版冒烟 smoke_test.py : PASS (21.9s)
>>> 新界面冒烟 smoke_test_v2.py : PASS (65.9s)
>>> 图表渲染 test_charts_render.py : PASS (14.8s)
*** 全量回归全部通过 ***
exit=0
```

pytest 汇总行（`run_all.txt:71`）：

```
======================= 62 passed in 186.55s (0:03:06) =======================
```

### 2.2 每个用例的 `[OK]` 明细（节选，全部见 `run_all.txt`）

```
[OK] 全部 32 个按钮 + 顶栏搜索框均已接槽（无装饰性控件）
[OK] topSearch：客户命中 1、流水命中 4、货品「籽料」命中 6，清空后复原
[OK] timeRangeChip：四档循环 + 每次客户/流水行数都与独立重算一致
[OK] exportBtn：生成 xlsx，6 sheet，行数与库一致，含新列
[OK] 客户页 5 个 chips 逐个生效且可恢复：{'all':14,'core':1,'active':2,'sleep':6,'never':1}
[OK] 货品页 5 个 chips 逐个生效且可恢复：{'all':22,'stock':5,'sold':17,'nojade':5,'noorigin':19}
[OK] 流水页 仅亏损 1 / 全部 22，切换并可恢复
[OK] 概览 3 个待办：点击均带筛选条件跳转，目标页行数与重算一致
[OK] 客户 CRUD：增/查/改/删全部核对落库通过
[OK] 货品 CRUD：增/查/改/删（含新列）全部核对落库通过
[OK] 流水 CRUD：增/查/改(数量·换货·换客户)/删 全部核对落库 + 库存联动正确
[OK] 图片 CRUD：挂载/查询(仅文件名)/删除/删货品级联清理目录 全部通过
[OK] 级联删除：删客户/删货品均级联清除其流水
[OK] 快照隔离：改商品价 1000→5000 后，历史流水金额仍为 2000（快照不变）
[OK] 库存联动：换商品 → 旧货回补(8→10)、新货扣减(9→6)、按当前价重取快照
[OK] 亏损确认：售价<成本触发「亏损提示」，确认后真的保存成功并扣库存
[OK] 亏损确认：用户选「否」时取消，未落单、库存不变
[OK] 图片 EXIF：竖拍照片(orientation=6) 入库后方向已纠正为 100×200
[OK] 图片入库不撑库：库体积仅 +0B，而图片 754KB；字段只存文件名「1.jpg,2.jpg」
[OK] 启动备份：生成成功，保留上限生效（连备 5 份只留 3 份）
[OK] 迁移保真：总额 (56223.5, 34422.5) 迁移前后逐分一致；14 位客户报表完全一致
[OK] 迁移幂等：连跑三次数据不变；快照列与 v2 商品列均就位
[OK] 加载失败后再筛选/搜索：异常被兜底捕获、进程存活、恢复后照常工作
[OK] 子进程证据：槽内异常下进程 returncode=0 且打印 SURVIVED（不 abort）
[OK] 空昵称 / 空商品名 均被拒且不落库
[OK] 数量 0 / 负数 / 超大(1e9) 均被拒且库存不变
[OK] 0 字节 / 损坏字节 / 非图片扩展名 三类坏文件均被拒，未入库
[OK] 特殊字符搜索：8 种输入 × 三页均不崩溃，数据表未被破坏
[OK] 启动兜底：损坏/缺失结构的库不会让 startup_database 抛异常
[OK] 库被占用：写操作抛 OperationalError（不静默），解锁后恢复正常
[OK] 旧界面核心文件零改动（git diff/status 均无输出，共 9 个）
[OK] 依赖审计：扫描 28 个源文件，第三方仅 ['PIL','PyQt6','matplotlib','pandas']，无新增依赖
[OK] dist 未改动：exe 13976472B/46eff3ad3f4aac1d，_internal 1028 文件，dist 库 d36bad3a9a5e1dc6/user_version=1
[OK] 入口探针：`python main.py` → MainWindowV2（新界面为默认）
[OK] 入口探针：`python main.py --classic` → MainWindow（经典版）
[OK] 入口探针：`python main_classic.py` → MainWindow（经典版，与 --classic 等价）
[OK] 经典版 5 页功能正常：客户 14 / 货品 22 / 流水 22 行与库一致，图表页刷新 OK
```

### 2.3 真实库完整性（测试前后）

```
测试前: REAL DB ver=2 rows=14/22/22 sha256[:16]=4ccae41075f688a6
测试后: REAL DB ver=2 rows=14/22/22 sha256[:16]=4ccae41075f688a6   ← 不变
```

会话级 `_real_db_guard` 夹具在测试开始/结束各核对一次行数、`user_version`、sha256，任一变化即 fail。

### 2.4 旧界面核心文件零改动（证明）

```bash
$ git diff --stat -- main_window.py theme.py pages/stats.py pages/customers.py \
      pages/orders.py pages/profit_view.py utils.py image_store.py widgets/side_panel.py
(空输出)
```

> 注：`pages/products.py` 与 `widgets/image_dialog.py` 有改动，但**均不在硬约束的「零改动」清单内**：
> - `widgets/image_dialog.py`：仅新增可选 `style` 参数，默认 `None` 时行为与重构前完全一致（向后兼容）。
> - `pages/products.py`：移除了「成本为 0 时二次确认」的门槛（`_confirm_zero_cost`）。这属于**经典版行为变更**，
>   请团队知悉；经典版冒烟 `smoke_test.py` 仍全绿，5 页功能正常。

### 2.5 dist 只读核对

```
dist/客户管理工具.exe   : 13976472 bytes, sha256[:16]=46eff3ad3f4aac1d   （符合预期）
dist/_internal          : 1028 个文件                                  （符合预期）
dist/customer.db        : sha256[:16]=d36bad3a9a5e1dc6, user_version=1 （符合预期，字节复制后只读探测）
```

---

## 3. 「无装饰性控件」结论

对**新界面每个可交互控件**都做了「操作 → 可观测变化 → 断言」，期望值由 `tests/_helpers.py` 独立重算：

- 静态双保险：枚举主窗口全部 **32 个 QPushButton + 顶栏搜索框**，断言每一个 `receivers(clicked)/receivers(textChanged) > 0`（无「连槽都没接」的按钮）。
- 行为穷举：顶栏 4 件套（搜索/时间范围/导出/记一笔）、5 个导航、客户 5 chips、货品 5 chips、流水 2 chips、客户/货品/流水三个表格的行点击、客户与货品的 新增/编辑/删除/图片 按钮、概览 3 个待办、侧边表单 保存/取消、时间范围高亮与导出取消——**全部产生真实数据/视图变化，且筛选「切回来能恢复」**。

> 详细控件→操作→变化→证据矩阵见 `tests/TEST_PLAN.md` 第 4 节（UI-01 … UI-21）。

---

## 4. 全部增删查改与业务流程（用数据回答）

- **CRUD**：客户 / 货品 / 消费流水 / 货品图片，四类实体的 增-查-改-删 全部在真实库副本上跑通，**每一步都直接查库核对落库结果**（不只数界面行数）。
- **业务流程**：成交价/成本快照隔离、库存联动（扣减/不足拒绝不扣/编辑差额/换商品回补+重取快照/删单回补）、亏损确认（确认保存 / 取消不落单）、图片压缩入库（长边≤1600、缩略图≤320、EXIF 纠正、PNG/灰度转码、库体积不因图片增长、只存文件名）、v1→v2 迁移（金额逐分不变、幂等、user_version=2）、向后兼容、启动自动备份（含保留上限）、Excel 导出（6 sheet+新列）、新旧界面三条入口切换——**全部通过**。

**用一句话回答用户：「所有增删查改、所有业务流程，62 项测试全部跑通，未发现阻断缺陷。」**

---

## 5. 缺陷清单

### 缺陷 #1 —— 轻微（不阻断）：搜索 `%` / `_` 在流水页被当通配符

- **现象**：顶栏搜索框输入 `%`：客户页 0、货品页 0（按字面量），**流水页 22（等于全表）**。
- **复现**：`goto('orders')` → `search_box.setText('%')` → 行数 == 全表。
- **期望 vs 实际**：期望三页语义一致（都按字面量）；实际流水页按 SQL `LIKE` 通配符。
- **根因定位**：`database.py::get_orders_detail()` 的 `keyword` 分支用 `"... LIKE ?"` 且**未转义 `%`/`_`**；
  对比 `ui_v2/data_api.py::_contains_any()` 用 `str.contains(regex=False)`（字面量）。三页语义不一致。
- **严重程度**：低（仅当用户输入 `%`/`_` 时触发，不崩溃、不串数据）。
- **建议**：流水页关键词改为 `LIKE ... ESCAPE '\'` 并转义 `% _ \`，或统一走 `_contains_any` 的等价字面量匹配。

### 观察项（非缺陷，仅记录）

- 删除客户会级联删除其消费记录，但**不回补商品库存**。经核对，**经典版 `pages/customers.py` 行为完全相同**，
  非本次引入的回归，故不计为缺陷，仅提示产品侧确认是否符合预期。

---

## 6. 未验项（诚实申报）

1. **真人 GUI 交互**：全部在离屏（offscreen）下用信号级点击驱动，未在真实窗口管理器下做像素级鼠标/键盘操作。
2. **模态弹窗**：图片管理弹窗用替身验证「图片按钮已接线」；`QMessageBox` 被全局替换为非阻塞，未做真人点选。
3. **`dist/客户管理工具.exe` 未运行**（按硬约束不跑 PyInstaller、不双击 exe）：仅做大小/哈希/版本核对 + 源码入口探针。
4. **库被占用用例**依赖 SQLite 默认 `timeout=10s`，单例耗时约 10s。
5. **经典版为冒烟级**：验证 5 页构造/行数/图表刷新；未像新界面那样逐控件穷举（本轮重点在新界面）。
6. **性能/大数据量未测**。

---

## 7. 智能路由判定

**NoOne** —— 自建 62 项全通过、工程师两套冒烟全通过、图表渲染正常；
发现的唯一缺陷为轻微（搜索 `%` 语义不一致），不构成返工理由。
（本轮我还自行修正了 3 处**测试代码自身**的问题：空数据页可见性断言时机、图片测试源图过于纯色、备份保留断言误判——均为测试 bug，非源码 bug。）
