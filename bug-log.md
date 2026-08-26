# Bug 修复日志

## 待修复

## 已修复
- [x] bug-001: 打包 exe 运行后，新增客户/商品/消费记录退出即丢失 | 文件: database.py | 严重程度: 高
  - 修复 commit: （见 database.py 修改）
  - 原因：PyInstaller 打包后 __file__ 指向临时 _MEI 目录，数据库写到临时目录里，退出即被清空
  - 修复：freezen 时 DB_PATH 指向 exe 同级目录，首次运行从捆绑库复制种子数据
