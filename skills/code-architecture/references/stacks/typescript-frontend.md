# TypeScript 前端 Web 架构落地方案

以下选型与工具链均为全新项目默认（各依赖取最新稳定版）；存量项目（[architecture-principles.md](../architecture-principles.md) 分支 A/B）沿用既有框架、主版本、包管理器与工具链，仅补齐缺失的架构边界与护栏。

默认采用 **务实分层（`routes / features` + 展平共享区）**；护栏配置与验证命令见 [guardrails/typescript-frontend.md](../guardrails/typescript-frontend.md)。

## 一、默认选型与元框架适配

| 关注点 | 默认选型（Default） | 备选与适配 |
| --- | --- | --- |
| 构建与 UI | `Vite`（Rolldown + Oxc 内核）+ `React` + `TypeScript` + `Tailwind CSS` + `shadcn/ui` | 开启原生 `resolve.tsconfigPaths: true`；`tsconfig` 中删除 `baseUrl`（`tsrs` 已移除 `baseUrl` 会报 TS5102），`paths` 写 `{"@/*": ["./src/*"]}`；保留 `components.json` 别名 `@/components/ui`、`@/lib/utils`、`@/hooks`，Registry Blocks 落入 `components/` 后按职责归位 |
| 路由 | `TanStack Router`（`src/routes/`） | 其他路由沿用既有目录（如 `pages/`、`app/routes/`） |
| 服务端状态与校验 | `TanStack Query` + `Zod` + `React Hook Form` | `Zod` 直接对接 `TanStack Form`（复杂嵌套/强类型表单备选）；OpenAPI 生成代码放 `src/api/generated/`（只读），mutator 指向 `src/lib/api-client.ts` |
| 客户端全局状态 | `Zustand`（按需） | 仅存主题、侧边栏、Auth 会话等客户端状态 |
| 工具链与测试 | `bun` + `Oxlint` + `tsrs` + `Oxfmt` + `dependency-cruiser` + `Vitest` | 集成测试用真实后端或 `MSW`；类型后端备选 `oxlint-tsgolint` |

元框架与 Vue 在下方 Vite SPA 骨架和护栏正则基础上定点替换：

| 栈 | 目录与护栏调整 |
| --- | --- |
| Next.js App Router | 路由前缀换为 `src/app/`；服务端取数放 `features/*/server/`，RSC 目录豁免展示组件 `fetch` 禁令 |
| Nuxt | 无 `src/` 时按根目录调整前缀；关闭 auto-import 改为显式导入，或在 `docs/CODING_STANDARDS.md` 登记护栏盲区 |
| Vue | 目录与护栏正则中的 `hooks` 换为 `composables` |

## 二、目录骨架（以 `orders` 域为例）

标注“按需”的目录无需求时不建；子目录收敛遵循 [architecture-principles.md](../architecture-principles.md) 阈值，具体业务文件名按域语义自然命名：

```text
src/
├── main.tsx                     # 挂载入口（QueryClientProvider、RouterProvider、Toaster）
├── index.css                    # Tailwind 入口与主题 CSS 变量
├── routes/                      # 路由层（路由绑定、beforeLoad 鉴权守卫、loader 预取、挂载页面）
│   ├── __root.tsx               # 根布局与全局 errorComponent 兜底
│   ├── (auth)/                  # 公开路由
│   └── _authenticated/route.tsx # 鉴权布局路由（beforeLoad 检查登录态并重定向）
├── features/                    # 【业务区】按功能域垂直拆分；外部仅经 index.ts 访问
│   └── orders/
│       ├── index.ts             # 公开门面（导出页面组件、公开类型及 loader 用 queryOptions）
│       ├── api/                 # 本域请求函数、Query Keys 工厂与 TanStack Query/Mutation Hooks
│       ├── model.ts             # Zod Schema、z.infer 类型、强类型状态（as const / z.enum）与纯派生规则
│       └── components/          # 本域页面与业务展示组件（经同域 api/ Hooks 取数，零直接 HTTP 调用）
├── components/                  # 【带框架共享 UI】ui/（shadcn 原子组件，便于升级）、layout/、custom/（后两者按需）
├── hooks/                       # 全局纯 UI / 浏览器 Hooks（按需）
├── lib/                         # api-client.ts（HTTP 与契约解包）、query-client.ts（全局 onError）、utils.ts（无框架纯工具）
├── stores/                      # 全局纯客户端状态（按需）
├── types/                       # 【无框架共享类型】api-error.ts、PageResult<T>、ApiResponse<T>（按需）
├── config/                      # 静态配置与环境变量校验（按需）
└── assets/                      # 本地静态资源（按需）
```

> 单域裁剪：全项目仅单一业务域时，可省略 `features/*/api/`，在顶层建 `src/api/` 集中存放请求与 Query 封装。

## 三、数据流、错误边界与关键约束

```text
路由与数据流（无外部契约默认解包 {code, message, data}；已有契约从契约）：
  routes/_authenticated/orders.tsx（仅从 features/orders/index.ts 导入）
    └── <OrdersPage> (features/orders/components/)
          ├── useOrdersQuery() (features/orders/api/)
          │     ├── apiClient.get() (lib/api-client.ts)
          │     │     ├── 附带鉴权头、提取响应头追踪 ID（默认 X-Trace-Id）
          │     │     └── 校验契约状态（失败抛 ApiError{code, message, status?, traceId?}；网络或非 JSON 异常映射为 COMMON.SYSTEM.ERROR 或 NETWORK.ERROR）
          │     └── Zod Schema 校验业务数据 (features/orders/model.ts)
          └── 共享展示组件 (components/ -> components/ui/)

错误边界与登录防环：
  ApiError (types/api-error.ts，零框架)
    ├── 未登录态   ──▶ HTTP 401 或 body.code === "AUTH.UNAUTHENTICATED"
    │                   └── api-client 调 auth-store.logout() -> 清凭证 + queryClient.clear()
    │                       └── _authenticated/route.tsx 的 beforeLoad 监测未登录并重定向（防 lib -> router -> routes 环）
    ├── 业务/网络错 ──▶ query-client.ts 全局 onError 弹 Toaster（单处静默经 meta 覆盖）
    └── 渲染期异常  ──▶ routes/__root.tsx 的 errorComponent（或 ErrorBoundary）兜底
```

- **登录防环（Must）**：登录请求放 `features/auth/api/`，成功后写入 `stores/auth-store.ts`，保持 `features/auth/api -> lib/api-client & stores` 单向依赖。
- **TypeScript 语法兼容**：Vite 模板默认启用 `erasableSyntaxOnly`，业务状态统一用 `as const` 对象联合或 `z.enum`，不使用 `enum`。
- **命名约定（Default）**：`routes/` 遵循路由器约定（`__root.tsx`、`_authenticated/`、`$orderId.tsx`、`routeTree.gen.ts`）；其余文件 `kebab-case`，导出组件与类型 `PascalCase`。
