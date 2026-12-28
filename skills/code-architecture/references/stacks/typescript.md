# TypeScript（全栈 Web / 前端 SPA / 独立后端 / Monorepo）架构落地方案

面向 Node.js 兼容运行时的 `bun` + `TypeScript` 稳定版。护栏配置见 [guardrails/typescript.md](../guardrails/typescript.md)。

## 一、三种同构工程载体与默认选型

客户端垂直切片（`features/`）与服务端垂直切片（`modules/`）在三种载体间同构，可直接平移：

| 载体形态                    | 适用场景                                                        | 目录边界                                                                                                                                            | 通信与契约                                                                                                                                   |
| --------------------------- | --------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| **全栈单仓**（TS 全栈默认） | Next.js App Router / TanStack Start 单部署应用                  | 顶层分治：`src/app/`（或 `src/routes/`）路由壳 + `src/features/` 客户端 UI + `src/modules/` 服务端业务与 DB                                         | 统一经 `oRPC` 路由入口挂载（RSC/Loader 零网络直调 Server Caller，客户端走 TanStack Query Hooks）；禁组件内联 `"use server"` 裸闭包写业务逻辑 |
| **Workspace Monorepo**      | 多端应用、独立长耗时 Worker 或前后端独立部署                    | `apps/{web,api,worker}`（可部署壳，禁 `apps/*` 运行时互引）+ `packages/{contracts,core?,ui}`（`exports` 直指 `./src/index.ts` Live Types 免预构建） | 跨应用走 `oRPC`（单定义同时输出 TS RPC 与 OpenAPI）或 `packages/contracts` 共享 Zod Schema；Workspace 根用 `catalog:` 锁版本并配 `sherif`    |
| **单端独立应用**            | 对接 Python/Java 后端的纯 SPA，或纯 Headless API / Worker / CLI | 纯 SPA 仅建前端半区（`routes/`、`features/`、`components/`、`lib/`）；纯后端仅建服务端半区（`modules/`、根包基建）                                  | 跨语言前后端以 **OpenAPI** 为契约（生成只读客户端放 `src/api/generated/`，mutator 指 `src/lib/api-client.ts`）                               |

| 关注点              | 默认选型（Default）与硬约束（Must）                                                                                                                     | 备选与适配                                                                                                                                  |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| 包管理与测试        | `[Default]` `bun` + `Vitest`；`[Must]` 业务代码保持 Node.js 兼容，除启动入口外禁用 `Bun.*` 与 `bun:test`                                                | Drizzle + PG 集成测试默认支持 **PGlite**（`@electric-sql/pglite`）零 Docker 跑真实 SQL 迁移；纯前端配真实后端或 `MSW`                       |
| 前端 UI 与状态      | `Vite`（Rolldown + Oxc）+ `React` + `TanStack Router` + `Tailwind CSS` + `shadcn/ui` + `TanStack Query` + `Zod` + `React Hook Form` + `Zustand`（按需） | 复杂嵌套表单可选 `TanStack Form`；Zustand 仅存主题、侧边栏、Auth 会话等纯客户端状态；Next.js 用 `src/app/`，TanStack Start 用 `src/routes/` |
| 独立后端 Web 与日志 | `Hono`（`@hono/node-server`）+ `oRPC` / `hono-openapi` + `pino` + `AsyncLocalStorage`                                                                   | 高吞吐重插件场景可选 `Fastify`；纯内部服务由 Node 原生运行 `.ts`，发包用 `tsdown`                                                           |
| 持久层与迁移        | `Drizzle ORM` + `drizzle-kit`；`[Must]` 表定义（`tables/`）与对外契约（`contracts/`）分离，禁用 `drizzle-zod` 直通外部 API                              | 偏好 `.prisma` DSL 时可选 `Prisma`；生产禁用 `drizzle-kit push`                                                                             |

## 二、终态目录骨架

### 1. Workspace Monorepo 根拓扑（按需）

```text
workspace/
├── AGENTS.md                        # 根导航与单命令验证入口
├── docs/CODING_STANDARDS.md         # 模块归属、变更落点、硬禁令与验证命令
├── package.json                     # workspaces + `catalog:` 核心依赖锁版本 + 根级验证脚本
├── oxlint.config.ts                 # 根级 Lint 配置（按需配 .oxfmtrc.json）
├── apps/
│   ├── web/                         # 前端宿主（内部见下方客户端半区）
│   ├── api/                         # 后端宿主（同包多入口优先，内部见下方服务端半区）
│   └── worker/                      # [独立部署时按需] 仅消费 packages/core 公开门面，禁与 apps/api 互引
└── packages/                        # `exports: { ".": "./src/index.ts" }` 源码直出，零 dist 预构建
    ├── contracts/                   # [前后端分离] 共享 Zod Schema、oRPC 契约与公开 ErrorCode
    ├── core/                        # [多后端 app 共享时] 承载服务端 modules/、persistence/、clients/、observability/（不单拆纯表 packages/db）
    └── ui/                          # [多前端 app 时] 纯净 shadcn 原子组件库
```

### 2. 服务端半区（适用 `apps/api/`、`packages/core/` 或全栈单仓根）

各槽位默认按目录组织（极简单资源模块可先用同名 `.ts` 文件，增长后原位转为目录，`dependency-cruiser` 规则均兼容）；`repositories/` 为按需槽位，简单用例在 `services/` 直接调用 Drizzle 操作本模块 `tables/`：

```text
<server-root>/
├── package.json / tsconfig.json
├── drizzle/                         # [含关系型 DB] drizzle-kit 迁移文件
├── scripts/                         # [按需] 运维、迁移与初始化脚本
├── src/
│   ├── server.ts                    # [Web 服务] HTTP/SSE/RPC 装配入口：中间件、app.onError / app.notFound、路由挂载
│   ├── cli/                         # [按需] 项目级 CLI 入口包：index.ts（命令注册）+ commands/（仅调 modules/*/index.ts）
│   ├── workers/                     # [按需] 异步任务 / 定时任务入口包：index.ts（队列装配）+ tasks/（仅调 modules/*/index.ts）
│   ├── modules/                     # 业务垂直切片：跨模块仅允许导入对方 index.ts
│   │   ├── orders/
│   │   │   ├── index.ts             # 跨模块公开门面：仅导出服务方法、公开类型与过去式事件（禁导出 tables/repositories）
│   │   │   ├── routes/              # 薄入站绑定（Hono / oRPC Procedure + contracts Schema -> 调 services/）
│   │   │   ├── contracts/           # 对外 Zod Schema + 强类型状态流转（as const / 判别联合，零 DB/Web 依赖）
│   │   │   ├── services/            # 用例编排、写事务边界、归属核验与本模块 Drizzle 读写
│   │   │   ├── rules/               # [按需] 零 IO 纯函数状态机与策略计算
│   │   │   ├── repositories/        # [按需] 复杂查询复用或需独立替身时抽离
│   │   │   ├── tables/              # 本域独占 Drizzle 表 Schema（跨模块外键只存标量 ID）
│   │   │   └── errors.ts            # [按需] 本域私有 ErrorCode
│   │   └── inventory/               # 同构业务模块
│   ├── config/                      # 带框架设施：env.ts（唯一环境变量 Zod 校验入口，全栈单仓拆 env.server.ts / env.client.ts）
│   ├── security/                    # 带框架设施：actor.ts（ActorProvider 协议）、auth.ts（JWT/Session 验签中间件）、password.ts
│   ├── middlewares/                 # 带框架设施：trace.ts（AsyncLocalStorage + 回写 X-Trace-Id）、access.ts、cors.ts
│   ├── handlers/                    # 带框架设施：error.ts（app.onError / app.notFound，BusinessError 返 200 信封，框架异常保原状态码转信封）
│   ├── persistence/                 # [含 DB/缓存按需] db.ts（连接与事务 helper）、table.ts（snake_case 构造器）、redis.ts、test-db.ts（PGlite）
│   ├── observability/               # 带框架设施：logger.ts（pino JSON + trace_id + SQL 参数脱敏）、context.ts、telemetry.ts
│   ├── clients/                     # [按需] 外部不稳定第三方 HTTP/支付/存储/SDK 客户端封装（禁依赖 middlewares/handlers/modules）
│   ├── errors/                      # 无框架公共：code.ts（ErrorCode 接口）、business-error.ts（单一 BusinessError）
│   ├── types/                       # 无框架公共：response.ts（ApiResponse<T>）、actor.ts、pagination.ts、brand.ts（禁放业务名词）
│   └── utils/                       # 无框架公共（按需）：跨 ≥2 模块纯无状态工具
└── tests/                           # 集成测试（PGlite 真迁移切片）与共享夹具（纯单测亦可就近 *.test.ts）
```

### 3. 客户端半区（适用 `apps/web/` 或全栈单仓根）

全栈单仓中，`src/features/`、`src/components/`、`src/stores/` 与服务端半区 `src/modules/`、`src/persistence/`、`src/clients/` 在顶层清晰分治，由 `dependency-cruiser` 封死客户端导入服务端代码；Next.js 服务端文件首行加 `import "server-only"`，TanStack Start 使用 `createServerFn` / `@tanstack/react-start/server-only`。

```text
<client-root>/
├── src/
│   ├── main.tsx / index.css         # [Vite SPA] 挂载入口与 Tailwind 入口
│   ├── routes/ (或 Next.js app/)    # 纯薄路由壳：布局、beforeLoad 鉴权守卫、loader 预取、挂载页面与根 errorComponent
│   ├── features/                    # 客户端业务域：外部仅经 features/<domain>/index.ts 导入（极简域 api/models 可先用同名 .ts）
│   │   └── orders/
│   │       ├── index.ts             # 公开门面（导出页面组件、公开类型与 queryOptions）
│   │       ├── api/                 # 本域请求函数 / oRPC Hooks 与 Query Keys
│   │       ├── models/              # Zod Schema（Monorepo 复用 @repo/contracts）、纯派生状态与规则
│   │       ├── components/          # 本域展示组件（经同域 api 取数，禁直调 fetch/api-client）
│   │       └── hooks/               # [按需] 本域专属 UI Hooks
│   ├── api/                         # [跨语言后端按需] generated/（OpenAPI 只读生成客户端）
│   ├── components/                  # 跨业务域共享组件
│   │   ├── ui/                      # 纯净 shadcn 原子组件（禁依赖业务组件、stores 或 api-client）
│   │   ├── layouts/                 # [按需] 页面骨架、导航栏与鉴权布局组件
│   │   └── custom/                  # [按需] 跨 ≥2 业务域复用的通用业务无关组件
│   ├── hooks/                       # [按需] 全局纯 UI / 浏览器 Hooks
│   ├── lib/                         # api-client.ts（HTTP 信封解包与错误映射）、query-client.ts（全局 onError）、utils.ts
│   ├── stores/                      # [按需] 仅存纯客户端状态（含 auth-store.ts）
│   ├── config/                      # 前端环境变量校验（env.ts / 全栈单仓 env.client.ts）与前端静态配置
│   └── types/                       # 无框架共享类型：api-error.ts、pagination.ts（PageResult<T>）
└── tests/                           # Vitest 测试初始化（setup.ts）与 MSW mocks/（单测亦可就近 *.test.tsx）
```

## 三、运行期约束与关键陷阱

- **Hono 异常、校验与原生 `Response` 头回补（Must）**：
  - 在 `server.ts` 注册 `app.onError` 与 `app.notFound` 接管全局错误和 404（外层中间件 `try/catch` 截不到 Hono 内部路由异常）；校验中间件配失败 hook 统一封装同构错误信封。
  - 下游（流式响应、Auth、RPC）返回原生 `Response` 时，前置中间件写入的响应头可能被覆盖；追踪中间件须在 `await next()` 后补写 `X-Trace-Id`（若 `c.res.headers` 不可变则重包 `new Response(c.res.body, ...)`）。
- **错误脱敏与显式开发态（Must）**：日志错误格式化器剥离 Drizzle 错误中的 `\nparams: ...`（防 SQL 参数泄入日志）；调试堆栈开关显式写 `env.NODE_ENV === "development"`，禁止写 `!== "production"`（防 Edge/Workers 未设 `NODE_ENV` 时泄堆栈）。
- **Node 原生 TS、路径别名与 Drizzle 迁移（Must）**：
  - `tsconfig` 开启 `strict`、`noUncheckedIndexedAccess`、`erasableSyntaxOnly`、`verbatimModuleSyntax`，**删除 `baseUrl`**（避免 `tsrs` 报 TS5102）；`ErrorCode` 等常量用 `as const satisfies Record<string, ErrorCode>` 与判别联合替代 `enum`。
  - Vite 应用开启 `resolve.tsconfigPaths: true` 并配 `{"@/*": ["./src/*"]}`（`tests/` 引用 `@/*` 时纳入 `tsconfig.app.json` `include`）；纯 Node 无 Bundler 后端相对导入显式写 `.ts` 扩展名，内部别名用 `package.json#imports`（`#/*`）。
  - `drizzle.config.ts` 的 `schema` 用 glob（`"./src/modules/*/{table.ts,tables/*.ts}"`）汇聚各模块独占表，设 `migrations: { prefix: "timestamp" }` 且生成时传 `--name <desc>`（按时间有序，避免无序随机词与多分支撞号）。
- **前端错误边界与登录防环（Must）**：
  - `lib/api-client.ts` 附鉴权头、读响应头追踪 ID；`res.ok && body.code === "OK"` 解包返回 `body.data`，其余抛零框架 `ApiError{code, message, status, traceId?}`。
  - HTTP `401` 仅由 `api-client` 调 `auth-store.logout()` 清凭证并执行 `queryClient.clear()`，重定向完全交给鉴权布局路由的 `beforeLoad` 守卫（禁 `api-client` 直引路由或 UI 组件）。
