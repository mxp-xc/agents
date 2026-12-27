# 目标仓库 `docs/CODING_STANDARDS.md` 模板

在目标仓库创建或补齐 `docs/CODING_STANDARDS.md` 时使用以下模板（落盘时将 `<...>` 替换为本仓库实际内容，删去不适用段落，不残留多档位或多语言双轨描述）。若目标仓库已有规范文档，保留全部既有约定，仅补齐缺失章节。

````markdown
# CODING_STANDARDS

> 本仓库架构边界、编码规范与代码审查基线。

## 1. 架构定位与模块分工

- 运行阶段：`<未上线早期开发 | 已上线运行中>`
- 架构档位：`<务实分层 | L1 模块化 DDD | L2 六边形 DDD>`
- 核心技术栈：`<语言 / Web 框架 / 持久层与迁移工具 / 校验库 / 前端框架>`

| 区域 | 目录路径 | 职责边界 |
| --- | --- | --- |
| 业务模块 | `<如 modules/orders、services/orders 或前端 features/orders>` | `<一句话说明该域核心主表或视图与业务职责>` |
| 业务模块 | `<如 modules/account 或 services/account>` | `<一句话说明该域核心主表与业务职责>` |
| 带框架横切区 | `<如后端 config, filters/middlewares, exceptions/handler(s), persistence 或前端 components, hooks, lib/api-client, lib/query-client, stores, config>` | 框架装配、鉴权/追踪拦截、全局异常处理器、公共持久或前端 UI/请求/会话基建 |
| 无框架公共区 | `<如 types, utils, exceptions 或前端 types, lib/utils>` | 零框架共享枚举、值对象、纯工具`<；服务端另含单一默认业务异常/错误与 ErrorCode 契约>` |

## 2. 目录结构与依赖红线

```text
<粘贴本仓库实际包/目录树，每个顶层目录附一句话职责>
```

```text
<仅保留本仓库所选档位的单向依赖图（DDD 四层、后端务实分层或前端 routes -> features -> 共享区）>
```

- `<核心业务层>` 仅依赖标准库与 `<无框架公共区>`，独立于 `<接入层>`、`<持久/基础设施层>`、带框架横切区与外部框架包。
- `<无框架公共区>` 保持独立，不依赖业务模块、带框架横切区或外部框架包。
- `<持久/基础设施层>` 与 `<应用/服务层>` 不反向依赖 `<接入层>`；`<接入层>` 通过业务层访问写侧持久化实现。
- `<多模块项目填写：modules/* 或 features/* 仅经公开门面或事件协作且无循环依赖；跨 ≥2 模块复用代码提入无框架公共区。单模块项目删去本条>`

## 3. 响应协议、错误边界与领域建模

`<HTTP 服务端保留响应与追踪约定并替换为本仓库实际契约；前端 Web / CLI 替换为错误边界/退出码与状态建模约定>`

- 外部响应契约：`<明确本仓库实际契约：如默认 HTTP 200 + { code, message, data } 信封，或语义化 HTTP 状态码 + RFC 9457 ProblemDetails / { code, message }（2xx 直返资源 DTO）>`。
- 请求追踪：通过响应头 `<X-Trace-Id | traceparent | 既有网关头>` 返回并绑定 `<MDC / contextvars / AsyncLocalStorage>`，业务 `data` 载荷不混入追踪 ID。
- 内部错误通道与错误码：服务端收敛到单一 `<BusinessException | BusinessError>` 携带点分层 `ErrorCode`（`<替换为本仓库真实示例码>`），通用码放根包，业务码归各模块私有；前端收敛到单一 `ApiError`。
- 契约与表模型分离：对外契约模型与数据库实体分文件建模，入参在接入层声明式校验（`<Bean Validation / Pydantic / Zod>`）。
- 状态与读写分离：核心状态用强类型枚举或值对象封装合法流转判断；写事务边界放 `<用例/服务层目录>` 入口，分页列表走只读事务直接投影视图模型。
- 体积与参数阈值：单文件 ≤ `350` 行，函数/方法入参 > `4` 个封装不可变参数对象（按仓库实际调整）。

## 4. 横切基础设施入口

| 横切能力 | 集中入口位置 | 约定说明 |
| --- | --- | --- |
| 认证与身份上下文 | `<如 filters/AuthFilter、api/deps.py 或前端 stores/auth-store.ts + routes/_authenticated/route.tsx>` | `<说明如何解析身份并传递操作者，或前端会话维护及 401 / AUTH.UNAUTHENTICATED 登出清理>` |
| 请求追踪与日志 | `<如 Trace 入口、core/middleware.py 或前端 lib/api-client.ts>` | `<说明追踪响应头与日志上下文绑定或前端提取方式>` |
| 全局异常拦截 | `<如 exceptions/handler/GlobalExceptionHandler、exceptions/handlers.py、bootstrap.ts app.onError 或前端 lib/query-client.ts + routes/__root.tsx>` | `<说明业务与校验异常如何翻译为外部响应，或前端全局 onError 与 errorComponent 兜底>` |
| 数据库迁移`<（无 DB 删本行）>` | `<如 alembic/、db/migration/ 或 drizzle/>` | `<Schema 演进唯一入口，运行与集成测试均走迁移建表>` |

## 5. 自动化架构护栏与验证命令

提交前执行以下命令并确保全绿：

```bash
<粘贴对应 guardrails/*.md 中的构建、静态检查、类型、架构护栏、测试与迁移校验命令>
```

- 护栏定义位置：`<如 src/test/.../ArchitectureRulesTest.java | oxlint.config.ts + .dependency-cruiser.cjs | pyproject.toml>`

## 6. 显式豁免与 ADR 索引

- 当前豁免项：`<无豁免 | 列明历史兼容或受限环境的豁免模块、原因与清理条件>`
- 决策与术语：`<按仓库实际保留对应路径，如 docs/adr/、GLOSSARY.md；暂无则删本行>`
````
