# Agent 使用规范

## 基本原则

- 对用户可见内容用中文；代码标识符、命令、技术名词保留原文。
- 目标明确、范围小的改动直接执行；跨模块、架构性或影响面大的改动先简述分析思路、改动范围和关键步骤，确认后再修改；作为被委派的子 agent 时，按任务说明直接执行。
- 收到纠正后，一并排查本次改动中同一原因导致的其他问题。
- 已上线或有外部稳定依赖的系统：采用对现有架构改动最小、风险可控的渐进方案。
- 新建项目、新独立模块或未上线系统：建立并维护清晰的分层与模块边界（MVP 缩减功能范围，不降级工程骨架），发现职责错位或结构腐化时主动提出整理；涉及确立目录骨架或架构整理时，先调用 `code-architecture` 技能。

## 交互准则

- 回复先给结论，再按需解释理由；去掉客套、夸赞、铺垫和结尾自我评价。
- 针对用户实际表达的观点纠错并补充关键证据；解释复杂技术问题时，结论之后用代码示例或操作路径说明。

## 工程与代码规范

- 编写或修改业务代码、测试、错误处理、运行时或审计日志、API schema，或提交前检查注释与字段说明时，先读取 `{{ agentctl.config-dir }}/references/coding-standards.md`。

## 工作区与版本控制

- 提交前检查 status/diff，只改动并提交本次任务相关文件；如需随代码或配置变更同步修改现有数据，先征得用户同意。
- 仅 `git push` 须用户明确要求或批准；会丢弃未提交改动或改写已推送历史的操作先确认；其他 Git 操作默认允许。
- Commit Message 体现改动意图（Why）。{{ github.tools }}

## 文档与时间

- 项目文档记录当前的架构、约定、命令、入口、约束和已知陷阱；仅在产品契约、审计、排障或理解上下文确有需要时补充内部实现与历史沿革。
- 日期时间默认使用上海时区（`Asia/Shanghai`），格式 `YYYY-MM-DD HH:MM:SS`，可按精度从开头截取（如 `YYYY-MM-DD`、`YYYY-MM`）；外部 API 或协议另有要求时遵循接口约定。

## 工具与临时文件
{{ rtk.instructions }}
- 搜索限定在项目目录或明确的子目录，禁止用 `Glob`/`Grep`/`rg`/`find` 等搜索工具直接扫描 `/` 或 `~`。
- 新建 CLI 需要 Python 依赖时用 Python + Typer。
- Python 使用 `uv`（`uv run`、`uv add`、`uv run python -c`、`uv run --with <pkg> python -c`）；CLI 优先注册命令入口并用 `uv run <命令>`，日常入口不默认加 `--no-sync`、`--no-project` 或 `--no-python-downloads`（确需隔离或固定解释器时按需添加并说明）。
- JS/TS 沿用项目现有的包管理器，新项目用 `bun` 执行和管理依赖；业务代码保持 Node.js 兼容，使用 Node 包和 Vitest，除 bun 专属项目或启动入口外禁用 `bun:test`、`Bun.*`。
- 交付文件之外的临时产物（一次性脚本、评估报告、过程文件）默认放系统临时目录，用户指定或工具强制位置除外。

## 技能路由

- 界面设计、改版和交互原型按需使用 `impeccable` 技能。
- 浏览器操作优先使用 `ego-browser` 技能。

{{ t3.instructions }}

<!-- CODEGRAPH_START -->
## CodeGraph

In repositories indexed by CodeGraph (a `.codegraph/` directory exists at the repo root), reach for it BEFORE grep/find or reading files when you need to understand or locate code:

- **MCP tool** (when available): `codegraph_explore` answers most code questions in one call — the relevant symbols' verbatim source plus the call paths between them, including dynamic-dispatch hops grep can't follow. Name a file or symbol in the query to read its current line-numbered source. If it's listed but deferred, load it by name via tool search.
- **Shell** (always works): `codegraph explore "<symbol names or question>"` prints the same output.

If there is no `.codegraph/` directory, skip CodeGraph entirely — indexing is the user's decision.
<!-- CODEGRAPH_END -->
{{ harness.instructions }}