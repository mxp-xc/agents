# 认知视角、目录结构与 Markdown 档案规范

Layer 1–3 与特性子 Agent 执行摸排和落盘时读取本文件。

## 1. 状态枚举与事实纪律

状态仅用于标注能力、外部集成和流程节点（不用于雷区条目）：

- `verified`：代码或运行期已核实。
- `legacy`：历史残留或已被新路径取代的入口。
- `draft`：仅文档、配置或模型定义存在，业务代码未落地。
- `unconfirmed`：反射、动态路由或外部闭源导致的静态盲区，需注明原因。

事实纪律：

- 关键代码节点、表定义和雷区附相对仓库根的 `relative/path:line` 锚点；无对应源码的 `draft`、`unconfirmed` 项注明原因。
- 不将密码、Token、明文连接串，以及未脱敏的手机号、姓名、证件号等个人或业务敏感数据写入档案。
- 单条超复杂流程横跨多端与多服务时，可在该链路内部按“业务与边界 / 代码调用链 / 数据与雷区”分块排查后再汇总到同一份流程 `.md`。

## 2. 目录结构、命名与 Frontmatter 规范

目录即层级，只为已展开项创建目录，未展开项只写在顶层 `sources/index.md` 目录表中：

- 文件名用业务语义 slug（如 `order-checkout.md`、`refund-settlement.md`），H1 写流程名，步骤用自然序号 `1.`、`2.` 与代码调用链对应。
- 中小项目（单层模块划分）：`sources/<feature-slug>/<flow-slug>.md`。
- 大项目（多业务域分组）：`sources/<domain-slug>/<feature-slug>/<flow-slug>.md`。
- 特性目录下有多份流程文件且存在跨流程共享术语、拓扑、共享表或辅助流程时，创建该特性的 `index.md`；单流程特性省略特性 `index.md`。

```text
<target-repo>/docs/atlas/sources/
├── index.md                 # 整项目全景、evidence_sources、presentation 契约与业务层级目录
├── <feature-a>/             # 多流程特性（大项目可上挂 <domain>/）
│   ├── index.md             # 跨流程共享术语、拓扑、共享表与辅助流程
│   ├── <flow-a>.md
│   └── <flow-b>.md
└── <feature-b>/             # 单流程特性
    └── <flow>.md
```

### Frontmatter 字段定义

所有时间使用上海时区（`Asia/Shanghai`），格式 `YYYY-MM-DD HH:MM`。

1. 顶层 `sources/index.md`：

```yaml
---
project: <项目名>
scope: project
tagline: <一句话业务与系统定位>
scanned_at: YYYY-MM-DD HH:MM
git_commit: <7位commit 或 no-git>
stack: [<主要技术栈>]
external_docs: [<外部对照文档名，无则 []>]
evidence_sources: [] # 字段定义见 references/evidence-sources.md
presentation: {} # Step 4 写入，字段定义见 references/presentation.md
---
```

2. 特性级 `<feature-slug>/index.md`：

```yaml
---
project: <项目名>
scope: feature
feature: <feature-slug>
title: <特性中文名>
group: <所属业务域或模块分组名>
summary: <一句话业务职责>
status: verified # verified | legacy | draft | unconfirmed
entry_anchor: <主要入口 relative/path:line>
scanned_at: YYYY-MM-DD HH:MM
git_commit: <7位commit 或 no-git>
evidence_sources: inherit # 整项目模式固定写 inherit（指顶层 sources/index.md）；单特性独立调用时写实际列表
---
```

3. 单流程 `<flow-slug>.md`：

```yaml
---
feature: <feature-slug>
flow: <flow-slug>
title: <流程中文名>
summary: <一句话端到端闭环>
status: verified # verified | legacy | draft | unconfirmed
---
```

无特性 `index.md` 且为单特性独立调用时，在本文件补充 `project`、`scanned_at`、`git_commit`、`evidence_sources`。

### 章节骨架

- 顶层 `sources/index.md`：
  1. `## 1. 系统定位与外部边界`（一页纸画像与全局外部接口台账）
  2. `## 2. 业务层级目录`（区分已展开目录链接与待展开模块摘要）
  3. `## 3. 工程目录与运行入口`（浅层模块职责树与启动入口）
  4. `## 4. 全局共享表与数据底座`（逻辑关联键、共用表隔离条件、读写域归属）
  5. `## 5. 项目级高危避坑清单`（跨特性风险）
  6. `## 6. 上手速查`（核心入口与 2 至 4 条高频命令）
- 特性 `<feature-slug>/index.md`：特性定位与外部接口、核心术语与跨系统 ID 映射、核心流程索引（链接各 `<flow>.md`）、辅助与后台流程、特性级局部拓扑、共享表架构与跨流程避坑、上手速查。
- 单流程 `<flow-slug>.md`：
  1. `## 1. 核心业务流程`（纯业务语言，自然序号 `1.`..`N.`，不混类名或 SQL）
  2. `## 2. 代码级技术流程`（与上方步骤 `1.`..`N.` 严格对应，附 `relative/path:line`、并发幂等边界与读写表）
  3. `## 3. 涉及表架构与业务关联`（ER 逻辑关联、隔离条件与步骤映射）
  4. `## 4. 关键技术细节与避坑清单`（若无特性 `index.md`，在此补齐术语、辅助流程与上手速查）

## 3. 认知视角与落点映射

| 视角                    | 负责层级                             | 落盘位置                                              | 关注重点                                                                                                                  |
| ----------------------- | ------------------------------------ | ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| 1. 一页纸画像与外部边界 | Layer 1（全局）/ Layer 2（特性）     | 顶层 `index.md` §1 / 特性 `index.md`                  | 业务定位、外部推拉交互（同步/异步、鉴权）、4 态外部接口台账                                                               |
| 2. 核心术语与跨系统 ID  | Layer 2                              | 特性 `index.md`（或单流程 `flow.md`）                 | 易混淆业务概念、跨系统标识映射（物理外键还是代码匹配）                                                                    |
| 3. 核心业务流程         | Layer 2 / Layer 3                    | `<flow>.md` §1                                        | 触发源、业务决策与分支、产出、下游消费方及乱序降级边界                                                                    |
| 4. 辅助与后台流程       | Layer 2                              | 特性 `index.md`（复杂链路可独立拆 `.md`）             | 定时任务、外部同步、异步补偿、管理台链路；跳过纯 CRUD、健康检查、常规登录与单表导出                                       |
| 5. 技术架构与运行拓扑   | Layer 1（全局）/ Layer 2（局部）     | 顶层 `index.md` §3 / 特性 `index.md`                  | 顶层只写一次全局技术栈、目录树与启动入口；特性只写本特性专有进程、队列、缓存、LLM 拓扑及活跃与残留路径区分                |
| 6. 代码级技术流程       | Layer 2 / Layer 3                    | `<flow>.md` §2                                        | 与视角 3 步骤 `1..N` 对应，展开入口到落库调用链与锚点，标注并发、乱序合并、幂等、锁、重试与降级                           |
| 7. 表架构与业务关联     | Layer 1（共享表）/ Layer 2（特性表） | 顶层 `index.md` §4 / 特性 `index.md` & `<flow>.md` §3 | 省略审计列，聚焦逻辑 ER（`entity`/`mapping`/`sync`/`log`）、隐式关联键、读写归属与共用表隔离条件、表与步骤的产生/消费映射 |
| 8. 技术细节与避坑清单   | Layer 1（跨特性）/ Layer 2（局部）   | 顶层 `index.md` §5 / 特性 `index.md` & `<flow>.md` §4 | 见下方 4 项门槛                                                                                                           |
| 附属：上手速查          | Layer 1（全局）/ Layer 2（局部）     | 顶层 `index.md` §6 / 特性 `index.md`                  | 2 至 4 条高频启动或测试命令与核心入口                                                                                     |

### 避坑清单门槛

每条避坑记录至少满足以下一项：

1. 隐蔽耦合：共享底层函数、共用表写入边界、旧接口复用新表等改 A 伤 B 的回归点。
2. 运行时机制：乱序合并、幂等与锁序、并发初始化、后台扫描器、模型或缓存预热、超时重试与降级。
3. 核心黑盒：LLM Prompt 策略、规则引擎与打分逻辑、直接改变业务口径的配置开关。
4. 现实偏差：仓库存在但运行期未启用的残留代码、外部文档与真实代码的冲突、绕过网关的直连端口。

## 4. 跨项目类型裁剪

不适用的视角直接省略：

| 项目类型                         | 裁剪规则                                                                                                         |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| 后端服务 / 系统集成              | 使用完整视角，重点展开外部推拉边界、乱序与幂等、隐式关联与共用表隔离                                             |
| 前后端全栈 / 纯前端              | 在视角 5、6 补入页面路由、核心组件树、状态管理流与前后端接口契约；纯前端无 DB 时省略视角 7 或改为状态 Store 结构 |
| 无数据库项目（CLI / SDK / 网关） | 将视角 7 改为“核心数据结构与配置 Schema”，记录配置文件、内存状态或协议对象与业务步骤的映射；无持久化结构时省略   |
| AI / 数据流水线                  | 在视角 6 强化 Pipeline 阶段编排、Prompt 与模型调用链及输入输出契约；在视角 8 突出模型预热、退化与提取规则陷阱    |
