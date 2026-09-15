# 增量设计：删客户 → 停用客户（软删除，成交流水永久保留）

> 角色：架构师（高见远 / Bob） · 状态：**主理人已拍板 Q1–Q9 + 补充点 A/B，本文档已收敛**
> 阶段：**只做设计，不写实现、不改源码、不碰 dist/、不 commit**
> 目标库：`E:\claude-code专用文件夹\客户管理工具`（独立 git 仓库，分支 main，回滚点 `77f8523`）
> 运行解释器：`D:\8102240429\python\python.exe`；无头验证 `QT_QPA_PLATFORM=offscreen` + `QT_QPA_FONTDIR="C:\Windows\Fonts"`

---

## 0. 一句话结论

把「删除客户」从**物理删除（级联销毁全部成交流水）**改为**停用（软删除，流水一条不删）**；
数据层加一列 `已停用`（`SCHEMA_VERSION` 2→3，幂等、先备份后迁移），
新界面把「删除」按钮换成「停用 / 恢复」并加「已停用 N」筛选 chip；
`delete_customer()` 保留但加护栏（**仅当客户无任何流水才真删，否则抛可读错误**）；
**所有报表口径一律不变**（停用客户的流水照旧计入：营业额 56223.50 / 成本 34422.50 / 毛利 21801.00 逐分不动）。
概览「核心客户」卡即使该客户被停用也**照旧显示、数字不变，只补一个「已停用」标记**（见补充点 A）。

---

## 1. 现状与根因（已核实）

### 1.1 事实（实测真实库 `customer.db`）

| 项 | 值 |
|----|----|
| `PRAGMA user_version` | `2` |
| 客户表列 | `id, 昵称, 性别, 出生时间, 备注, 创建时间, 修改时间` |
| 客户数 / 有成交客户数 / 流水数 | `14 / 13 / 22` |
| 营业额 / 成本 / 毛利 | `56223.5 / 34422.5 / 21801.0` |
| 例：`000001 客户A` | **4 条流水**（¥18,000 / ¥17,000 / ¥5,000 / ¥2,000）· 累计 ¥42,000（占 74.7%）|

### 1.2 根因（数据销毁链）

1. `database.py::delete_customer(id)` 直接 `DELETE FROM 客户表 WHERE id=?`（第 230–236 行）。
2. `消费表.id` 外键：`FOREIGN KEY (id) REFERENCES 客户表(id) ON DELETE CASCADE`。
3. `get_connection()` 打开 `PRAGMA foreign_keys = ON`（第 174 行）。
4. ⇒ **删客户 = 静默级联删掉其全部成交流水**，历史营业额/毛利随之改变，不可恢复。
5. 新界面 `ui_v2/pages/customers.py::delete_customer`（第 332–360 行）与经典版 `pages/customers.py::delete_customer`（第 216–238 行）**都调用同一个 `db.delete_customer()`** ⇒ 经典版同样有销毁风险。

### 1.3 用户诉求（原话）

- 被问「删客户时他买过的成交流水该怎么处理」→ 选择「**改成「停用客户」，流水保留**」。
- 「**不要吧已经卖掉的商品加回来库存，都已经卖了，记录都要一直保存啊**」→ 删客户/停用**不做任何库存回补**、**不销毁任何流水**。

---

## 2. 数据结构变更 + 迁移方案

### 2.1 目标结构（精确列名/类型/默认值）

在 **客户表** 新增一列（**只加这一列，不加审计列** —— Q1 决定）：

| 列名 | 类型 | 约束 | 默认 | 语义 |
|------|------|------|------|------|
| `已停用` | `INTEGER` | `NOT NULL` | `0` | `0`=正常；`1`=已停用 |

- 选 `INTEGER 0/1` 而非 `状态 TEXT`：值域无歧义、`WHERE 已停用=0` / `SUM(已停用)` 直接可用、和现有 `性别 INTEGER` 风格一致。
- `NOT NULL DEFAULT 0`：`ALTER TABLE ... ADD COLUMN` 时 SQLite 会**自动把已有行回填为 0** ⇒ 14 位老客户迁移后全部「未停用」（无需额外 UPDATE）。
- **Q1 = 不加 `停用时间` 审计列**：保持最小变更，需要时再加。

### 2.2 迁移函数 `_migrate_to_v3(conn)`（幂等）

```python
SCHEMA_VERSION = 3   # 由 2 改为 3

def _migrate_to_v3(conn):
    """v3：客户表加「已停用」标志（软删除），删除客户改为停用，成交流水一律保留。

    - 列名 已停用 INTEGER NOT NULL DEFAULT 0；ADD COLUMN 自带回填，已有的 14 位客户
      迁移后全部为「未停用」。
    - 幂等：先查 PRAGMA table_info 是否已有该列；再 UPDATE ... WHERE 已停用 IS NULL 兜底
      （NOT NULL 列本不该有 NULL，此句为防御性写法，重复执行皆无副作用）。
    - 绝不动 消费表 / 商品表：用户明确要求「卖掉的货不回补库存、流水永久保留」。
    - 只 ADD COLUMN、不 RENAME/DROP，保证老 exe 的显式列名 SELECT 完全不受影响。
    """
    cols = [r[1] for r in conn.execute("PRAGMA table_info(客户表)").fetchall()]
    if '已停用' not in cols:
        conn.execute("ALTER TABLE 客户表 ADD COLUMN 已停用 INTEGER NOT NULL DEFAULT 0")
    conn.execute("UPDATE 客户表 SET 已停用 = 0 WHERE 已停用 IS NULL")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_客户表_停用 ON 客户表(已停用)")
```

`ensure_schema()` 追加一段（沿用既有「每档迁移各自一个事务」的模式）：

```python
        if version < 3:
            try:
                conn.execute("BEGIN IMMEDIATE")
                _migrate_to_v3(conn)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        # 末尾原有的 PRAGMA user_version = SCHEMA_VERSION（现在=3）不变
```

### 2.3 「先备份后迁移」

- 现有启动顺序**已经是「先备份后迁移」**：`main_classic.py::startup_database()` 先 `db.backup_database()`（WAL checkpoint + 复制到 `backups/`，保留最近 10 份）再 `db.ensure_schema()`；新界面与经典版两条入口都走它。
- 本设计**沿用**该顺序，不把备份塞进 `ensure_schema()`（避免重复备份、职责混乱）。
- **防御性增强（可选项，P2）**：在 `ensure_schema()` 顶部、`version < SCHEMA_VERSION` 为真时补一次 `backup_database()`，作为「万一有人绕过 startup 直接调 ensure_schema」的兜底。默认不加。

### 2.4 迁移正确性判据

- 迁移后 `user_version == 3`；`客户表` 含 `已停用`，且 `SELECT COUNT(*) FROM 客户表 WHERE 已停用 != 0` == `0`（14 位全正常）。
- **报表逐分不变**：迁移前后 `营业额 56223.50 / 成本 34422.50 / 毛利 21801.00` 完全一致；逐客户 `累计消费` 一致（见 §6 断言）。
- 连跑三次 `ensure_schema()` 数据零变化（幂等）。

---

## 3. 数据访问层（`database.py`）逐函数设计

> 总口径：**停用客户的流水在一切报表/统计/导出中照旧计入，数字一个不变**；只有「客户列表」这一处会按需隐藏停用客户。

### 3.1 `get_all_customers(include_disabled=True) -> DataFrame` 【签名变更】

```python
def get_all_customers(include_disabled=True):
    sql = "SELECT id, 昵称, 性别, 出生时间, 备注, 已停用 FROM 客户表"
    if not include_disabled:
        sql += " WHERE COALESCE(已停用, 0) = 0"
    sql += " ORDER BY id"
    ...
```

- **默认 `True`（不隐藏）—— Q2 决定采纳**：保证既有调用方字节级不变 —— 经典版客户列表、经典版/新界面订单下拉、`export_to_excel` 的「客户表」sheet、以及 `test_hygiene` 的 `经典版客户行数==raw_customers()` 断言全部不变。
- 新增 `已停用` 列：`_helpers.raw_customers()`、经典版 `update_table`、smoke 均按**中文列名**取值且用**硬编码列清单**渲染，多一列无害。
- `include_disabled=False` 供「新界面下单下拉」使用（见 §4.1.2）。
- **经典版影响**：默认值不变 ⇒ 经典版行为零变化（包括：历史流水里已停用客户的昵称在经典版流水页仍能正常显示）。

### 3.2 `set_customer_disabled(cid, disabled=True)` + `disable_customer(cid)` / `enable_customer(cid)` 【新增】

```python
def set_customer_disabled(cid, disabled=True):
    """停用 / 恢复客户。只置位，绝不触碰 消费表（流水永久保留）。找不到客户抛 ValueError。"""
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE 客户表 SET 已停用=?, 修改时间=datetime('now','localtime') WHERE id=?",
            (1 if disabled else 0, str(cid)))
        if cur.rowcount == 0:
            raise ValueError(f'客户不存在: {cid}')
        conn.commit()
    finally:
        conn.close()

def disable_customer(cid):  return set_customer_disabled(cid, True)
def enable_customer(cid):   return set_customer_disabled(cid, False)
```

- 停用/恢复**幂等**（重复置同一值不报错，仅更新时间戳）。
- **绝不回补库存、绝不删流水**（正是用户强调的两点）。

### 3.3 `delete_customer(id)` 【语义变更：真删护栏】—— 采纳

```python
def delete_customer(id):
    """真删客户——仅当该客户**没有任何成交流水**时才允许，否则抛可读 ValueError。

    历史上还有流水的客户禁止真删，提示改用「停用」。这样即使经典版仍在调用本函数，
    也绝不可能静默销毁历史流水（从根上杜绝误删）。
    """
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cnt = conn.execute("SELECT COUNT(*) FROM 消费表 WHERE id=?", (str(id),)).fetchone()[0]
        if cnt > 0:
            conn.rollback()
            raise ValueError(
                f'该客户有 {cnt} 条成交流水，不能删除（历史记录永久保留）。请改用「停用客户」。')
        conn.execute("DELETE FROM 客户表 WHERE id=?", (str(id),))
        conn.commit()
    except ValueError:
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
```

**评估**：安全、改动小、向后一致（无流水的客户仍可删，与旧行为一致），且是**双保险**——即便经典版不改造，也再不可能销毁流水。**采纳该方案。**

### 3.4 报表/统计函数是否计入停用客户？→ **照旧计入，一律不改口径**

| 函数 | 改动 | 说明 |
|------|------|------|
| `get_profit_view()` | **不改** | 仍 `FROM 客户表 c LEFT JOIN 消费表 o`，含全部客户 ⇒ 金额逐分不变 |
| `get_customer_order_summary()` | **不改** | 同上 |
| `get_rfm_data()` | **不改** | 同上 |
| `get_monthly_summary()` | **不改** | 只读 `消费表`，与客户状态无关 |
| `get_customer_stats(months=None)` | **仅加列** | 见 3.5，客户集合不变、数字不变 |
| `get_orders_detail(...)` | **仅加列** | 见 3.6，流水集合不变、金额不变 |
| `export_to_excel(filepath)` | **不改** | 6 个 sheet 口径全部不变（客户表 sheet 因 `get_all_customers` 默认含停用，行数也不变）—— **Q4 决定：导出不排除停用客户**（导出=记录留底，全量落盘更安全） |

### 3.5 `get_customer_stats(months=None)` 【加列，客户集合不变】

在 SELECT 里追加 `COALESCE(c.已停用, 0) AS 已停用`，并把 `c.已停用` 加入 `GROUP BY`（数值上无影响，只是让列合法）。

```sql
SELECT c.id AS 客户ID, c.昵称 AS 昵称, c.性别 AS 性别, c.备注 AS 备注,
       COALESCE(c.已停用, 0) AS 已停用,
       COUNT(o.序号) AS 单数,
       COALESCE(SUM(o.消费商品个数*COALESCE(o.成交单价,p.价格,0)),0) AS 累计消费,
       MAX(o.消费时间) AS 最近成交日期,
       CAST(JULIANDAY('now','localtime')-JULIANDAY(MAX(o.消费时间)) AS INTEGER) AS 距今天数
FROM 客户表 c {join_cond} LEFT JOIN 商品表 p ON o.消费商品编号=p.消费商品编号
GROUP BY c.id, c.昵称, c.性别, c.备注, c.已停用
ORDER BY 累计消费 DESC, c.id ASC
```

- **仍然返回全部客户（含停用）** ⇒ `占比` 分母不变、逐客户金额不变。隐藏只发生在 UI 层（§4.1）。

### 3.6 `get_orders_detail(...)` 【加列，流水集合不变】

在 SELECT 里追加 `COALESCE(c.已停用, 0) AS 客户已停用`（其余 WHERE / 金额公式一字不动）。

- 停用客户的流水**照旧返回**（余额、月度、分析口径全不变），仅多一列标记，供流水页挂「已停用」小标签。

### 3.7 是否把停用客户的流水从某些列表里剔除？→ **不**

- 唯一「隐藏」点是**客户列表**（§4.1），且是 UI 视图层、默认视图行为，不涉及任何金额口径。

### 3.8 概览「核心客户」数据源（补充点 A）【`data_api.core_customer()` 加一个键】

- `data_api.core_customer()` 取 `customer_stats(0)` 的第一名（累计消费最高，含停用），**原样保留**；仅在返回字典里**追加** `'已停用': int(top['已停用'])`，供概览页渲染标记、供测试断言。
- 数字（`amount` / `share` / `orders` / `days`）**一律不变**——`74.7%` 是诚实的，换人反而会让卡片与占比对不上。

---

## 4. 两套界面的交互设计

### 4.1 新界面 `ui_v2/`

#### 4.1.1 客户页 `ui_v2/pages/customers.py`

- **删除按钮 → 停用按钮**：
  - `self.disable_btn`：文案 **「停用」**，`objectName='btn_disable_customer'`，`class='btn_outline'`（**Q5：中性 outline，不要 danger 红** —— 停用是可恢复动作，红色会让人以为不可逆）。
  - 新增 `self.enable_btn`：文案 **「恢复」**，`objectName='btn_enable_customer'`，`class='btn_primary'`；**仅当选中客户为「已停用」才可见**。
  - `self.detail.add_actions([self.edit_btn, self.disable_btn, self.enable_btn])`。
- **停用交互**：确认框 `确认停用` → 「停用后该客户从列表消失，但其 N 条成交流水全部保留，可在「已停用」里恢复。确定停用 [X] 吗？」→ `db.disable_customer(cid)` → `refresh()` → `notify('成功','客户已停用，流水已保留')`。
- **恢复交互**：在「已停用」视图选中客户 → 点「恢复」→ `db.enable_customer(cid)` → `refresh()` → `notify('成功','客户已恢复')`。
- **看不到的客户如何找回**：客户页 chips 追加 **`('disabled', f"已停用 {n}")`**（`objectName='chip_customers_disabled'`）。
  - 默认视图（全部/核心/活跃/沉睡/从没成交）**不含停用客户**；点「已停用」只列停用客户，选中后详情出现「恢复」按钮。
  - **Q6：`n==0` 时也始终显示「已停用 0」，不隐藏**（位置稳定、本身就是信息）。
  - 与现有 product chips 同构，测试可用 `findChild('chip_customers_disabled').click()` 驱动。
- **详情面板** `ui_v2/components/detail_panel.py::render_customer`：
  - `self._detail = dict(row)` 自动带上新键 `已停用`（测试主断言点）。
  - 当 `已停用==1`：标题行加 `TagLabel('已停用', 'cold')`（复用现有灰系标签，零 QSS 改动；如需精确测试可加 objectName `tag_customer_disabled`）。
- **可编程 API**（§6）：`disable_customer(cid=None)`、`enable_customer(cid=None)`、`set_show_disabled(flag)`、`show_disabled()`、`disabled_ids()`；**移除**页面里的 `delete_customer()`（**Q9：不再提供任何「真删」入口**，只留停用/恢复）。
- `refresh()` 里 chip 计数：`全部`=「未停用」数，`已停用`=停用数（两者之和=总客户数）。

#### 4.1.2 流水页 `ui_v2/pages/orders.py`

- 客户列：昵称照旧显示，当 `客户已停用==1` 时在昵称后追加 `TagLabel('已停用','cold')`。
- 不新增筛选、不改金额列。
- **Q3：下单下拉排除停用客户**：`_order_fields()` 与 `open_add_form()` 里 `db.get_all_customers()` → `db.get_all_customers(include_disabled=False)`（已停用的客户不该再记新账，搞错就恢复）。
  - 编辑既有流水时，若原客户已停用，编辑表单需**临时把该客户补进选项**并标注「已停用」，避免改单时丢失客户。

#### 4.1.3 概览页 `ui_v2/pages/overview.py`（补充点 A）★

- **核心客户卡片：照旧显示该客户、数字一个不变，只补「已停用」标记**（Q7 决定）。
  - 实现：`core_customer()` 返回带 `'已停用'`；概览卡片在姓名旁渲染一个 `TagLabel('已停用','cold')`（`objectName='tag_core_disabled'`），仅当 `已停用==1` 时可见。
  - 理由：该客户流水照旧计入报表，`74.7%` 是诚实的；换人会让卡片与占比对不上。加标记，用户看到即知「这人我已停」。
- **同一人的「待办」文案**：`todo_items()[0]`（「核心客户 N 天未联系」）也指向同一客户 → 当核心客户已停用时，副标题补「（已停用）」后缀，避免提示去联系一位已停用客户。计数照旧。

#### 4.1.4 `ui_v2/state.py`

- `customer_filter` 增加取值 `'disabled'`（现有 `all|core|active|sleep|never` 追加一项）。
- 可选新增布尔 `show_disabled_customers=False`（供 `set_show_disabled` 用；若只靠 chips 可省）。

#### 4.1.5 全局搜索 / 时间范围 / 待办跳转

- **全局搜索**：在当前客户页视图内匹配（默认视图不含停用客户；停在「已停用」chip 时只在停用客户里搜）。流水页照旧（停用客户流水可被搜到，含「已停用」标记）。
- **时间范围**：不变。
- **待办跳转**（核心/沉睡）用 `core`/`sleep` chip，均属「未停用」视图 ⇒ 不会跳到停用客户；概览 KPI/图表、分析页占比&复购仍按全量（含停用）口径 ⇒ 数字不变。
- **已知跨页差值**见 §4.3。

### 4.2 经典版 `pages/*.py`（不改代码）

- **点「🗑️删除」会发生什么**（不改代码的前提下）：
  - 客户**有流水** → 经典版先弹旧警告「删除客户将同时删除所有消费记录…确定要继续吗？」→ 用户点「是」→ `db.delete_customer` 抛 `ValueError` → 被经典版 `except Exception as e: show_error(self,'删除失败',e)` 接住 → 弹出可读错误：**「该客户有 N 条成交流水，不能删除（历史记录永久保留）。请改用「停用客户」。」** ⇒ **流水一条不丢**。
  - 客户**无流水** → 真删成功（与旧行为一致，无副作用）。
- **Q8 = 不改经典版文案**，理由排序：①保住 `test_hygiene` 里「旧核心文件零改动」这条已生效的约束 ②护栏会弹可读错误、数据安全 ③经典版是备用入口。
- **对外表述务必准确（勿失真）**：经典版不是「按钮变成了停用」，而是 **「点删除会被拦住并提示改用停用」**。

### 4.3 跨页口径一致性说明（补充点 A 的排查结论）

统一原则：**「报表 = 全量账，照旧计入停用客户」；「客户列表 = 可操作的当前客户，默认隐藏停用」**。由此产生的**已知、有意为之**的差值如下（**均不改变任何金额口径**）：

| # | 位置 | 行为 | 是否为口径不一致 | 处理 |
|---|------|------|------------------|------|
| 1 | 概览「核心客户」卡 | 第一名可能是停用客户 | **否**（数字正确） | 照旧显示 + 「已停用」标记（补充点 A）★ |
| 2 | 概览待办「核心客户 N 天未联系」 | 指向同一人 | 否 | 副标题补「（已停用）」 |
| 3 | 概览待办「N 位客户超 300 天未成交」计数 | `customer_stats(0)`（含停用） | **存在跨页差值**：客户页 `sleep` chip 计数默认**不含**停用 | 接受差值：**报表计数含停用、列表筛选不含**；建议客户页 chips 区标注「另有 K 位已停用」，或接受并记录 |
| 4 | 概览 KPI `customers` / `active30` / `dormant` | 含停用（照旧） | 概念差值（同 3） | 同上（数字不变是硬要求） |
| 5 | 分析页「客户消费占比」前 8 名横条 | 可能含停用客户，无标记 | 否（数字正确） | 建议可选补灰标「已停用」（P2，非必须） |
| 6 | 分析页「复购次数分布」 | 含停用客户（照旧） | 否 | 不改 |
| 7 | 全局搜索（在概览/分析页输入 → 自动跳客户页） | 跳转后默认隐藏停用客户，搜索命中停用客户时不显示 | **存在**（命中被默认视图隐藏） | 记录；若需覆盖，可在客户页提供「含停用」开关/提示（可选） |
| 8 | 流水页 `N / M 条` 副标题、客户/货品详情 | 含停用（照旧） | 否 | 不改 |

> **结论**：真正需要「告知测试与用户」的只有 **#3/#4（概览计数含停用 vs 客户页列表不含停用的差值）** 与 **#7（搜索命中被默认视图隐藏）**；其余是「数字正确、仅需视觉标记」。全部**不改金额口径**。

---

## 5. 影响面清单（哪些要改 / 哪些绝不能改）

### 5.1 必须改（新增/修改）

| 文件 | 改动摘要 |
|------|----------|
| `database.py` | `SCHEMA_VERSION=3`；`_migrate_to_v3`；`ensure_schema` 加 v3 档；`get_all_customers(include_disabled)`；新增 `set_customer_disabled/disable_customer/enable_customer`；`delete_customer` 加护栏；`get_customer_stats`/`get_orders_detail` 各加一列 |
| `ui_v2/data_api.py` | `customer_stats` 透传 `已停用`；`customer_rows(...)`/`customer_chip_counts(...)` 加 `show_disabled`；新增 `disabled` 计数；`_EMPTY_CUSTOMER_COLS` 加 `已停用`；`core_customer()` 追加 `'已停用'`；`todo_items()[0]` 副标题补停用标记 |
| `ui_v2/state.py` | `customer_filter` 增加 `'disabled'`；（可选 `show_disabled_customers`） |
| `ui_v2/pages/customers.py` | 「删除」→「停用/恢复」；`已停用` chip；详情状态；chip 计数口径；`disable_customer/enable_customer/set_show_disabled` API；移除页面 `delete_customer` |
| `ui_v2/pages/orders.py` | 客户列加「已停用」标签；下单下拉改 `include_disabled=False` |
| `ui_v2/pages/overview.py` | 核心客户卡加「已停用」标记（`tag_core_disabled`）；待办[0] 副标题补停用标记 |
| `ui_v2/components/detail_panel.py` | `render_customer` 渲染「已停用」标签（`已停用` 键本已随 `to_dict` 带入） |

### 5.2 绝不能改（有回归测试护着）

| 文件 | 原因 |
|------|------|
| `main_window.py, theme.py, pages/*.py, utils.py, image_store.py, widgets/side_panel.py` | `test_hygiene.py::test_old_interface_files_untouched` 断言 git 零改动 |
| `main.py / main_classic.py` | 无需改动（启动顺序已满足「先备份后迁移」） |
| `dist/**` | **只读**：本次设计不动 dist；但 `test_hygiene.py` 的 dist 断言**必须放宽**（见 §5.3 补充点 B） |

### 5.3 必须同步更新的测试（QA 侧）

见 §6.4（含 `test_hygiene.py` 的 dist 断言放宽）。

---

## 6. 可测试性契约（交付测试专家）

> 沿用既有风格：**页面 API 可编程驱动、objectName 精确定位、期望值由 `tests/_helpers` 独立重算**（不复用被测代码）。

### 6.1 数据层观测契约（`database`）

| 接口 | 断言点 |
|------|--------|
| `db.SCHEMA_VERSION` | `== 3` |
| `PRAGMA user_version` | 迁移后 `== 3`；`客户表` 含 `已停用`；`COUNT(*) WHERE 已停用!=0 == 0` |
| `db.get_all_customers()` | 仍返回 14 行（默认含停用）；含 `已停用` 列 |
| `db.get_all_customers(include_disabled=False)` | 排除 `已停用=1` 的行 |
| `db.disable_customer(cid)` | `已停用==1`；`消费表` 行数不变；`get_customer_order_count(cid)` 不变 |
| `db.enable_customer(cid)` | `已停用==0` |
| `db.delete_customer(cid_with_orders)` | **抛 `ValueError`**；客户仍在；流水条数不变 |
| `db.delete_customer(cid_without_orders)` | 不抛；该客户行消失 |

### 6.2 报表口径不变契约（**逐分断言**）

- `float(db.get_customer_stats()['累计消费'].sum()) == 56223.50`
- `get_profit_view()` 的 `总消费金额` 合计 `== 56223.50`、`总成本金额` 合计 `== 34422.50`、`盈利金额` 合计 `== 21801.00`
- **停用某位有流水的客户前后**，上述三个总和 + `get_monthly_summary()` + `get_customer_order_summary()` + `export_to_excel` 各 sheet 行数/金额**完全相等**。
- 迁移前（v2，旧算法）与迁移后（v3）逐客户 `累计消费` 逐分一致（扩展现有 `test_migration_preserves_report_numbers`）。

### 6.3 页面 API + objectName 契约

| 页面 API | 语义 |
|----------|------|
| `CustomerPage.disable_customer(cid=None) -> bool` | 停用（`confirm` 可注入）；成功后默认视图该行消失、流水不变 |
| `CustomerPage.enable_customer(cid=None) -> bool` | 恢复；成功后回到默认视图 |
| `CustomerPage.set_show_disabled(flag: bool)` | 让「全部/各筛」视图是否包含停用客户 |
| `CustomerPage.show_disabled() -> bool` | 读取该开关 |
| `CustomerPage.current_filter() -> str` | 可能返回 `'disabled'` |
| `CustomerPage.visible_ids() -> list[str]` | 仅当前可见客户 id（默认不含停用） |
| `CustomerPage.current_detail() -> dict` | 含新键 `已停用`（0/1） |
| `OverviewPage.core_customer() -> dict \| None` | **新增键 `'已停用'`**（0/1）；`amount/share/orders/days` 不变 —— 供断言「核心客户被停用后仍照旧显示、且已标记」 |

新增 objectName：

- `btn_disable_customer`（QPushButton「停用」）
- `btn_enable_customer`（QPushButton「恢复」）
- `chip_customers_disabled`（QPushButton「已停用 N」）
- `tag_core_disabled`（概览核心客户卡的「已停用」标签；仅停用时可见）
- 详情「已停用」标签：复用 `TagLabel('已停用','cold')`（可补 objectName `tag_customer_disabled`）

### 6.4 必须同步更新的既有测试（文件名 + 用例名 + 原因）

| 文件 | 用例 / 位置 | 为什么要改 |
|------|-------------|-----------|
| `tests/conftest.py` | `fresh_db` 夹具 | **最关键**：现只复制真实库(v2)后**未** `ensure_schema`，`win` 直接起 `MainWindowV2`。必须在 `DB_PATH` 指向副本后调用 `db.ensure_schema()`，否则新 UI 读 `已停用` 全批报 `no such column`。 |
| `tests/conftest.py` | `_real_db_guard` | 硬编码 `ver==2`；建议放宽为 `ver in (2,3)`，避免将来脆断。 |
| `tests/_helpers.py` | `raw_customers()` / `compute_customer_rows` / `customer_chip_counts` | 加 `已停用` 列；加 `show_disabled` 参数与 `disabled` 计数；供新用例独立重算。 |
| `tests/test_migration_compat.py` | `test_migration_preserves_report_numbers` | `ver == db.SCHEMA_VERSION == 2` → `== 3`；扩展为 v2→v3 保真（逐客户 `累计消费` 逐分一致）。 |
| `tests/test_migration_compat.py` | `test_old_exe_logic_early_return_on_v2` | 「老 exe 兼容」改为对 **v3 库**验证（`version>=2` 早退 + 显式列 SELECT 不受新增列影响）。 |
| `tests/test_crud.py` | `test_delete_cascade_behavior` | 语义变更：删有流水客户**不再**级联删流水 → 改为「抛错 + 流水保留」；另立软删除用例（`disable/enable` 保流水）。 |
| `tests/test_crud.py` | `test_customer_create_read_update_delete` | 第 97 行删无流水客户仍真删 → **仍应通过**（护栏只拦有流水的），保留即可；若断言口径需微调则同步。 |
| `tests/test_ui_interactions.py` | `test_customer_add_edit_delete_buttons` | 客户页「删除按钮」→「停用按钮」：点停用后 **`raw_customers()` 数量不变**、该客户从 `visible_ids()` 消失、「已停用」chip 计数 +1。 |
| `smoke_test_v2.py` | B10（约 492 行） | `cpage.delete_customer(new_cid)`（该客户此时仍有 1 笔亏损单）→ 改为 `cpage.disable_customer(new_cid)` 并断言流水保留。 |
| `tests/test_hygiene.py` | `test_dist_untouched`（**补充点 B**） | 上一轮已按要求重打包并部署 `dist/`（新 exe 换成新界面、`_internal` 重建）⇒ `EXPECT_EXE_SIZE/SHA16/INTERNAL_FILES/DISTDB_SHA16` 全部过期。**断言改为「dist 存在且两个 exe 可启动」**：校验 `dist/客户管理工具.exe` 与 `dist/客户管理工具-经典版.exe`（及 `_internal/`）存在，并对两个 exe 各做一次无头启动探针（`QT_QPA_PLATFORM=offscreen`，短超时；未在超时内异常退出即视为「可启动」）。删除硬编码哈希/大小/db 版本常量。 |
| `tests/test_hygiene.py` | `test_old_interface_files_untouched` | **无需改**（前提：不动经典版代码）。 |
| `tests/test_hygiene.py` | `test_classic_five_pages_functional` | **无需改**（`get_all_customers` 默认含停用 ⇒ 经典版客户行数仍 == `raw_customers()` 行数）。 |

> 新增用例（建议）：`test_soft_delete`（disable/enable 保流水 + 报表不变）、`test_hard_delete_guard`（有流水拒删、无流水可删）、`test_core_customer_disabled_marker`（核心客户停用后 `core_customer()['已停用']==1` 且数字不变）、`test_orders_page_marks_disabled_customer`。

---

## 7. 任务列表（最终版，含依赖 + 完成判据）

| Task | 名称 | 源文件 | 依赖 | 优先级 | 完成判据 |
|------|------|--------|------|--------|----------|
| **T01** | 数据层：v3 迁移 + 停用/恢复 + 真删护栏 + 报表加列 | `database.py` | — | P0 | `SCHEMA_VERSION==3`；`_migrate_to_v3` 幂等（连跑 3 次不变）；14 客户迁移后全 `已停用=0`；`disable/enable/delete` 行为符合 §6.1；报表三总额仍 `56223.50/34422.50/21801.00` |
| **T02** | 数据 API/派生层：透传 `已停用` + `show_disabled` 过滤 + 核心客户带状态 | `ui_v2/data_api.py`, `ui_v2/state.py` | T01 | P0 | `customer_stats` 含 `已停用` 且客户集合/占比不变；`customer_rows`/`customer_chip_counts` 新增 `show_disabled` 与 `disabled` 计数；`core_customer()` 带 `'已停用'`；`todo_items()[0]` 停用标记；`state.customer_filter` 支持 `'disabled'` |
| **T03** | 新界面：客户页停用/恢复+chip、流水页标记+下拉排除、概览核心客户标记 | `ui_v2/pages/customers.py`, `ui_v2/pages/orders.py`, `ui_v2/pages/overview.py`, `ui_v2/components/detail_panel.py` | T02 | P0 | 三处按钮/chip/标记按 §6.3 生效；停用后默认视图消失、可经「已停用」chip 找回并恢复；流水页显示「已停用」标签；下单下拉不含停用客户；核心客户被停用时卡片显示 `tag_core_disabled` 且数字不变 |
| **T04** | 测试契约与回归：迁移 v3 + 软删 + conftest/smoke/**test_hygiene dist 放宽** | `tests/conftest.py`, `tests/_helpers.py`, `tests/test_migration_compat.py`, `tests/test_crud.py`, `tests/test_ui_interactions.py`, `tests/test_hygiene.py`, `smoke_test_v2.py` | T01（可与 T02/T03 并行） | P0 | `pytest` 全绿；`test_hygiene` 改用「dist 存在且两个 exe 可启动」；新增 v2→v3 保真&幂等、软删保流水、真删护栏、核心客户停用标记、旧 exe 兼容(v3 库) |
| **T05** | 端到端验证：无头跑通 + 报表逐分不变 + 经典版回归 | 无源码改动（跑验证） | T03, T04 | P0 | `QT_QPA_PLATFORM=offscreen` 下新界面/经典版均能起；`smoke_test.py`/`smoke_test_v2.py` 通过；`test_hygiene.py`（旧文件零改动 + dist 可启动）通过 |

> 任务数 **5**（硬上限内）。T01 是唯一被多方依赖的「根任务」；T02→T03 线性；T04 尽量与 T02/T03 并行。
> **⚠️ 必须写进 T04**：`test_hygiene.py::test_dist_untouched` 改为「dist 存在且两个 exe 可启动」，否则工程师照旧断言会红。

---

## 8. 风险与向后兼容性论证

### 8.1 老 exe 读同一个（新 v3）库仍能起来 ✔

- 老 exe 内置 `SCHEMA_VERSION = 2`，其 `ensure_schema` 为 `if user_version >= 2: return` 早退 ⇒ 遇 `user_version=3` 直接 return，**不做任何 DDL**。
- 老 exe 的 SELECT 全是**显式列名**（不含 `已停用`）⇒ 多一列不报错、不误读。
- 本迁移**只 ADD COLUMN、不 RENAME/DROP**，3 个既有索引原样保留 ⇒ 老 exe 读写完全不受影响。
- 验证方式：`test_old_exe_logic_early_return_on_v3`（镜像现有 `..._on_v2`）：先把库升到 v3，再模拟老 exe 早退与「不含新列的显式列 SELECT」，断言三表均能正常返回。

### 8.2 新 exe 读旧 v2 库 ✔

- `ensure_schema` 见 `version(2) < 3` ⇒ 走 `_migrate_to_v3` 加列；数值不变。

### 8.3 测试环境盲区（**最高风险点**）

- `tests/conftest.py::fresh_db` 复制真实库（v2）后**不跑 `ensure_schema`**，`win` 夹具直接 `MainWindowV2()`。若不在副本上补 `ensure_schema()`，新 UI 的 `SELECT ... 已停用` 会在**所有用例**里报 `no such column`。⇒ T04 必须先在 `fresh_db` 里补 `db.ensure_schema()`（先于 T02/T03 的 UI 用例跑绿）。
- `_real_db_guard` 硬编码 `ver==2`：真实库在测试里不被迁移，仍为 2，断言现阶段成立；建议放宽为 `ver in (2,3)` 防脆。

### 8.4 语义/口径风险

- **流水永不销毁**：真删护栏 + 停用不碰 `消费表` + 不做库存回补 ⇒ 满足用户两条硬要求。
- **报表口径不变**：所有金额函数不改口径；隐藏只发生在客户列表视图 ⇒ 数字逐分一致。
- **跨页口径差值（有意为之，见 §4.3）**：概览计数（含停用）与客户页筛选计数（默认不含停用）在存在停用客户时会出现差值；搜索命中停用客户时默认视图不显示。**金额口径一律不受影响**；建议在客户页 chips 区给出「另有 K 位已停用」提示以消除困惑（可选）。
- **误删窗口关闭**：新界面不再有「真删」入口；经典版真删被护栏拦住（有流水时抛错）。
- **残留风险（已知、可接受）**：经典版删除「无流水客户」仍会真删；经典版确认文案与最终提示不一致。均不影响历史流水安全。

---

## 9. 决策记录（Q1–Q9 + 补充点 A/B，均已定稿）

| 项 | 决定 |
|----|------|
| **Q1** 审计列 | **不加** `停用时间`，保持最小变更 |
| **Q2** `get_all_customers` 默认 | **`include_disabled=True`**（不隐藏）→ 经典版/导出零风险 |
| **Q3** 下单下拉 | **排除停用客户**（`include_disabled=False`，改单时临时补入原客户） |
| **Q4** 导出「客户表」sheet | **不排除**（导出=记录留底，全量落盘） |
| **Q5** 停用按钮样式 | **`outline`**（中性）；恢复按钮 `primary` |
| **Q6** 已停用 chip 为 0 | **始终显示「已停用 0」**，不隐藏 |
| **Q7** 核心客户被停用 | **照旧显示、数字不变 + 加「已停用」标记**（补充点 A） |
| **Q8** 经典版文案 | **不改**；对外表述为「点删除被拦住并提示改用停用」 |
| **Q9** 新界面真删入口 | **移除**，只留「停用/恢复」 |
| **补充点 A** | 概览核心客户卡照旧显示+标记；`core_customer()` 返回 `'已停用'`；排查出的其它口径点见 §4.3 |
| **补充点 B** | `test_hygiene.py` 的 dist 断言改为「dist 存在且两个 exe 可启动」，删除硬编码哈希/大小/db 版本常量（写进 T04） |

---

## 附录 A：文件清单（本次相关）

```
database.py                       # 改：迁移 v3 + 停用/恢复 + 真删护栏 + 报表加列
ui_v2/
  data_api.py                     # 改：透传 已停用 + show_disabled 过滤 + chips + core_customer 带状态
  state.py                        # 改：customer_filter 支持 'disabled'
  pages/customers.py              # 改：停用/恢复按钮 + 已停用 chip + 详情状态 + 页面 API
  pages/orders.py                 # 改：客户列「已停用」标签 + 下单下拉排除停用
  pages/overview.py               # 改：核心客户卡「已停用」标记 + 待办[0] 标记
  components/detail_panel.py      # 改：render_customer 渲染「已停用」标签
pages/customers.py                # 【不改】经典版（零改动硬约束）
dist/**                           # 【不改】只读；但 test_hygiene 的 dist 断言要放宽
tests/
  conftest.py                     # 改：fresh_db 补 ensure_schema；guard 放宽
  _helpers.py                     # 改：raw_customers 加列；recompute 加 show_disabled/disabled
  test_migration_compat.py        # 改：v2→v3 保真/幂等 + 老 exe 兼容(v3)
  test_crud.py                    # 改：级联删除 → 软删 + 真删护栏
  test_ui_interactions.py         # 改：删除按钮 → 停用按钮
  test_hygiene.py                 # 改：dist 断言 →「存在且两 exe 可启动」
smoke_test_v2.py                  # 改：B10 删除客户 → 停用客户
docs/incremental-design-soft-delete.md   # 本设计文档
```

## 附录 B：类图（Mermaid classDiagram）

```mermaid
classDiagram
    class 客户表行 {
        +str id
        +str 昵称
        +int 性别
        +str 出生时间
        +str 备注
        +int 已停用  %% 0=正常 1=已停用
    }

    class database {
        +int SCHEMA_VERSION = 3
        +ensure_schema()
        +_migrate_to_v3(conn)
        +get_connection()
        +get_all_customers(include_disabled=True) DataFrame
        +set_customer_disabled(cid, disabled=True)
        +disable_customer(cid)
        +enable_customer(cid)
        +delete_customer(id)  %% 有流水则抛 ValueError
        +get_customer_order_count(customer_id) int
        +get_customer_stats(months=None) DataFrame
        +get_orders_detail(...) DataFrame
        +get_profit_view() DataFrame
        +get_monthly_summary() DataFrame
        +get_rfm_data() DataFrame
        +get_customer_order_summary() DataFrame
        +export_to_excel(filepath) bool
    }

    class data_api {
        +customer_stats(months) DataFrame
        +customer_rows(stats_df, months, keyword, filter_key, show_disabled=False) DataFrame
        +customer_chip_counts(stats_df, months, show_disabled=False) dict
        +core_customer() dict  %% 含 '已停用'
        +todo_items() list
        +orders_detail(...) DataFrame
        +overview_kpis(...) dict
    }

    class AppState {
        +str search
        +int months
        +str customer_filter  %% all|core|active|sleep|never|disabled
        +bool show_disabled_customers
        +set_customer_filter(key)
    }

    class CustomerPage {
        +int PAGE_KEY
        +ChipBar chips
        +DetailPanel detail
        +QPushButton disable_btn
        +QPushButton enable_btn
        +refresh()
        +apply_filter(key)
        +select_customer(cid)
        +disable_customer(cid=None) bool
        +enable_customer(cid=None) bool
        +set_show_disabled(flag)
        +show_disabled() bool
        +visible_ids() list
        +current_detail() dict
        +current_filter() str
    }

    class OverviewPage {
        +core_customer() dict  %% 含 '已停用'，驱动 tag_core_disabled
        +todo_items() list
    }

    class DetailPanel {
        +render_customer(row, orders)
        +current() dict
    }

    database <.. data_api : 调用
    data_api <.. CustomerPage : 调用
    data_api <.. OverviewPage : 调用
    AppState <.. CustomerPage : 订阅
    CustomerPage *-- DetailPanel
    CustomerPage *-- chip_bar
```

## 附录 C：调用流程（Mermaid sequenceDiagram）

```mermaid
sequenceDiagram
    autonumber
    participant U as 用户
    participant CP as CustomerPage(新界面)
    participant OV as OverviewPage
    participant SP as SidePanel/Confirm
    participant DB as database
    participant SQL as SQLite(客户表/消费表)

    Note over U,SQL: 流程一：停用客户（流水保留）
    U->>CP: 选中客户 → 点「停用」(btn_disable_customer)
    CP->>SQL: get_customer_order_count(cid)
    SQL-->>CP: N 条流水
    CP->>SP: confirm("确认停用","停用后流水全部保留…")
    SP-->>CP: Yes
    CP->>DB: disable_customer(cid)
    DB->>SQL: UPDATE 客户表 SET 已停用=1 WHERE id=?
    Note right of SQL: 消费表/商品表 0 改动
    DB-->>CP: ok
    CP->>CP: refresh()（默认视图不再含该客户）
    CP-->>U: notify("客户已停用，流水已保留")

    Note over U,SQL: 流程二：从「已停用」找回并恢复
    U->>CP: 点 chip「已停用 N」(chip_customers_disabled)
    CP->>CP: apply_filter('disabled') → refresh
    U->>CP: 选中 → 点「恢复」(btn_enable_customer)
    CP->>DB: enable_customer(cid)
    DB->>SQL: UPDATE 客户表 SET 已停用=0 WHERE id=?
    CP->>CP: refresh()（回到默认视图）

    Note over U,SQL: 流程三：概览「核心客户」——被停用仍照旧显示 + 标记
    OV->>DB: get_customer_stats(0)
    DB-->>OV: 第一名(含 已停用)
    OV->>OV: core_customer() 返回 '已停用'=1
    OV-->>U: 卡片数字不变 + tag_core_disabled「已停用」

    Note over U,SQL: 流程四：真删护栏（经典版仍调用 delete_customer）
    U->>CP: （经典版）点「🗑️删除」→ Yes
    CP->>DB: delete_customer(cid)
    DB->>SQL: SELECT COUNT(*) FROM 消费表 WHERE id=?
    alt 有流水(N>0)
        DB-->>CP: raise ValueError("…请改用「停用客户」")
        CP-->>U: show_error(可读错误)  %% 流水一条不丢
    else 无流水
        DB->>SQL: DELETE FROM 客户表 WHERE id=?
    end

    Note over DB,SQL: 启动：main_classic.startup_database()
    DB->>DB: backup_database()（先备份）
    DB->>SQL: ensure_schema() → _migrate_to_v3（后迁移，幂等）
    SQL-->>DB: user_version=3，已停用列就位
```

## 附录 D：依赖包（无新增第三方依赖）

```
- PyQt6★6.11 : 桌面 GUI（版本不变）
- pandas★     : DataFrame（版本不变）
- matplotlib   : 图表（新界面复用 widgets/charts）
- openpyxl     : Excel 导出
- Pillow       : 图片（image_store）
# 本次不新增任何依赖；不升 PyQt / pandas 版本（test_hygiene 依赖审计会拦新增 import）
```

## 附录 E：共享知识（给工程师）

```
- 金额口径唯一：小计 = 数量 × COALESCE(成交单价, 现价)；成本小计 = 数量 × COALESCE(成交成本, 现成本)
  （与 get_profit_view 逐字对齐；停用客户流水照旧计入，绝不改口径）
- 停用 = 客户表「已停用」置 1；绝不触碰 消费表 / 商品表；绝不回补库存
- 真删护栏：delete_customer 仅客户「零流水」才真删，否则 raise ValueError（可读中文）
- 迁移：先 backup_database() 后 ensure_schema()（startup_database 已实现）；迁移幂等、只 ADD COLUMN
- 老 exe（SCHEMA_VERSION=2）遇 v3 库早退；其显式列名 SELECT 不受新增列影响 ⇒ 向后兼容
- 测试盲区：fresh_db 副本必须补 ensure_schema()，否则新 UI 的「已停用」查询无列可用
- 跨页口径：报表=全量账（含停用）；客户列表=可操作当前客户（默认隐藏停用）。金额口径永不受影响
- dist 已重打包：test_hygiene 的 dist 断言改为「dist 存在且两个 exe 可启动」，勿再断言哈希/大小
- 无头运行：QT_QPA_PLATFORM=offscreen + QT_QPA_FONTDIR="C:\Windows\Fonts"（缺字体目录会渲染成方框）
```

## 附录 F：任务依赖图（Mermaid）

```mermaid
graph TD
    T01[T01 数据层 v3迁移+停用/恢复+真删护栏]
    T02[T02 data_api/state 透传+过滤+核心客户状态]
    T03[T03 新界面 客户页/流水页/概览 标记与交互]
    T04[T04 测试契约与回归更新 含 test_hygiene dist 放宽]
    T05[T05 端到端验证]
    T01 --> T02 --> T03
    T01 --> T04
    T03 --> T05
    T04 --> T05
```

---

### 交付说明

- 本文档为**唯一落盘产物**：`docs/incremental-design-soft-delete.md`（遵守主理人「只动这一个文件」约束；两个 Mermaid 图**内嵌**于附录 B/C）。
- **未改动任何源码、未碰 dist/、未 commit。**
