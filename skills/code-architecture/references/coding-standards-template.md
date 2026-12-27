# 目标仓库 `docs/CODING_STANDARDS.md` 模板

落盘时替换 `<...>` 并删去不适用段落。保持精简（目标 ≤100 行）：只写架构地图、表所有权、非默认决策、验证命令与豁免项，不抄写 Linter 微规则或完整文件清单。

````markdown
# CODING_STANDARDS

> 本仓库架构边界、数据归属与机械验证入口。

## 1. 架构定位与模块分工

- 运行阶段：`<未上线早期开发 | 已上线运行中>`
- 架构档位：`<普通项目（模块化单体 / 前端） | DDD（局部核心域 / 全量）>`
- 核心技术栈：`<语言 / Web 框架 / 持久层与迁移工具 / 校验库 / 前端框架>`

| 模块 / 区域 | 路径 | 公开门面与独占主表（或职责） |
| --- | --- | --- |
| `<orders>` | `<modules/orders 或 features/orders>` | 门面：`<OrderFacade / index.ts / interface.py>`；主表：`<orders, order_items>` |
| `<inventory>` | `<modules/inventory>` | 门面：`<InventoryFacade / index.ts / interface.py>`；主表：`<stock_items>` |
| 带框架基础设施 | `<如 config, logging, web（或 middlewares + handlers）, persistence（或 db）, gateways；前端 components, hooks, lib, stores>` | 装配、日志与追踪上下文、鉴权/全局异常拦截、公共持久、外部防腐或前端共享 UI/请求基建 |
| 无框架公共目录 | `<如 errors, types, utils 或前端 types, lib/utils>` | 零外部框架错误契约、共享值对象/Actor、纯无状态工具 |

## 2. 边界红线与模块依赖

```text
<仅保留本仓库实际单向依赖图，如：modules/A -> modules/B 公开门面；任意层 -> 无框架公共目录>
```

- 跨模块隔离：仅经公开门面或领域事件协作且无环；跨模块禁导内部实现与表模型，外键只存标量 ID。
- 纵向与基建边界：接入层不直调持久层、不暴露存储实体；业务与持久层不反向依赖接入层；根包设施不依赖业务模块，无框架公共目录零外部框架依赖。
- `<若含 DDD 模块：列出模块名并声明 domain 零 Web/ORM/SQL 依赖；无则删本条>`
- `<若含 LLM/外部非确定性调用：声明收口在 gateways/ 并经强类型 Schema 收敛；无则删本条>`

## 3. 响应协议、错误边界与关键入口

- 外部响应契约：`<默认同构信封 { code, message, data }：通用/协议异常走语义化 4xx/5xx，业务成功与领域业务异常走 2xx（成功码 "OK"）；或显式沿用的既有契约>`。
- 请求追踪：响应头 `<X-Trace-Id | traceparent>` + 日志上下文 `<MDC / contextvars / AsyncLocalStorage>`，业务载荷不混入追踪 ID。
- 错误与状态建模：服务端收敛到单一 `<BusinessException | BusinessError>` + 点分层 `ErrorCode`（`<替换为真实示例码>`）；前端收敛到单一 `ApiError`；状态流转收进强类型状态枚举或判别联合。

| 横切能力 | 集中入口位置 | 约定说明 |
| --- | --- | --- |
| 认证与追踪 | `<如 web/TraceFilter、middlewares/ 或前端 lib/api-client.ts + stores/auth-store.ts>` | `<追踪头与 Actor 上下文注入，或前端 401 登出清理>` |
| 全局异常拦截 | `<如 web/GlobalExceptionHandler、handlers/、bootstrap.ts app.onError 或前端 lib/query-client.ts + routes/__root.tsx>` | `<ErrorCode 到 HTTP 状态码/错误体的映射，或前端全局兜底>` |
| 数据库迁移`<（无 DB 删本行）>` | `<如 db/migration/、alembic/ 或 drizzle/>` | `<Schema 演进唯一入口，运行与集成测试均走迁移建表>` |

## 4. 自动化护栏与验证命令

提交前执行以下全量验证命令并确保全绿：

```bash
<粘贴对应 guardrails/*.md 的构建、静态检查、类型、架构护栏、测试与迁移校验命令>
```

- 护栏定义位置：`<如 src/test/.../ArchitectureRulesTest.java | pyproject.toml | oxlint.config.ts + .dependency-cruiser.cjs>`

## 5. 显式豁免与索引

- 当前豁免项：`<无豁免 | 列明历史兼容或受限环境的豁免模块、原因与清理条件>`
- 决策与术语：`<如 docs/adr/、GLOSSARY.md；暂无则删本行>`
````
