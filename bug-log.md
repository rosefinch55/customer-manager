# Bug 修复日志

## 待修复

## 已修复
- [x] bug-002: 改商品价格会 retroactively 改写全部历史营业额/利润报表 | 文件: database.py | 严重程度: 高
  - 原因：消费表不存成交价，报表用当前商品价现算
  - 修复：消费表加"成交单价/成交成本"快照列（user_version v0→v1 自动迁移），历史用当前价回填保证升级前后数字一致；统计查询全部改按快照计算
- [x] bug-003: 删除商品不检查消费记录，外键 CASCADE 静默删光流水 | 文件: pages/products.py | 严重程度: 高
  - 修复：删除前查关联消费记录数，强警告"将级联删除 N 条流水且不可恢复"，确认才删（对齐删客户交互）
- [x] bug-004: 消费记录页搜索占位符写"搜索客户ID或昵称"，实际按昵称搜不到 | 文件: pages/orders.py
  - 修复：filter_data 用 customer_cache 反映射，昵称命中其全部消费记录
- [x] bug-005: 新增/编辑消费记录用 split(' - ') 解析组合框，昵称含 " - " 即取错编号 | 文件: widgets/side_panel.py, pages/orders.py
  - 修复：组合框选项支持 userData 存编号，取值用 currentData()，弃用文本切分
- [x] bug-006: 数量可为 0（0 元空单）；空昵称/空商品名可入库 | 文件: pages/orders.py, customers.py, products.py
  - 修复：数量下限 1 + 上限联动当前库存；空名称校验拦截；校验失败侧边栏保持打开不丢输入
- [x] opt-007: 库存联动上线：下单扣减（不足阻止）、删单回补、编辑差额/换商品调整，与订单写操作同事务 | 文件: database.py
  - 注意：历史消费记录不追溯扣减，启用后需手动盘点一次库存
- [x] opt-008: 稳定性：五个页面数据加载与编号生成全部纳入 try；统一 show_error 弹窗 + logs/error.log；main.py 全局 excepthook；启动自动备份 backups/（保留 10 份，先备份再迁移）| 文件: utils.py, main.py, pages/*
- [x] opt-009: Excel 导入：读"客户表/商品表"两个 sheet，重复编号跳过并报告计数；导航栏加"导入Excel"按钮 | 文件: database.py, main_window.py
  - ~~[已移除] 2026-09-10 按用户要求删除整个导入功能（太复杂）：删除 database.py 的 import_from_excel/_cell/_to_float/_to_int、main_window.py 的导入按钮与 import_data，保留导出 | 文件: database.py, main_window.py
- [x] opt-010: 消费表 id/消费商品编号/消费时间 加索引；编辑消费记录支持改挂其他客户（序号全表唯一）| 文件: database.py
- [x] opt-011: 打包改文件夹模式（onedir）+ 精简依赖 | 文件: 客户管理工具.spec, README.md
  - 背景：单文件 106MB，每次启动解压 200+MB 到临时目录，冷启动约 8 秒
  - 改动：spec 改 EXE(exclude_binaries=True)+COLLECT；excludes 增补 botocore/boto3/s3fs、aiohttp/twisted/trio/httpx、sqlalchemy/fsspec/xlsxwriter、ipywidgets/ipykernel/jupyter_*、pygments/rich、pytest、pydantic 等；二进制过滤删 opengl32sw.dll(20.6MB)/Qt6Pdf/translations
  - 保留：pandas/matplotlib/numpy/PyQt6/openpyxl（导出 Excel 必需）、PIL（matplotlib 依赖）
  - 部署：就地部署到 dist 根（exe + _internal），保持程序路径不变，快捷方式与数据库无需改动
  - 实测：热启动 8.5s → 2.2–2.8s；文件夹占盘 139MB（onedir 不再压缩，比单文件略大；本机未装 UPX 故压缩未生效）
  - 回退：dist/客户管理工具.onefile.bak.exe 改名回覆盖即可
- [x] opt-001: 盈利排行图把所有客户（含 0 利润）全画上、无数值标签、空数据白屏 | 文件: pages/profit_view.py → widgets/charts.py
  - 修复：只画盈利≠0 的客户，限 Top 10（超出显示提示），柱端加金额标签，空数据显示"暂无盈利数据"
- [x] opt-002: 月度趋势图月份不连续但等距排列（2025-09 直接跳 2026-01），趋势误导；数据点无标签 | 文件: widgets/charts.py
  - 修复：按连续月份轴补齐缺失月份（补 0），数据点加金额标签，金额轴统一千分位/万简写，图例移到右上防遮挡
- [x] opt-003: RFM 饼图 8 个长中文标签互相重叠、小扇区百分比叠字、显示 0% 标签 | 文件: widgets/charts.py
  - 修复：改环形图 + 右侧图例（含分类人数），中心显示客户总数，<4% 扇区不显示百分比
- [x] opt-004: RFM 柱状图"N人"标签超出坐标范围被裁切；X 轴出现 0.5 人小数刻度 | 文件: widgets/charts.py
  - 修复：xlim 上限扩展 15%，X 轴强制整数刻度
- [x] opt-005: RFM 明细表 head(5) 是数据库任意顺序，展示的前 5 名无意义 | 文件: pages/profit_view.py
  - 修复：分类后按消费金额降序再取前 5
- [x] opt-006: 统计概览页只有卡片和表格、没有任何图表 | 文件: pages/stats.py
  - 修复：新增"月度营业额 & 利润"趋势图和"商品销售额 Top 5"条形图
- [x] 重构: 图表代码从页面抽出，统一收敛到 widgets/charts.py（样式/颜色/金额格式化/空状态一处维护）
- [x] bug-001: 打包 exe 运行后，新增客户/商品/消费记录退出即丢失 | 文件: database.py | 严重程度: 高
  - 修复 commit: （见 database.py 修改）
  - 原因：PyInstaller 打包后 __file__ 指向临时 _MEI 目录，数据库写到临时目录里，退出即被清空
  - 修复：freezen 时 DB_PATH 指向 exe 同级目录，首次运行从捆绑库复制种子数据
