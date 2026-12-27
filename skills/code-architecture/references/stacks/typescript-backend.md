# TypeScript / Node 后端与 Monorepo 架构落地方案

**TS 全栈项目默认走 Next.js**（见 [stacks/typescript-frontend.md](typescript-frontend.md)），本方案用于**完全前后端分离的独立后端服务、Worker 或多应用 Monorepo API**。DDD 细则见 [ddd-guide.md](../ddd-guide.md)，护栏配置见 [guardrails/typescript-backend.md](../guardrails/typescript-backend.md)。

## 一、默认选型与 Workspace Monorepo

| 关注点 | 默认选型（Default） | 备选与适配 |
| --- | --- | --- |
| Web 框架 | `Hono`（Node.js 配 `@hono/node-server`） | TS 全栈走 Next.js；纯 Node 高吞吐或重插件生命周期可选 `Fastify` |
| 校验与契约 | `Zod` + `hono-openapi`（按需） | 多端 TS 共享 `packages/contracts` 或 Hono RPC |
| ORM 与迁移 | `Drizzle ORM` + `drizzle-kit` | 偏好 `.prisma` DSL 或依赖 shadow DB 本地漂移检测时可选 `Prisma` |
| 日志与追踪 | `pino` + `AsyncLocalStorage`（收口在 `src/logging/`） | 独立于 `config/`，自动注入请求 `trace_id` |
| 运行与构建 | Node 原生 TS 运行；需产物或发包时用 `tsdown` | 纯内部服务直接运行 `.ts` 源码，免额外构建步 |
| 包管理与测试 | `bun` + `Vitest` | `[Must]` 业务代码保持 Node.js 兼容，除启动入口外禁用 `Bun.*` 与 `bun:test` |

同一仓库含独立前后端或 Worker 时，采用 Workspace Monorepo 共享契约：

```text
workspace/
├── apps/
│   ├── web/                     # 前端应用（详见 stacks/typescript-frontend.md）
│   ├── api/                     # HTTP 后端服务（内部结构见第二节）
│   └── worker/                  # [按需] 后台队列/定时任务入口（共享业务模块，不混入 HTTP 上下文）
└── packages/
    ├── contracts/               # 前后端共享 Zod Schema、OpenAPI 类型与错误码契约（package.json exports 控边界）
    ├── ui/                      # [按需] 跨前端应用共享 UI 组件
    └── shared/                  # [按需] 零框架跨端纯工具与值对象
```

## 二、服务内目录骨架

基础设施目录内容极简时可先用单文件，增长后转为同名目录（`dependency-cruiser` 规则兼容两种形态）；每张 Drizzle 表归属所属模块的 `table`，机械禁止跨模块直引：

```text
src/
├── bootstrap.ts                 # HTTP 装配入口：依赖注入、中间件、app.onError / app.notFound、路由挂载
├── worker.ts / cli.ts           # [按需] 队列 Worker / CLI 入口，仅经 modules/*/index.ts 调用业务能力
├── modules/                     # 业务容器：跨模块仅经对方 index.ts 协作
│   ├── orders/                  # 普通模块扁平内聚（单职责增长后拆为同名子目录；DDD 核心域下沉四层）
│   │   ├── index.ts             # 公开门面：仅导出跨模块服务方法、公开类型与过去式事件（不导出 table/repo）
│   │   ├── routes.ts            # Hono 路由与 Zod 入参校验
│   │   ├── schema.ts            # 对外请求/响应 Zod Schema（与 DB 表定义分离）
│   │   ├── state.ts             # 强类型状态（as const / 判别联合）与纯状态流转函数 + 本域 ErrorCode
│   │   ├── service.ts           # 用例编排、事务边界、跨模块调用与归属核验
│   │   ├── repo.ts              # 封装 Drizzle/SQL 读写与只读投影查询
│   │   └── table.ts             # 本域独占 Drizzle 表 Schema（跨模块外键只存标量 ID）
│   └── inventory/
│       └── ...
├── config/                      # 带框架设施：环境变量校验、OpenAPI、DB 连接配置（禁反向依赖 modules/）
├── logging/                     # 带框架设施：结构化日志（pino）与 AsyncLocalStorage 追踪上下文
├── middlewares/                 # 带框架设施：HTTP 追踪头绑定（写 X-Trace-Id）、集中鉴权
├── handlers/                    # 带框架设施：全局错误与 404 处理（通用码映 4xx/5xx，领域业务码返 200 信封，由 bootstrap.ts 挂载）
├── persistence/                 # 带框架设施：公共事务包装（UnitOfWork）与 DB 实例
├── gateways/                    # 带框架设施（按需）：LLM / 外部不稳定服务防腐网关（输入输出经 Zod 收敛）
├── errors/                      # 无框架公共：ErrorCode 接口、BaseErrorCode、唯一默认 BusinessError
├── types/                       # 无框架公共（按需）：ApiResponse<T>（ok/fail helper）、Actor、PageResult、跨 ≥2 模块共享类型
└── utils/                       # 无框架公共（按需）：跨 ≥2 模块纯无状态工具
```

## 三、运行期硬约束与代码锚点

- **Hono 异常与校验接线陷阱（Must）**：在 `bootstrap.ts` 注册 `app.onError` 与 `app.notFound` 接管全局错误和 404（Hono 路由处理器抛出的异常由框架内部捕获，外层中间件 `try/catch` 截不到）；为 `hono-openapi` / `@hono/zod-validator` 配置校验失败 hook，统一抛出 `BusinessError(BaseErrorCode.COMMON_PARAM_INVALID)`。
- **Node 原生 TS 基线（Must）**：`tsconfig` 开启 `erasableSyntaxOnly` 与 `verbatimModuleSyntax`，按运行方式配 `allowImportingTsExtensions`（`noEmit: true`）或 `rewriteRelativeImportExtensions`；相对导入显式写 `.ts` 扩展名；用 `as const` 对象与判别联合替代 `enum`、运行时 `namespace` 和构造器参数属性；路径别名用 `package.json` 的 `imports`（`#/*`），不依赖 `tsconfig` 的 `paths`。
- **Drizzle 迁移门禁（Must）**：`drizzle.config.ts` 的 `schema` 用 glob（`"./src/modules/*/{table.ts,table/*.ts}"`）汇聚各模块表定义；生产环境禁用 `drizzle-kit push`（漂移门禁见 [guardrails/typescript-backend.md](../guardrails/typescript-backend.md)）。
- **erasable `ErrorCode` 类型锚点**（通用码放 `src/errors/`，业务码放本模块 `state.ts` 或 `errors.ts`）：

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
