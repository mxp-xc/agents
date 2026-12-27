# TypeScript / Node 后端架构落地方案

以下选型与工具链均为全新项目默认（各依赖取最新稳定版）；存量项目（[architecture-principles.md](../architecture-principles.md) 分支 A/B）沿用既有框架、主版本、包管理器与工具链，仅补齐缺失的架构边界与护栏。

默认采用 **L1 模块化 DDD**（四层细则见 [ddd-guide.md](../ddd-guide.md)），单域简单服务可按下方映射采用务实分层。护栏配置与验证命令见 [guardrails/typescript-backend.md](../guardrails/typescript-backend.md)。

## 一、默认选型与目录骨架

| 关注点 | 默认选型（Default） | 备选与适配 |
| --- | --- | --- |
| Web 框架 | `Hono`（Node.js 下配 `@hono/node-server`） | 纯 Node 高吞吐或重插件生命周期服务可选 `Fastify` |
| 校验与契约 | `Zod` + `hono-openapi`（按需） | 已有 `@hono/zod-openapi` 可沿用 |
| ORM 与迁移 | `Drizzle ORM` + `drizzle-kit` | 偏好 `.prisma` DSL 或依赖 shadow DB 本地漂移检测时可选 `Prisma` |
| 运行与构建 | Node 原生 TS 运行；需产物构建或发包时用 `tsdown` | 纯内部服务直接运行 `.ts` 源码，免额外构建步 |
| 包管理与测试 | `bun` + `Vitest` | `[Must]` 业务代码保持 Node.js 兼容，除启动入口外禁用 `Bun.*` 与 `bun:test` |

`modules/` + 展平横切目录骨架（单模块示意，多域同级并列）：

```text
src/
├── bootstrap.ts                 # 集中装配：依赖注入、中间件、app.onError / app.notFound、路由挂载
├── modules/                     # 【1. 业务区】跨模块仅经对方 index.ts（application 门面）协作
│   └── orders/
│       ├── index.ts             # 仅导出 application 门面与公开事件类型
│       ├── interfaces/          # HTTP 路由与 Zod 请求/响应校验 Schema
│       ├── application/         # UseCase 用例编排、事务边界、Command/Query
│       ├── domain/              # 聚合根、值对象、状态枚举、OrderErrorCode、Repository 接口
│       └── infrastructure/      # Drizzle/Prisma/SQL 仓储实现与外部适配
├── config/                      # 【2. 带框架横切区】环境变量、OpenAPI、日志、DB 连接配置
├── middlewares/                 # 追踪中间件（写追踪响应头与 AsyncLocalStorage）、鉴权中间件
├── persistence/                 # 公共事务包装、数据库基建（cron/、mq/ 按需同级展开）
├── exceptions/
│   ├── business-error.ts        # 【无框架】ErrorCode 接口、BaseErrorCode、唯一默认 BusinessError
│   └── handler/                 # 【带框架】全局错误与 404 处理实现（由 bootstrap.ts 挂载）
├── types/{enums,vo,dto}/        # 【无框架公共类型】跨模块共享类型、ApiResponse<T>、PageResult
└── utils/                       # 【无框架纯工具】纯无状态通用函数
```

**单域务实分层映射**（单域简单 CRUD 服务省略 `modules/<ctx>/` 时）：

| 区域 | L1 模块化 DDD 路径 | 单域务实分层路径 |
| --- | --- | --- |
| 接入层 | `src/modules/<ctx>/interfaces/` | `src/api/`（或 `src/routes/`） |
| 业务层 | `src/modules/<ctx>/application/` + `domain/` | `src/services/` |
| 持久层 | `src/modules/<ctx>/infrastructure/` | `src/repositories/` + `src/db/` |
| 护栏适配 | 启用 `modules/` 规则与跨模块/环检查 | 切换为务实分层路径规则（见 [guardrails/typescript-backend.md](../guardrails/typescript-backend.md)） |

## 二、运行期硬约束与代码锚点

- **Hono 异常与校验接线陷阱（Must）**：在 `bootstrap.ts` 注册 `app.onError` 与 `app.notFound` 接管全局错误和 404（Hono 路由处理器抛出的异常由框架内部捕获，外层中间件 `try/catch` 截不到）；为 `hono-openapi` / `@hono/zod-validator` 配置校验失败 hook，统一抛出 `BusinessError(BaseErrorCode.COMMON_PARAM_INVALID)`，避免框架直接返回 400 绕过统一错误格式。
- **Node 原生 TS 基线（Must）**：`tsconfig` 开启 `erasableSyntaxOnly` 与 `verbatimModuleSyntax`，并按运行方式配 `allowImportingTsExtensions`（`noEmit: true`）或 `rewriteRelativeImportExtensions`；相对导入显式写 `.ts` 扩展名；不使用 `enum`、运行时 `namespace` 和构造器参数属性；路径别名使用 `package.json` 的 `imports`（`#/*`），不依赖 `tsconfig` 的 `paths`。
- **Drizzle 迁移门禁（Must）**：Schema 变更走 `drizzle-kit generate` -> 核对 SQL -> `drizzle-kit migrate`（生产禁用 `push`）；校验真实库差异用 `drizzle-kit push --explain` 或集成测试跑迁移建表；CI 漂移检查命令见 [guardrails/typescript-backend.md](../guardrails/typescript-backend.md)。
- **erasable `ErrorCode` 类型锚点**（避免禁用 `enum` 后在裸字符串联合与宽泛字典间摇摆；通用码放 `src/exceptions/business-error.ts`，业务码在 L1 DDD 放 `src/modules/<ctx>/domain/enums/`、单域务实分层放 `src/services/<domain>-errors.ts`，常量键名将 `.` 换为 `_`）：

```ts
export interface ErrorCode {
  readonly code: string;
  readonly defaultMessage: string;
}

export const OrderErrorCode = {
  ORDER_NOT_FOUND: { code: "ORDER.NOT_FOUND", defaultMessage: "订单不存在" },
  ORDER_CANCEL_ALREADY_PAID: { code: "ORDER.CANCEL.ALREADY_PAID", defaultMessage: "已支付订单不可取消" },
} as const satisfies Record<string, ErrorCode>;
```
