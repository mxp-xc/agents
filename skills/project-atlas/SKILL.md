---
name: project-atlas
description: Map an unfamiliar codebase's business flows, architecture, data schema, and gotchas into a layered Markdown dossier and self-contained visual HTML guide.
disable-model-invocation: true
---

# Project Atlas

帮初次接手的开发者读懂一个代码仓：只读分析业务流程、技术架构、调用链、表与业务的关系，按业务层级写成 Markdown 档案，再由新开上下文的呈现子 Agent 生成离线 HTML。

## 边界与护栏

| 维度          | 约定                                                                                                                                   |
| ------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| 输入          | 目标代码仓；可选：仓库外文档、用户本轮明确授权的只读运行期工具，或离线 DDL、日志摘要                                                   |
| 输出          | `<target-repo>/docs/atlas/sources/`（Markdown 事实档案）、`<target-repo>/docs/atlas/*.html`（离线 HTML 展示文档）与对话交付摘要        |
| 写入范围      | 只写 `<target-repo>/docs/atlas/`，不改动其他文件，不执行 `git add` 或 `commit`                                                         |
| 安全边界      | **连接远端主机或数据库前先取得用户本轮明确授权；不读取 `.env` 或凭据文件来自行建连；不将凭据和未脱敏的个人或业务敏感数据写入档案**     |
| HTML 访问规则 | 查历史基线或做增量更新时只读 `sources/` 下的 Markdown；HTML 文件只用 `grep`、`wc`、`tail` 等轻量命令检查结构与链接，不把全文读入上下文 |

## 阶段 0：本地盘点与本轮确认

1. 定位已有基线：
   - 整项目模式查 `<target-repo>/docs/atlas/sources/index.md`；
   - 指定特性模式查该特性主文档（`sources/<feature-slug>/index.md`，不存在时取该特性唯一的流程 `.md`）；
   - 若 `sources/` 已有部分特性目录但无顶层 `index.md`，整项目模式按首次测绘建立顶层 `index.md`，并复用已有特性目录。
2. 本地只读盘点：
   - 扫描顶层目录、启动入口，读取仓库已有引导文档（如 `AGENTS.md`、`AGENTS.local.md`、`README.md`、`PRODUCT.md`、`GLOSSARY.md`、`docs/` 索引）。
   - 盘点当前会话已声明的全部 MCP 服务器（含需要先加载 schema 才能调用的延迟工具）和本地清单命令，只调用读取本地配置的列表类命令，不连库、不登机。
3. 最多 1 次合并确认（所有需确认事项收拢在本步，后续不再追问）：
   - 若用户首轮已明示仅看代码，直接跳过运行期探索，进入 Step 1。
   - 若已有基线且记录了 `evidence_sources`，把其中条目作为默认方案放进本轮确认（列出 `env`、`method`、`target`），获用户确认后才连接；`env` 指向生产环境的入口每轮必须单独确认。若基线存在但缺少 `evidence_sources`，按首次测绘处理。
   - 若无基线且盘点发现候选主机或数据库连接，列出具体候选清单请求只读授权，并顺带确认是否有仓库外文档、多子服务聚焦范围。
   - 若未发现任何候选入口，简洁询问一次是否有仓库外文档或可授权的测试、线上只读入口，留空或回复仅看代码即刻开始。
   - 盘点结果不等于授权。用户只说“你先自己查”且未明示授权时，本轮按未授权处理（仅看代码），且不写入 `evidence_sources: []`，避免下轮锁死。

## 执行流程

### 1. 构建全景骨架与目录规划（Layer 1）

- 记录当前 Git commit（非 Git 仓记 `no-git`），读取 [references/perspectives.md](references/perspectives.md)。获授权访问运行期环境时，同步读取 [references/evidence-sources.md](references/evidence-sources.md)。
- 基于仓库文档、顶层目录、路由与服务注册表和 Git 热点，梳理全局技术栈、运行入口与业务层级目录，写入 `<target-repo>/docs/atlas/sources/index.md`（含本轮确认的无敏 `evidence_sources`；指定特性模式跳过顶层全景，直接锁定该特性目录）。
- 作用域与增量范围：
  - 指定特性：只展开该特性目录。
  - 整项目且特性总数 `≤ 4`：全部展开。
  - 整项目且特性总数 `> 4`：在 `index.md` 写入完整分层目录，按“近 90 天提交次数 + 入口路由数”自动展开前 3 个核心特性，其余列入待展开清单且不建空目录。
  - 增量刷新：用 `git diff --name-only <git_commit>..HEAD` 圈定受影响的特性，只重跑这些特性；覆盖前用 `git diff` 检查档案是否有人工修改，有则保留并在交付摘要中注明。
- 运行期集中预取：默认子 Agent 没有运行期查询工具。主 Agent 获授权后在本步集中拉取核心表行数、关键状态分布、代表性日志表与运行拓扑，将摘要写入共享上下文供 Layer 2 复用。
- 完成标准：`sources/index.md` 已写入目录规划与本轮待展开清单（指定特性模式已锁定目标目录）。

### 2. 按特性纵向扇出并落盘 Markdown（Layer 2 & Layer 3）

- 为每个待展开特性独立派发 1 个子 Agent，执行按平台能力自动降级：
  - 优先派发可写文件的子 Agent，直接落盘各自特性目录的 `.md`；
  - 平台仅支持只读子 Agent 时，子 Agent 返回 Markdown 正文，由主 Agent 落盘；
  - 平台不支持子 Agent 时，主线程逐个特性执行。
- 委派简报必含：
  1. 本技能目录绝对路径及 `references/perspectives.md`、`sources/index.md` 路径；
  2. 目标特性边界与写入范围（只写本特性目录，不改顶层 `index.md` 和其他特性目录）；
  3. 本轮已知的共享运行期快照（若有）与脱敏、无凭据要求；
  4. 返回格式：落盘文件清单、共享表、跨特性耦合、高危雷区、待主 Agent 补查的 SQL 或日志疑点，以及是否需要 Layer 3 拆分的建议。
- Layer 3 条件拆分：若某个特性跨多个子系统或包含 `≥ 4` 条复杂独立业务流，由 Layer 2 子 Agent 在摘要中提出拆分清单，主 Agent 按单条流程或子模块再派发子任务各自落盘，最后汇总该特性 `index.md`。
- 浅层目录扫描可交轻量模型，跨端业务流、调用链与避坑分析由高推理能力模型承担或由主 Agent 复核；并行批次全部返回后再继续。
- 完成标准：待展开目录的 Markdown 均已落盘，能力、外部集成与流程节点均带状态标注与 `relative/path:line` 锚点，无凭据、无未脱敏的个人或业务敏感数据。

### 3. 跨模块核对与全景收口

- 主 Agent 读取各特性返回的精简摘要，消解跨特性口径冲突、共享表读写冲突与隐蔽耦合。
- 若摘要包含待补查的运行期 SQL 或日志疑点，主 Agent 统一只读核验后，将核实结论回写对应特性文档与顶层 `index.md`。
- 定稿 `<target-repo>/docs/atlas/sources/index.md`。
- 完成标准：`index.md` 中每个已展开项都链接到存在的文件，未展开项只出现在目录表。

### 4. 新开上下文生成离线 HTML

- 读取 [references/presentation.md](references/presentation.md)，按其中分页规则确定输出页面列表，先把视觉 Token、页面清单和各页 `#id` 锚点写入 `sources/index.md` frontmatter 的 `presentation:` 字段。
- 为每个目标页面派发新开上下文的呈现子 Agent（不支持子 Agent 时由主线程承接），要求只读 `references/presentation.md` 与对应目录的 Markdown 档案，按 `presentation:` 契约输出单文件离线 HTML 到 `<target-repo>/docs/atlas/`。
- 若页面清单相对上次有增删，按最新契约重新生成全部页面，保持侧栏导航一致。
- 按 [references/presentation.md](references/presentation.md) 的检查命令校验文件完整、相对 `href` 与 `#id` 锚点有效；失败时按其中修复路径定位修补或重写该页。
- 完成标准：全部目标 HTML 校验通过，且 `git status --porcelain -- . ':!docs/atlas'` 输出为空。

### 5. 交付摘要

- 输出项目或特性一句话定位、覆盖进度（已展开目录与待展开清单）、Top 3 至 5 个高危雷区或文档偏差、保留的人工修改清单（若有），以及 Markdown 档案与 HTML 的绝对路径。
- 提醒产物未纳入 Git 暂存，下次调用可基于 `sources/` 增量刷新。

## 异常与降级

- 静态分析盲区（反射、动态路由、外部闭源）：对应节点标 `unconfirmed` 并注明原因。
- 运行期工具不可达或权限受限：记录受限范围，回退到静态代码与本地 Git 热点，不越权绕过。
- 目标仓不可写或不希望落盘工作区：将 Markdown 与 HTML 输出至系统临时目录，并在交付摘要中注明本次不支持增量。
