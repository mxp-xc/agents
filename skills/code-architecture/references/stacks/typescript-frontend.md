# TypeScript 前端与全栈 Web 架构落地方案

纯前端默认 Vite + React + TanStack Router，**TS 全栈默认 Next.js App Router**；Monorepo 中直接从 `packages/contracts` 复用后端 Zod Schema 与类型。护栏配置见 [guardrails/typescript-frontend.md](../guardrails/typescript-frontend.md)。

## 一、默认选型与全栈元框架适配

| 关注点 | 默认选型（Default） | 备选与适配 |
| --- | --- | --- |
| 构建与 UI | `Vite`（Rolldown + Oxc 内核）+ `React` + `TypeScript` + `Tailwind CSS` + `shadcn/ui` | 开启原生 `resolve.tsconfigPaths: true`（引用 `@/*` 的 `tests/` 须纳入 `tsconfig.app.json` `include`）；`tsconfig` 中删除 `baseUrl`（`tsrs` 已移除 `baseUrl` 会报 TS5102），`paths` 写 `{"@/*": ["./src/*"]}`；保留 `components.json` 别名 `@/components/ui`、`@/lib/utils`、`@/hooks`，Registry Blocks 落入 `components/` 后按职责归位 |
| 路由 | `TanStack Router`（`src/routes/`） | Next.js App Router 用 `src/app/`，TanStack Start 用 `src/routes/` |
| 服务端状态与校验 | `TanStack Query` + `Zod` + `React Hook Form` | 复杂嵌套表单可选 `TanStack Form`；OpenAPI 生成代码放 `src/api/generated/`（只读），mutator 指向 `src/lib/api-client.ts` |
| 客户端状态与测试 | `Zustand`（按需）+ `bun` + `Vitest` | Zustand 仅存主题、侧边栏、Auth 会话等客户端状态；集成测试配真实后端或 `MSW` |

全栈元框架在下方 Vite SPA 骨架和护栏基础上定点调整：

| 栈 | 目录与服务端边界 |
| --- | --- |
| Next.js App Router（TS 全栈默认） | 路由目录用 `src/app/`；服务端取数与 DB/密钥访问放 `features/*/server/`（首行 `import "server-only"`，跨路由/跨域服务端入口统一经 `features/*/server/index.ts` 或 `index.server.ts`），启用 `no-client-into-server-only` 规则禁止客户端模块导入服务端代码 |
| TanStack Start | 路由保持 `src/routes/`；服务端逻辑放 `features/*/server/`（或 `*.server.ts`）并通过 `createServerFn` / `createServerOnlyFn` / `@tanstack/react-start/server-only` 隔离，公开服务端入口同上（勿在未开启 `react-server` 条件的 Vite SSR 中使用 Next 的 `import "server-only"`） |

## 二、目录骨架（以 `orders` 域为例）

```text
src/
├── main.tsx                     # 挂载入口（QueryClientProvider、RouterProvider、Toaster）
├── index.css                    # Tailwind 入口与主题 CSS 变量
├── routes/                      # 路由层（路由绑定、beforeLoad 鉴权守卫、loader 预取、挂载页面）
│   ├── __root.tsx               # 根布局与全局 errorComponent 兜底
│   ├── (auth)/                  # 公开路由
│   └── _authenticated/route.tsx # 鉴权布局路由（beforeLoad 检查登录态并重定向）
├── features/                    # 业务区：按功能域垂直拆分，外部仅经 index.ts（或全栈 server/index.ts）访问
│   └── orders/
│       ├── index.ts             # 公开门面（导出页面组件、公开类型及 loader 用 queryOptions）
│       ├── api/                 # 本域请求函数、Query Keys 工厂与 TanStack Query/Mutation Hooks
│       ├── model.ts             # Zod Schema（Monorepo 中 re-export @repo/contracts）、强类型状态与纯派生规则
│       └── components/          # 本域页面与业务展示组件（经同域 api/ Hooks 取数，零直接 HTTP 调用）
├── components/                  # 带框架共享 UI：ui/（shadcn 原子组件）、layout/、custom/（后两者按需）
├── hooks/                       # 全局纯 UI / 浏览器 Hooks（按需）
├── lib/                         # api-client.ts（HTTP 与错误映射）、query-client.ts（全局 onError）、utils.ts（无框架纯工具）
├── stores/                      # 全局纯客户端状态（按需）
├── types/                       # 无框架共享类型：api-error.ts、PageResult<T>（按需）
├── config/                      # 静态配置与环境变量校验（按需）
└── assets/                      # 本地静态资源（按需）
```

## 三、数据流、错误边界与关键约束

```text
路由与数据流（默认同构信封 { code, message, data }：通用异常 4xx/5xx，业务成功与领域异常 2xx）：
  routes/_authenticated/orders.tsx（仅从 features/orders/index.ts 导入）
    └── <OrdersPage> (features/orders/components/)
          ├── useOrdersQuery() (features/orders/api/) -> apiClient.get() (lib/api-client.ts)
          │     ├── 附鉴权头、读响应头追踪 ID（默认 X-Trace-Id）；res.ok 且 body.code === "OK" 解包返回 body.data，否则（4xx/5xx 或 2xx 领域业务码）抛 ApiError{code, message, status, traceId?}（网络/非 JSON 映为 NETWORK.ERROR / COMMON.SYSTEM.ERROR）
          │     └── Zod 校验业务数据 (features/orders/model.ts)
          └── 共享展示组件 (components/ -> components/ui/)

错误边界与登录防环（Must）：
  登录请求放 features/auth/api/ -> 成功写入 stores/auth-store.ts（单向：features/auth/api -> lib/api-client & stores）
  ApiError (types/api-error.ts，零框架)
    ├── 未登录态   ──▶ HTTP 401（兼容 body.code === "AUTH.UNAUTHENTICATED"）
    │                   └── api-client 调 auth-store.logout() -> 清凭证 + queryClient.clear()
    │                       └── _authenticated/route.tsx 的 beforeLoad 重定向（防 lib -> router -> routes 环）
    ├── 业务/网络错 ──▶ query-client.ts 全局 onError 弹 Toaster（单处静默经 meta 覆盖）
    └── 渲染期异常  ──▶ routes/__root.tsx 的 errorComponent（或 ErrorBoundary）兜底
```

- **语法与命名**：Vite 模板默认开启 `erasableSyntaxOnly`，业务状态用 `as const` 对象联合或 `z.enum`（禁用 `enum`）；除路由器约定文件外统一 `kebab-case`。
