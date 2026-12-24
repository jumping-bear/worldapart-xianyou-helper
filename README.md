# 仙友助手

《不问凡尘》本地只读存档辅助工具：解析游戏存档与配置，把当前角色的进度、可接任务、物品来源、玩法数据整理成网页，在内置 960×632 浮窗或浏览器中查看。

- **绿色只读、不坏档**：不注入游戏进程、不联网、不上传，只读取插件导出的存档副本。
- **动态派生**：模块维度从配置表与快照派生，游戏更新新增条目一般无需改代码。
- **双语界面**：中文 / English 可切换；配置表原文跟随游戏语言。

## 使用

1. 运行 `查进度.bat`（或 `功能设置.bat` 配置模块/存档角色）。
2. 首次启动按提示选择游戏目录与导出目录；页面会随存档自动刷新。
3. 模块较多时可用顶部分组目录切换。

## 开发

```bash
py -3.12 -m pytest app -q                         # 单元测试
py -3.12 xianyou_assistant.py --once --no-browser --out-dir tmp/preview
py -3.12 -m tools.packaging --check               # 模块契约与内置快照
py -3.12 tools/workspace.py check                 # 工作区与版本线
```

新增功能只新建 `app/modules/<key>/` 目录（`__init__.py` 声明 `KEY/LABEL/TABLES/SCHEMA`，可选 `build/scan/view/test`），不修改共享层；共享解析放 `app/game_data/`。细节见：

- `AGENTS.md`（不可协商的门禁）
- `docs/新对话入口.md`（当前状态与已查明结论速查，先读）
- `docs/并行开发约定.md`、`docs/页面体验规范.md`、`docs/数据来源与反编译.md`

## 目录

- `app/`：共享层（`tablekit`、`render`、`game_data`、`page`）与 `modules/` 各功能模块
- `tools/`：打包、发布、回归与检查脚本
- `docs/`：规范、口径备忘与历史交接
- `*_meta.json`：模块内置配置快照（随仓库入库）

## 许可

仅用于本地个人查询；禁止用于修改存档、绕过游戏机制或二次分发游戏资源。
