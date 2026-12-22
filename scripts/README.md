# 维护入口

- `check_upstream_kernel.py`：校验 `third_party/` 中的完整来源摘要及明确记录的补丁。
- `check_feature_alignment.py`：核对运行组件清单和默认发行选择。
- `check_operation_parity.py`：核对用户入口与 Agent 可调用操作的对应关系。
- `check_docs.py`：核对维护文档的本地引用。
- `diff_upstream_tools.py`：比较本项目与上游的模型可调用工具。
- `upstream_drift_report.sh`：汇总落后提交数、工具差和补丁记录，由每周的 Upstream drift 工作流运行。
- `migrate_legacy_workspace.py`：只读旧库，生成独立的新工作区。
- `message_wake_scenario.py`：真实 SQLite 的类型订阅、并发提交、回滚和重开。
- `scheduler_tools_scenario.py`：确定性模型对端上的原生调度集成验收。
- `ledger_runtime_scenario.py`：提交后进程退出、恢复与插件局部更新。
- `clean_workspace.py`：清理缓存，保留源码、环境和用户运行数据。
- `check-recall-panel.mjs`：核对召回卡片的交付形态分类（正文／索引行／已在上文／候选）与旧回执兼容；`--html <路径>` 另写出一张可用浏览器打开的独立页面。
- `build-web-plugins.mjs`：构建原生插件的工作台界面。
- `stage-web-assets.mjs`：将构建结果放入对应插件制品。

运行 `uv run --frozen --no-sync python -m scripts.clean_workspace` 清理派生缓存与打包产物。
会话、记忆、模型缓存、`.venv` 和 `node_modules` 不属于可自动删除的垃圾。
运行进程可能同时生成字节码缓存；清理器有限重试后将这些目录记入 `busy_paths`，继续处理其余产物，不停止服务。
`failures` 表示其他未能完成的删除；`bytes` 是清理前候选文件体积，不是并发运行中的精确空间回收量。
运行数据使用仓库外的工作区；历史评测结果由 Git 保留，当前结果统一进入
`docs/operations/evaluations/artifacts/<日期-主题>/`，报告放在上一级 `evaluations/`，不在根目录或 `eval/results/` 另留副本。

完整运行说明见[启动与日常使用](../docs/handbook/start.md)；真实模型验证入口和实验条件见[评测说明](../eval/README.md)。

`check-recall-panel.mjs` 覆盖 eslint 与 tsc 都不检查的面板逻辑模块。断言字符串说明不了版面：

```sh
node scripts/check-recall-panel.mjs --html /local-disk/recall-panel.html
```

这条命令把同一张卡片连同面板真正的两份样式表写成一张独立页面（面板样式表 `@import` 了插件样式表，两者又都依赖宿主主题变量，少任何一份都会看到真实应用里不存在的塌陷版面）。用它在真实浏览器引擎里核对过：`summary` 的三列栅格把通道名与计数分列两端，计数按原文计且分子不超过总数，正文比索引行读起来更重，预览转义与截断号正常。

三个 `*_scenario.py` 是仍维护的源码验收入口，Scheduler 场景复用 `tests/` 夹具，需从完整 checkout 运行。
它们与 `eval/` 的真实模型实验分开；构建和清理命令不依赖这些测试夹具。
文档检查同时核对本地链接、页内锚点、图片和 Node 脚本入口，避免留下指向已退役程序的命令。
