# 目标仓库 `docs/CODING_STANDARDS.md` 模板

在目标仓库创建或补齐 `docs/CODING_STANDARDS.md` 时使用以下模板（落盘时将所有 `<...>` 替换为本仓库实际内容，删除不适用的段落或表格行，不残留多档位、多语言双轨描述）。若目标仓库已有规范文档，保留其全部既有约定，仅补齐缺失章节。

````markdown
# CODING_STANDARDS

> 本仓库架构边界、编码规范与代码审查基线。

## 1. 架构定位与模块分工

- 运行阶段：`<未上线早期开发 | 已上线运行中>`
- 架构档位：`<极简平铺 | 务实分层 | L1 模块化 DDD | L2 六边形 DDD>`
- 核心技术栈：`<语言 / Web 框架 / 持久层与迁移工具 / 校验库 / 前端框架>`

| 区域 | 目录路径 | 职责边界 |
| --- | --- | --- |
| 业务模块 | `<如 modules/orders、services/orders 或前端 features/orders>` | `<一句话说明该域核心主表或视图与业务职责>` |
| 业务模块 | `<如 modules/account 或 services/account>` | `<一句话说明该域核心主表与业务职责>` |
| 带框架横切区 | `<如后端 config, filters/middlewares, exceptions/handler(s), persistence 或前端 components, hooks, lib/api-client, lib/query-client, stores, config>` | 框架装配、鉴权/追踪拦截、全局异常处理器、公共持久或前端 UI/请求/会话基建 |
| 无框架公共区 | `<如 types, utils, exceptions 或前端 types, lib/utils>` | 零框架共享枚举、值对象、纯工具`<；服务端 API 另含统一响应、单一默认业务异常/错误与 ErrorCode 契约>` |

## 2. 目录结构与依赖红线

```text
<粘贴本仓库实际包/目录树，每个顶层目录附一句话职责>
```

```text
<仅保留本仓库所选架构档位对应的单向依赖图（如 DDD 四层、后端务实分层，或前端 routes -> features -> 共享区且 routes 可直接依赖共享区），删除未选用档位>
```

- `<核心业务层>` 仅依赖标准库与 `<无框架公共区>`，不依赖 `<接入层>`、`<持久/基础设施层>` 或任何带框架横切目录。
- `<无框架公共区>` 保持独立，不反向依赖业务模块或带框架横切目录。
- `<持久/基础设施层>` 不引用 `<接入层>`（含控制器与对外契约模型）；`<接入层>` 通过应用/业务层访问写侧持久化实现。
- `<多模块项目填写：如 modules/* 或 features/* 仅通过公开门面或事件协作，不直接读写其他模块内部实现；跨 ≥2 模块复用代码提入无框架公共区。单模块项目删除本条>`

## 3. 统一响应、错误边界与领域建模

`<HTTP 服务端 API 保留响应与追踪约定并替换为本仓库实际机制；前端 Web / CLI 删去 HTTP 响应链路，改为错误边界/退出码与状态建模约定>`

```text
<填写本仓库请求与异常链路，如 HTTP Request -> 追踪入口 -> 鉴权入口 -> 接入层校验 -> 应用/服务层 -> 全局异常拦截器>
```

- 统一响应契约：`<默认统一返回 HTTP 200 与 { "code": "SUCCESS", "message": "success", "data": ... }，失败时 data 为 null 并由 code 标识错误码；若受外部契约约束需直返资源或使用 4xx/5xx 状态码，在此写明契约规则>`。
- 请求追踪（`X-Trace-Id`）：通过响应头 `X-Trace-Id` 返回并绑定 `<填写本仓库日志上下文机制，如 MDC / contextvars / AsyncLocalStorage>`，业务载荷中不混入 `traceId`。
- 业务异常与错误码：全系统默认统一使用 `<填写本仓库单一业务异常/错误类，如 BusinessException / BusinessError>` 携带 `ErrorCode`；错误码采用全大写点分层（`<替换为本仓库真实模块示例码>`），通用码放外层 `<如 BaseErrorCode>`，业务特性码在各业务模块内独立维护。
- 契约与表模型分离：对外契约模型与数据库实体分文件建模，入参在接入层声明式校验（`<填写本仓库校验库，如 Bean Validation / Pydantic / Zod>`）。
- 状态流转与读写分离：核心状态用强类型枚举或值对象封装合法流转判断；写事务边界放在 `<填写本仓库用例/服务层目录>` 入口，分页列表走只读事务直接投影视图模型。
- 文件与参数阈值：单文件建议不超过 `350` 行，函数/方法入参超过 `4` 个时封装不可变参数对象。

## 4. 横切基础设施入口

| 横切能力 | 集中入口位置 | 约定说明 |
| --- | --- | --- |
| 认证与身份上下文 | `<如 filters/AuthFilter、api/deps.py 或前端 stores/auth-store.ts + routes/_authenticated>` | `<说明如何解析身份并向业务层传递当前操作者，或前端如何维护会话并在 401/登出时清理缓存>` |
| 请求追踪与日志 | `<如 Trace 入口、core/middleware.py 或前端 lib/api-client.ts>` | `<说明 X-Trace-Id 响应头与日志上下文绑定或前端提取方式>` |
| 全局异常拦截 | `<如 exceptions/handler/GlobalExceptionHandler、exceptions/handlers.py 或前端 lib/query-client.ts + routes/__root.tsx>` | `<说明业务异常与校验异常如何转为统一响应，或前端全局 onError 与 errorComponent 兜底方式>` |
| 数据库迁移`<（无 DB 则删除本行）>` | `<如 alembic/、db/migration/ 或 prisma/migrations/>` | `<Schema 演进唯一入口，运行时通过迁移建表而不自动建表>` |

## 5. 自动化架构护栏与验证命令

提交前执行以下检查并确保全绿：

```bash
<粘贴对应技术栈护栏文档中的构建、类型、架构护栏、测试与数据库迁移检查命令>
```

- 护栏定义位置：`<如 src/test/.../ArchitectureRulesTest.java | eslint.config.* + .dependency-cruiser.* | pyproject.toml>`

## 6. 显式豁免与 ADR 索引

- 当前豁免项：`<无豁免 | 列明历史兼容或受限环境的豁免模块、原因与清理条件>`
- 决策与术语：`<按仓库实际存在项保留对应路径，如 docs/adr/、GLOSSARY.md；暂无则删除本行>`
````
