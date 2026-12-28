# 目标仓库 `docs/CODING_STANDARDS.md` 模板

落盘时替换 `<...>` 并删去不适用段落。保持高密度（目标 ≤80 行）：作为 Agent 的机器路由清单，只写模块归属、变更落点、硬禁令、双级验证命令与豁免项，不复述 Linter 细则。

````markdown
# CODING_STANDARDS

> 本仓库模块边界、数据归属、变更落点与机械验证入口。

## 1. 项目定位与模块归属

- 运行阶段：`<未上线早期 | 已上线>` | 拓扑：`<单应用 | 全栈单仓 | Monorepo>`
- 技术栈：`<语言 / Web / 持久层与迁移 / 校验>`

| 模块 / 区域    | 路径                                                                                     | 公开门面与独占主表（或职责）                                                | 允许依赖的下游模块     |
| -------------- | ---------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- | ---------------------- |
| `<orders>`     | `<app/modules/orders>`                                                                   | 门面：`<interface.py / index.ts / OrderApi>`；主表：`<orders, order_items>` | `<inventory>`          |
| `<inventory>`  | `<app/modules/inventory>`                                                                | 门面：`<interface.py / index.ts / InventoryApi>`；主表：`<stock_items>`     | `<无>`                 |
| 带框架基础设施 | `<config, security, middlewares+handlers / web, db/persistence, observability, clients>` | 装配、鉴权、追踪、全局异常、DB 会话、可观测与外部防腐客户端                 | `禁止依赖 modules/`    |
| 无框架公共区   | `<errors, types, utils>`                                                                 | 零外部框架错误契约、共享原语（`Actor`/`PageResult`）、纯工具                | `无内部与外部框架依赖` |

## 2. 变更落点路由

| 需求类型                   | 修改路径                                                      | 约束                                     |
| -------------------------- | ------------------------------------------------------------- | ---------------------------------------- |
| 新增 HTTP / RPC / SSE 端点 | `<模块 api/routes/Controller + schemas/contracts + services>` | 接入层禁触表模型；按统一响应信封封装返回 |
| 新增数据表或字段           | `<模块 models/tables/Entity + 迁移脚本>`                      | 每张表仅归属单一模块；跨模块只存标量 ID  |
| 新增跨模块能力             | `<目标模块公开门面 + 上游 services>`                          | 禁跨模块直引内部文件或表模型             |
| 新增第三方服务集成         | `<根包 clients/<vendor>/ + 上游 services>`                    | 事务外调用，配超时、重试与离线测试替身   |

## 3. 硬红线与关键入口

- **边界红线**：跨模块仅经公开门面或事件且无环；接入层禁触 ORM/表模型；业务层禁反向依赖 Web 层；基础设施禁依赖 `modules/`；无框架公共区零框架依赖。
- **契约与安全**：同构信封 `{ code, message, data }`（业务成功与 `BusinessException` 走 `2xx`，成功码 `"OK"`，业务代码不主动返 `502/503/504`）；追踪 ID 仅放响应头（`<X-Trace-Id | traceparent>`）与日志上下文；校验错误与 DB 日志剥离敏感输入/参数。
- **事务与外部依赖**：写事务禁持锁执行外部 IO；外部副作用在提交后执行；第三方客户端收口在 `clients/` 并提供离线测试替身。
- **关键横切入口**：鉴权与追踪 `<路径>`；全局异常 `<路径>`；数据库迁移 `<路径>`；OpenAPI 契约 `<路径，按需>`。

## 4. 双级机械验证命令

```bash
# 1. 秒级无容器内循环（每次改码必跑）
<粘贴 guardrails/*.md 内循环命令：lint + typecheck + format:check + 架构护栏 + 离线单测>

# 2. 全量外循环（改表、改契约与交付前必跑）
<粘贴 guardrails/*.md 外循环命令：迁移校验 + 真库集成测试 + 契约漂移检查>
```

- 护栏定义位置：`<pyproject.toml + tests/unit/test_architecture.py | oxlint.config.ts + .dependency-cruiser.cjs | build.gradle.kts + ArchitectureRulesTest.java>`

## 5. 显式豁免与索引

- 当前豁免项：`<无豁免 | 写明存量模块、原因与清理条件>`
- 决策与术语：`<docs/adr/、GLOSSARY.md；暂无则删本行>`
````
