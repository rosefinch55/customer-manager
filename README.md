# 客户管理工具

基于 PyQt6 + SQLite 的桌面客户关系管理（CRM）应用，提供客户、商品、消费记录的增删改查，以及盈利分析和数据导出功能。

## 项目结构

```
客户管理工具/
├── main.py                # 程序入口（精简，只负责启动）
├── main_window.py         # MainWindow：主窗口，导航与页面切换
├── database.py            # 数据库访问层（CRUD + 统计查询）
├── image_store.py         # 货品图片压缩与磁盘读写（图片不进库）
├── utils.py               # 通用工具（字符串、行号、数值排序单元格）
├── theme.py               # 界面主题（页面配色、全局样式表）
├── widgets/               # 可复用界面组件
│   ├── combo.py           #   LimitedCombo：限制下拉可见行数
│   ├── dialogs.py         #   TableDialog：通用表格弹窗
│   ├── image_dialog.py    #   ImageDialog：货品图片管理弹窗（v2 新增）
│   ├── banner.py          #   PageBanner：页面顶部横幅
│   ├── side_panel.py      #   SidePanel：右侧详情/图表面板
│   ├── charts.py          #   matplotlib 图表绘制（盈利/趋势/销售/RFM，全页面共用）
│   └── cards.py           #   make_data_card：数据卡片容器
├── pages/                 # 五个功能页面
│   ├── stats.py           #   StatsPage：统计概览
│   ├── customers.py       #   CustomerPage：客户管理
│   ├── products.py        #   ProductPage：商品管理
│   ├── orders.py          #   OrderPage：消费记录
│   └── profit_view.py     #   CreateViewPage：盈利视图（含 RFM 分析）
├── customer.db            # SQLite 数据库文件（运行时数据）
├── app_icon.ico           # 应用图标
├── 客户管理工具.spec       # PyInstaller 打包配置
├── build/                 # PyInstaller 构建中间产物
├── dist/                  # PyInstaller 打包输出（客户管理工具.exe）
└── README.md
```

## 技术栈

| 组件 | 技术 |
|------|------|
| GUI 框架 | PyQt6 |
| 数据库 | SQLite3（customer.db） |
| 图表/可视化 | matplotlib（内嵌到 PyQt6） |
| 数据处理 | pandas |
| 打包 | PyInstaller（单文件模式，无控制台窗口） |

## 数据库设计

数据库文件：`customer.db`，包含三张表，均使用中文字段名。

### 客户表
| 字段 | 类型 | 说明 |
|------|------|------|
| id | TEXT PK | 客户编号（6位零填充，如 000001） |
| 昵称 | TEXT | 客户昵称 |
| 性别 | INTEGER | 性别（0=未知/女, 1=男） |
| 出生时间 | TEXT | 出生日期 |
| 备注 | TEXT | 备注信息 |
| 创建时间 | TEXT | 记录创建时间（自动） |
| 修改时间 | TEXT | 记录修改时间（自动） |

### 商品表
| 字段 | 类型 | 说明 |
|------|------|------|
| 消费商品编号 | TEXT PK | 商品编号（6位零填充） |
| 商品名 | TEXT | 商品名称 |
| 价格 | REAL | 售价 |
| 成本每件 | REAL | 单件成本 |
| 库存 | INTEGER | 库存数量 |
| 置办时间 | TEXT | 采购日期 |
| 备注 | TEXT | 备注信息 |
| 玉种 | TEXT | 料种（籽料/山流水/山料/青玉/青黄口/金丝玉，v2 新增） |
| 产地 | TEXT | 产地（若羌/和田/且末，v2 新增） |
| 克重 | REAL | 克重，单位克（v2 新增） |
| 图片 | TEXT | 图片文件名列表，逗号分隔，第一个为主图，如 `1.jpg,2.jpg`（v2 新增，**只存文件名不存图片数据**） |
| 创建时间 | TEXT | 记录创建时间（自动） |
| 修改时间 | TEXT | 记录修改时间（自动） |

### 消费表
| 字段 | 类型 | 说明 |
|------|------|------|
| id | TEXT | 客户编号（FK → 客户表.id，级联删除） |
| 消费商品编号 | TEXT | 商品编号（FK → 商品表.消费商品编号，级联删除） |
| 消费商品个数 | INTEGER | 购买数量 |
| 备注 | TEXT | 备注信息 |
| 序号 | TEXT | 消费记录序号（复合主键，6位零填充） |
| 消费时间 | TEXT | 消费日期 |
| 成交单价 | REAL | 下单时的商品售价快照（v1 新增，改价不影响历史报表） |
| 成交成本 | REAL | 下单时的单件成本快照（v1 新增） |
| 创建时间 | TEXT | 记录创建时间（自动） |

**复合主键**：(id, 序号)

**索引**：消费表 id / 消费商品编号 / 消费时间（v1 新增；v2 清理了历史上重复的 `idx_消费_id`、`idx_消费_product`）

### 货品图片（v2 新增）

图片**不进数据库**，数据库只在 `商品表.图片` 里存文件名列表。文件按商品编号分目录保存：

```
data/images/<商品编号>/1.jpg        # 主图（长边 1600px，约 200–400KB）
data/images/<商品编号>/thumb_1.jpg  # 缩略图（长边 320px，约 20–40KB）
```

- 添加图片时自动压缩：先用 Pillow 纠正手机照片 EXIF 方向，再等比缩到长边上限，转 RGB 存 JPEG
- 商品列表的缩略图**按需加载**：只读视口内的行，滚动时补齐，并用内存缓存避免重复读盘
- `data/images/` 目录与 `customer.db`、`backups/` 同一套路径逻辑（打包版在 exe 同级目录）
- **备份策略**：启动时的 10 份滚动备份只含 `customer.db`，**不含图片**（避免占盘翻倍）。图片目录请自行备份 `data/images/`

## 应用功能

程序启动后显示顶部导航栏，共 5 个页面：

| 页面 | 类名 | 功能 |
|------|------|------|
| 统计概览 | `StatsPage` | 客户数量、商品数量、总营业额、总利润等关键指标卡片；月度营业额/利润趋势图表 |
| 客户管理 | `CustomerPage` | 客户列表增删改查，支持搜索筛选 |
| 商品管理 | `ProductPage` | 商品列表增删改查，支持搜索筛选 |
| 消费记录 | `OrderPage` | 消费记录增删改查，关联客户与商品 |
| 盈利视图 | `CreateViewPage` | 客户盈利分析、商品销售统计、RFM 客户分类分析，含利润图表 |

右侧有 `SidePanel` 侧边面板，用于显示详情或图表。顶部导航栏右侧有「导入 Excel」「导出 Excel」按钮：导入读取文件中的「客户表」「商品表」两个工作表，编号重复的跳过并统计；导出把全部数据写入 `.xlsx`。

**启动时自动备份 + 迁移**：程序每次启动先把 `customer.db` 复制到 `backups/`（保留最近 10 份），再检查表结构版本（`PRAGMA user_version`）并自动迁移。老版本数据首次打开时会自动加列、回填历史成交价快照，升级前后报表数字完全一致。

**库存联动**：新增消费记录自动扣减库存（不足会阻止并提示剩余件数）；删除记录自动回补；编辑记录按差额调整、换商品则旧商品回补新商品扣减。注意：此功能上线前的历史消费记录不追溯扣减，**启用后请先在商品管理页手动盘点一次库存**。

## 核心类

```
main.py
└── main()                # 程序入口：QApplication + 全局调色板

main_window.py
└── MainWindow            # 主窗口，管理导航和页面切换

pages/
├── stats.py              # StatsPage：统计概览页
├── customers.py          # CustomerPage：客户管理页
├── products.py           # ProductPage：商品管理页
├── orders.py             # OrderPage：消费记录页
└── profit_view.py        # CreateViewPage：盈利视图页（含 RFM 客户分析）

widgets/
├── side_panel.py         # SidePanel：右侧详情/图表面板（含日期日历选择器）
├── combo.py              # LimitedCombo：自定义下拉框（限制最多显示15项+滚动条）
├── banner.py             # PageBanner：页面顶部横幅组件
├── dialogs.py            # TableDialog：通用表格弹窗（用于图表展示）
└── cards.py              # make_data_card：数据卡片容器

utils.py
├── safe_str()            # 安全字符串转换
├── setup_row_numbers()   # 表格行号自动编号
├── make_number_item()    # 创建可排序的数值表格单元格
├── make_int_item()       # 创建可排序的整数表格单元格
├── log_error()           # 追加写 logs/error.log
└── show_error()          # 统一错误处理（写日志 + 弹窗）

theme.py
├── PAGE_COLORS           # 各页面配色
├── STYLESHEET            # 全局样式表
└── DIALOG_STYLE          # 弹窗样式表

database.py
├── get_connection()          # 获取 SQLite 连接（启用 WAL + 外键）
├── backup_database()         # 启动自动备份到 backups/（保留最近 10 份）
├── ensure_schema()           # 表结构版本迁移（PRAGMA user_version，幂等）
├── get_all_customers()       # 查询全部客户（返回 DataFrame）
├── get_all_products()        # 查询全部商品
├── get_all_orders()          # 查询全部消费记录（含成交价/成本快照）
├── add/update/delete_*()     # 三张表的增删改（订单写操作含库存联动，单事务）
├── get_profit_view()         # 客户盈利分析视图（按成交价快照计算）
├── get_product_sales_summary() # 商品销售统计
├── get_customer_order_summary() # 客户消费统计
├── get_customer_order_count() # 查询客户关联消费记录数量
├── get_product_order_count() # 查询商品关联消费记录数量
├── get_monthly_summary()     # 月度营业额/利润汇总
├── get_rfm_data()            # RFM 客户分析数据（R=最近消费天数, F=消费次数, M=消费金额）
├── get_next_id()             # 生成下一个编号（6位零填充）
├── get_next_seq()            # 生成下一个消费序号
└── export_to_excel()         # 导出全部数据到 Excel
```

## 运行方式

### 直接运行
```bash
cd 客户管理工具
python main.py
```

### 依赖
```
PyQt6
pandas
matplotlib
openpyxl        # Excel 导出所需
```

### 打包为 exe
```bash
pyinstaller --noconfirm 客户管理工具.spec
```
输出位于 `dist/客户管理工具/`（**文件夹模式 onedir**，无控制台窗口）：主程序 `客户管理工具.exe` + `_internal/` 依赖目录。

**部署方式（就地部署，保持路径不变）**：把 `dist/客户管理工具/客户管理工具.exe` 和 `dist/客户管理工具/_internal/` 直接放到 `dist/` 根目录，即 `dist/客户管理工具.exe` + `dist/_internal/`。这样程序路径与旧的单文件版一致，桌面快捷方式无需修改，数据库 `dist/customer.db` 也原地不动。

> 为什么用文件夹模式：单文件（onefile）每次启动都要把 200+MB 内容解压到临时目录，冷启动约 8 秒；文件夹模式免解压，启动约 2–3 秒。代价是**拷到别的电脑要连 `_internal/` 一起拷**，不能只拿 exe。
>
> 注意：`dist/` 下 `客户管理工具.onefile.bak.exe` 是改造前的单文件版备份，出问题可改名回 `客户管理工具.exe` 回退。

## 开发备注

- GUI 代码已按职责拆分：页面在 `pages/`，可复用组件在 `widgets/`，主窗口在 `main_window.py`，入口在 `main.py`
- `database.py` 使用 pandas DataFrame 作为数据传输格式，查询函数均返回 DataFrame
- 表格单元格通过 `UserRole` 存储原始数值，覆盖了 `__lt__` 方法实现数值排序
- 消费记录页通过 `UserRole` 存储序号和商品编号，解决排序/筛选后选中行错位的问题
- 商品页通过 `UserRole` 存储原始价格数值，避免千分位格式导致 `float()` 转换失败
- `database.py` 所有操作均使用 `try/finally` 确保连接关闭，ID 生成使用 `BEGIN IMMEDIATE` 事务锁
- 日期选择器使用 `QDateEdit` + `calendarPopup=True` + 复选框控制"未设置"状态
- 下拉框使用自定义 `LimitedCombo` 类，最多显示15项，超出有滚动条
- 图表使用 matplotlib 内嵌到 PyQt6 的 `FigureCanvas`，中文字体配置为 SimHei/Microsoft YaHei
- SQLite 开启了 WAL 模式和外键约束
- 删除客户/商品时都会显示关联消费记录数量，需二次确认（删商品会级联删除流水并改变历史报表）
- 消费表存成交价/成本快照，改商品价不再改写历史营业额和利润；历史数据用当前价回填，升级瞬间报表数字不变
- 订单写操作（增/改/删）与库存扣减/回补在同一事务，库存不足抛 ValueError 由 UI 展示
- RFM 客户分析基于中位数分档，阈值动态计算并展示；8类客户含特征描述和运营建议
- 错误统一走 `utils.show_error`：弹窗 + 追加写 `logs/error.log`（打包版在 exe 同级目录）；`main.py` 有全局 excepthook 兜底
- 打包时需排除 torch/tensorflow/sklearn 等无用 ML 库，否则 exe 过大启动慢

## 踩坑记录

### QCalendarWidget 蓝色背景 / 红色周末文字

**现象：** 日历弹窗的星期表头（周一到周日）背景是蓝色，周六周日文字是红色。

**原因：** Fusion 风格的默认 palette 给 `Highlight` 设为 `#0078d4`（Windows 蓝色），`AlternateBase` 设为 `#001a68`（深蓝）。QCalendarWidget 内部的 QHeaderView 用 `Highlight` 作为表头背景色。周末文字默认用红色（`#ff0000`）。

**关键点：** `cal.setPalette(p)` 只改日历自身的 palette，不会递归传播到子组件（QHeaderView 等）。必须对日历的所有子组件递归调用 `setPalette` 才能生效。

**解决：**
```python
# 1. 递归设置所有子组件的 palette
def _fix_palette(widget):
    p = widget.palette()
    p.setColor(QPalette.ColorRole.Base, QColor('#ffffff'))
    p.setColor(QPalette.ColorRole.Window, QColor('#f7f7f5'))
    p.setColor(QPalette.ColorRole.Button, QColor('#ffffff'))
    p.setColor(QPalette.ColorRole.Highlight, QColor('#e8e6e2'))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor('#2d2d2b'))
    p.setColor(QPalette.ColorRole.Text, QColor('#2d2d2b'))
    p.setColor(QPalette.ColorRole.ButtonText, QColor('#2d2d2b'))
    p.setColor(QPalette.ColorRole.WindowText, QColor('#787671'))
    p.setColor(QPalette.ColorRole.AlternateBase, QColor('#f7f7f5'))
    widget.setPalette(p)
    for child in widget.findChildren(QWidget):
        _fix_palette(child)
_fix_palette(cal)

# 2. 去掉周末红色标记
normal_fmt = cal.weekdayTextFormat(Qt.DayOfWeek.Monday)
cal.setWeekdayTextFormat(Qt.DayOfWeek.Saturday, normal_fmt)
cal.setWeekdayTextFormat(Qt.DayOfWeek.Sunday, normal_fmt)
```

**注意：** `QCalendarWidget` 的 `calendarWidget()` 在弹窗打开前返回 `None`，需在 `QDateEdit` 创建后、用户交互前调用。

### QComboBox 下拉框限制显示数量

**现象：** 下拉框选项多时弹出窗口超出屏幕，无法滚动。

**原因：** PyQt6 的 Fusion 风格下 `setMaxVisibleItems()` 不生效，弹出窗口会显示全部选项。

**解决：** 自定义 `LimitedCombo` 类，重写 `showPopup()`，手动设置视图和弹出容器高度：
```python
class LimitedCombo(QComboBox):
    MAX_VISIBLE = 15
    def showPopup(self):
        row_h = self.view().sizeHintForRow(0) or 24
        n = min(self.MAX_VISIBLE, self.count()) if self.count() > 0 else 1
        h = row_h * n
        self.view().setFixedHeight(h)
        popup = self.view().parentWidget()
        if popup:
            popup.setFixedHeight(h + popup.frameWidth() * 2)
        super().showPopup()
```

**关键点：** 弹出容器是 `view.parentWidget()`（一个 QFrame），必须同时调整它的高度，否则会出现大片空白。
