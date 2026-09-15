# -*- coding: utf-8 -*-
"""ui_v2：新界面（v2）独立包。

与经典版（根目录的 main_window.py / theme.py / pages/）完全隔离、并存：
- 新界面**禁止** `import theme`（根 theme 属于经典版），一律 `from ui_v2 import theme`；
- `widgets/`、`database.py`、`utils.py`、`image_store.py` 作为共享基础设施两边复用。
"""
