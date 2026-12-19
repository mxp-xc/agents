# TypeScript（前端 Web / Node 后端）代码架构落地方案

初始化分支、通用依赖红线与响应/错误契约见 [architecture-principles.md](../architecture-principles.md)，Node 后端四层细则见 [ddd-guide.md](../ddd-guide.md)。

## 一、前端 Web 应用（Vite SPA：`routes / features` + 展平共享区）

### 1. 默认选型与栈适配

存量项目沿用既有栈；全新前端 SPA 默认选型（各依赖取最新稳定版）：

| 关注点 | 默认选型 | 备选与适配 |
| --- | --- | --- |
| 构建与 UI | `Vite + React + TypeScript + Tailwind CSS + shadcn/ui` | 保留 `components.json` 别名 `@/components/ui`、`@/lib/utils`、`@/hooks`；Registry Blocks 落入 `components/` 根后按职责归位 |
| 路由 | `TanStack Router`（`src/routes/`） | 其他路由按项目既有目录（如 `pages/` 或 `app/routes/`） |
| 服务端状态与校验 | `TanStack Query` + `Zod` + `React Hook Form` | OpenAPI 生成代码放 `src/api/generated/`（只读），生成器 mutator 指向 `src/lib/api-client.ts` |
| 客户端全局状态 | `Zustand`（按需） | 仅存主题、侧边栏、Auth 会话等客户端状态 |
| 包管理与测试 | `bun` + `Vitest` | 集成测试用真实后端或 `MSW` |

元框架与 Vue 在下方 Vite SPA 骨架和正则基础上做定点替换：

| 栈 | 目录与护栏调整 |
| --- | --- |
| Next.js App Router | 路由正则换为 `src/app/`；服务端取数放 `features/*/server/`，RSC 目录豁免展示组件 `fetch` 禁令 |
| Nuxt | 无 `src/` 时按根目录调整前缀；关闭 auto-import 改为显式导入，或在 `docs/CODING_STANDARDS.md` 记录护栏盲区 |
| Vue | 目录与正则中的 `hooks` 换为 `composables` |

### 2. 目录骨架与单域结构示例（以 `orders` 域为例）

标注“按需”的目录无需求时不建；同职责文件不足 3 个放平，满 3 个建子目录：

```text
src/
├── main.tsx                     # 挂载入口（QueryClientProvider、RouterProvider、Toaster）
├── index.css                    # Tailwind 入口与主题 CSS 变量
├── routes/                      # 路由层（路由绑定、beforeLoad 鉴权守卫、loader 预取、挂载页面）
│   ├── __root.tsx               # 根布局与全局 errorComponent 兜底
│   ├── (auth)/                  # 公开路由
│   └── _authenticated/          # 需登录路由
├── features/                    # 业务功能域（垂直拆分；外部仅经 index.ts 访问）
│   └── orders/
│       ├── index.ts             # 公开门面（只 re-export 页面组件、公开类型及 loader 用 queryOptions）
│       ├── api/                 # 接口与 TanStack Query 封装（不足 3 个放平为 api.ts）
│       │   ├── keys.ts          # Query Keys 工厂
│       │   ├── get-orders.ts    # fetch 函数 + queryOptions + useOrdersQuery
│       │   └── cancel-order.ts  # 写操作 + useCancelOrderMutation（成功后 invalidateQueries）
│       ├── model.ts             # Zod Schema + z.infer 类型 + 状态枚举与纯派生规则（如 canCancelOrder；满 3 个拆 schemas/）
│       └── components/          # 本域独享页面与业务组件（orders-page.tsx, order-table.tsx）
├── components/                  # 全局共享 UI（不含业务请求；通用复合组件不足 3 个放平在根下）
│   ├── ui/                      # shadcn CLI 原子组件（只调主题，便于 --overwrite 升级）
│   ├── layout/                  # 全局页面骨架（按需）
│   └── custom/                  # 基于 ui/ 封装的通用复合组件（按需）
├── hooks/                       # 全局纯 UI / 浏览器 Hooks（如 use-mobile.ts；按需）
├── lib/                         # 带 IO/框架的实例独立命名；纯无状态工具统一收进 lib/utils
│   ├── api-client.ts            # HTTP 通信层（baseURL、鉴权头、X-Trace-Id、契约解包、抛 ApiError、401 处理）
│   ├── query-client.ts          # TanStack Query 全局配置与 QueryCache/MutationCache 全局 onError
│   └── utils.ts                 # 无框架纯工具（cn() 等；满 3 个拆 lib/utils/ 并保留 index.ts 入口）
├── stores/                      # 全局纯客户端状态（按需）
├── types/                       # 零框架全局共享类型（api-error.ts、PageResult<T>、ApiResponse<T>；按需）
├── config/                      # 静态配置与环境变量校验（env.ts、导航菜单；按需）
└── assets/                      # 本地静态资源（按需）
```

> 单域裁剪：全项目仅单一业务域时，可省略 `features/*/api/`，在顶层建 `src/api/` 集中存放请求与 Query 封装。

### 3. 数据流、错误边界与隐性约定

```text
路由与数据流（无外部契约时默认解包 {code, message, data}；已有契约从契约）：
  routes/_authenticated/orders.tsx (仅从 features/orders/index.ts 导入页面与 queryOptions)
    └── <OrdersPage> (features/orders/components/orders-page.tsx)
          ├── useOrdersQuery() (features/orders/api/get-orders.ts)
          │     ├── apiClient.get() (lib/api-client.ts)
          │     │     ├── 附带鉴权头、提取响应头 X-Trace-Id
          │     │     └── 校验 body.code === "SUCCESS"（失败抛 ApiError{code, message, traceId}）
          │     └── orderListSchema.parse(data) (features/orders/model.ts)
          └── <DataTable> (components/data-table.tsx 或 components/custom/ -> components/ui/)

错误边界与会话清理：
  ApiError (types/api-error.ts，零框架)
    ├── 401 响应   ──▶ api-client 调用 auth-store.logout() -> 清凭证 + queryClient.clear()
    │                   └── _authenticated 的 beforeLoad 监测未登录并重定向登录页（防 lib -> router -> routes 环）
    ├── 业务/网络错 ──▶ query-client.ts 全局 onError 弹 Toaster（单处静默经 meta 覆盖）
    └── 渲染期异常  ──▶ routes/__root.tsx 的 errorComponent（或 React ErrorBoundary）兜底
```

- **登录防环**：登录请求放 `features/auth/api/`，成功后写入 `stores/auth-store.ts`，保持 `features/auth/api -> lib/api-client & stores` 单向依赖。
- **文件命名**：`routes/` 遵循路由器约定（`__root.tsx`、`_authenticated/`、`$orderId.tsx`、`routeTree.gen.ts`）；其余 `.ts`/`.tsx` 统一 `kebab-case`，导出组件与类型用 `PascalCase`。

### 4. 前端代码形态对比示例（React）

```diff
 // src/features/orders/components/orders-page.tsx
 export function OrdersPage() {
-  // 反例：组件内裸调 fetch、手写 Token 头、useEffect 管服务端状态、裸字符串判断状态
-  const [orders, setOrders] = useState<any[]>([]);
-  useEffect(() => {
-    fetch("/api/orders", { headers: { Authorization: token } })
-      .then((r) => r.json())
-      .then((res) => setOrders(res.data));
-  }, []);
-  const canCancel = (o: any) => o.status === "PENDING";

+  // 正例：消费同域 Query / Mutation Hook 与 model.ts 中的强类型规则
+  const { data: orders = [], isLoading, error } = useOrdersQuery();
+  const { mutate: cancelOrder } = useCancelOrderMutation();
+  if (isLoading) return <OrdersSkeleton />;
+  if (error) return <OrdersError error={error} />;
+  return <OrderTable items={orders} canCancel={canCancelOrder} onCancel={cancelOrder} />;
 }
```

## 二、Node / TypeScript 后端服务（`modules/` + 展平横切）

业务域收拢在 `src/modules/` 下按界限上下文垂直分包（内部四层同构，由 `index.ts` 暴露门面）；横切与无框架公共区展平在 `src/` 根目录。

### 1. 后端目录结构与依赖边界示例（以 `orders`/`inventory` 域为例）

```text
src/
├── bootstrap.ts                 # 集中装配：依赖注入、中间件、全局异常拦截器、路由挂载
│
├── modules/                     # 【1. 业务区】跨模块仅通过对方 index.ts (application 门面) 协作
│   ├── orders/
│   │   ├── index.ts             # 仅导出 application 门面与公开事件类型
│   │   ├── interfaces/          # HTTP 路由/Controller + 请求响应校验 Schema（如 Zod/Valibot）
│   │   ├── application/         # UseCase 用例编排、事务边界、Command/Query
│   │   ├── domain/              # 聚合根、值对象、状态枚举、OrderErrorCode、Repository 接口
│   │   └── infrastructure/      # 持久层仓储实现（如 Drizzle/Prisma/SQL）与外部适配
│   └── inventory/
│       ├── index.ts
│       ├── interfaces/
│       ├── application/
│       ├── domain/
│       └── infrastructure/
│
├── config/                      # 【2. 带框架横切区】环境变量、OpenAPI、日志、DB 连接配置
├── middlewares/                 # traceMiddleware (写 X-Trace-Id 响应头)、authMiddleware
├── persistence/                 # 公共事务包装、数据库基建（cron/、mq/ 按需同级展开）
│
├── exceptions/                  # 【3. 异常体系（纯语义层与框架拦截器分离）】
│   ├── business-error.ts        # [无框架] ErrorCode 接口、BaseErrorCode、唯一默认 BusinessError
│   └── handler/                 # [带框架] 全局异常拦截中间件（无外部契约默认 HTTP 200 + ApiResponse 失败体）
│
├── types/                       # 【4. 无框架公共类型】
│   ├── enums/                   # 跨模块公共枚举
│   ├── vo/                      # Branded ID、时间区间等不可变值对象
│   └── dto/                     # ApiResponse<T>、PageQuery、PageResult
└── utils/                       # 【5. 无框架纯工具】纯无状态通用函数
```

### 2. 统一响应与 `BusinessError` 代码示例

具体业务错误码按项目契约调整（以下以 `orders` 域为例）：

```ts
// 1. src/types/dto/api-response.ts（零框架依赖）
export interface ApiResponse<T> {
  readonly code: string;
  readonly message: string;
  readonly data: T | null;
}

export const ApiResponse = {
  ok<T>(data: T): ApiResponse<T> {
    return { code: "SUCCESS", message: "success", data };
  },
  fail(code: string, message: string): ApiResponse<null> {
    return { code, message, data: null };
  },
};

// 2. src/exceptions/business-error.ts（零框架依赖）
export interface ErrorCode {
  readonly code: string;
  readonly defaultMessage: string;
}

export const BaseErrorCode = {
  SUCCESS: { code: "SUCCESS", defaultMessage: "success" },
  COMMON_PARAM_INVALID: { code: "COMMON.PARAM.INVALID", defaultMessage: "请求参数不合法" },
  AUTH_UNAUTHENTICATED: { code: "AUTH.UNAUTHENTICATED", defaultMessage: "未登录或身份凭证无效" },
  AUTH_FORBIDDEN: { code: "AUTH.FORBIDDEN", defaultMessage: "无权限执行该操作" },
  COMMON_RESOURCE_NOT_FOUND: { code: "COMMON.RESOURCE.NOT_FOUND", defaultMessage: "请求的资源不存在" },
  COMMON_SYSTEM_ERROR: { code: "COMMON.SYSTEM.ERROR", defaultMessage: "系统繁忙，请稍后重试" },
} as const satisfies Record<string, ErrorCode>;

export class BusinessError extends Error {
  public readonly errorCode: ErrorCode;

  constructor(errorCode: ErrorCode, message = errorCode.defaultMessage) {
    super(message);
    this.errorCode = errorCode;
    this.name = "BusinessError";
  }
}

// 3. src/modules/orders/domain/enums/order-error-code.ts（业务域错误码示例）
export const OrderErrorCode = {
  ORDER_INVALID: { code: "ORDER.INVALID", defaultMessage: "订单参数或状态无效" },
  ORDER_NOT_FOUND: { code: "ORDER.NOT_FOUND", defaultMessage: "订单不存在" },
  ORDER_CANCEL_ALREADY_PAID: { code: "ORDER.CANCEL.ALREADY_PAID", defaultMessage: "已支付订单不可取消" },
} as const satisfies Record<string, ErrorCode>;
```

## 三、机械护栏：Linter + dependency-cruiser

### 1. 结构约束规则示例（ESLint Flat Config）

沿用项目既有 Linter（ESLint、Biome、Oxlint）。若基础配置已声明 `no-restricted-*`，合并时将原有选项并入同一规则对象（Flat Config 同名规则直接覆盖）。本地模块路径边界交由下方 `dependency-cruiser` 拦截：

```js
// 合并到既有 eslint.config.{mjs,ts} 的规则片段示例
const NO_DIRECT_HTTP_MSG = "展示组件禁止直接发起网络请求，请经同域 api/ 封装访问。";

const architectureRules = [
  {
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/components/ui/**", "src/api/generated/**", "**/routeTree.gen.ts"],
    rules: {
      "max-lines": ["error", { max: 350, skipBlankLines: true, skipComments: true }],
    },
  },
  // 前端启用：限制展示组件调用全局 fetch 或第三方 HTTP 包
  {
    files: ["src/components/**/*.{ts,tsx}", "src/features/*/components/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-globals": ["error", { name: "fetch", message: NO_DIRECT_HTTP_MSG }],
      "no-restricted-properties": [
        "error",
        { object: "window", property: "fetch", message: NO_DIRECT_HTTP_MSG },
        { object: "globalThis", property: "fetch", message: NO_DIRECT_HTTP_MSG },
      ],
      "no-restricted-imports": [
        "error",
        {
          paths: [
            { name: "axios", message: NO_DIRECT_HTTP_MSG },
            { name: "ky", message: NO_DIRECT_HTTP_MSG },
          ],
        },
      ],
    },
  },
];
```

### 2. dependency-cruiser 依赖红线示例

安装依赖并生成非交互基座配置（保留 `options.tsConfig`、`doNotFollow` 与 `not-to-unresolvable`）：

```bash
bun add -D dependency-cruiser && bunx depcruise --init oneshot
```

> Vite 根 `tsconfig.json` 通常是仅含 `references` 的 solution-style 文件，不含 `paths`。确认 `.dependency-cruiser.cjs` 的 `options.tsConfig.fileName` 指向含 `paths` 的 `tsconfig.app.json`（或主 tsconfig），否则 `@/` 解析失败会让路径规则静默假绿。Monorepo 在各子包目录分别执行，或按包根改写 `^src/` 前缀。

按项目形态（前端或后端）裁剪下方 `forbidden` 规则合并进配置：

```text
前端规则：
  [F1] api / components / hooks / lib / stores / types / config  ──✕──▶ features / routes / pages
  [F2] components/ui/                                            ──✕──▶ components/(非 ui) · stores/ · lib/(api-client|query-client)
  [F3] types/ · lib/utils(.ts|/)                                 ──✕──▶ api / components / hooks / stores / config / routes / pages / features / lib/(api-client|query-client)
  [F4] features/                                                 ──✕──▶ routes / pages
  [F5] routes / pages / features/<A>/                            ──✕──▶ features/<B>/* (仅允许 features/<B>/index)
  [F6] features/*/(schemas|model)                                ──✕──▶ UI / hooks / stores / config / routes / api / api-client / react / @tanstack / zustand / axios / ky
  [F7] components/** · features/*/components/**                  ──✕──▶ lib/api-client（全局 components/** 同时 ──✕──▶ src/api/）
  [F8] src/**                                                    ──✕──▶ 循环依赖（覆盖 features 环与 stores <-> api-client 环）

后端规则：
  [B1] modules/*/domain/               ──✕──▶ interfaces / application / infrastructure / 横切区 / Web 与 ORM 外部包
  [B2] types / utils / business-error  ──✕──▶ modules / 横切区
  [B3] modules/*/infrastructure/       ──✕──▶ modules/*/interfaces/
  [B4] modules/*/interfaces/           ──✕──▶ domain/repository / infrastructure / persistence
  [B5] modules/<A>/                    ──✕──▶ modules/<B>/(interfaces|domain|infrastructure)/ 且无循环依赖
```

```js
// 合并到 .dependency-cruiser.cjs 的 forbidden 数组片段示例（按项目形态裁剪前端或后端段）
const forbidden = [
  // --- 前端规则（Vite SPA） ---
  {
    name: "shared-layers-must-not-depend-on-features-or-routes",
    severity: "error",
    from: { path: "^src/(api|components|hooks|lib|stores|types|config)/" },
    to: { path: "^src/(features|routes|pages)/" },
  },
  {
    name: "ui-primitives-must-stay-isolated",
    severity: "error",
    from: { path: "^src/components/ui/" },
    to: {
      path: "^src/(components/|stores/|lib/(api-client|query-client)(\\.|/))",
      pathNot: "^src/components/ui/",
    },
  },
  {
    name: "pure-frontend-types-and-utils-must-stay-independent",
    severity: "error",
    from: { path: "^src/(types/|lib/utils(\\.ts$|/))" },
    to: {
      path: "^src/(api|components|hooks|stores|config|routes|pages|features)/|^src/lib/(api-client|query-client)(\\.|/)",
    },
  },
  {
    name: "features-must-not-depend-on-routes",
    severity: "error",
    from: { path: "^src/features/" },
    to: { path: "^src/(routes|pages)/" },
  },
  {
    // 前端门面兼容 .ts/.tsx，后端固定 .ts
    name: "no-route-into-feature-internals",
    severity: "error",
    from: { path: "^src/(routes|pages)/" },
    to: {
      path: "^src/features/[^/]+/",
      pathNot: "^src/features/[^/]+/index\\.tsx?$",
    },
  },
  {
    name: "no-cross-feature-internals",
    severity: "error",
    from: { path: "^src/features/([^/]+)/" },
    to: {
      path: "^src/features/[^/]+/",
      pathNot: ["^src/features/$1/", "^src/features/[^/]+/index\\.tsx?$"],
    },
  },
  {
    name: "feature-model-must-stay-pure",
    severity: "error",
    from: { path: "^src/features/[^/]+/(schemas|model)(\\.ts$|/)" },
    to: {
      path: "^src/(api|components|hooks|stores|config|routes|pages)/|^src/lib/(api-client|query-client)(\\.|/)|^src/features/[^/]+/(api|components)(/|\\.tsx?$)|^node_modules/(react|react-dom|@tanstack|zustand|axios|ky)(/|$)",
    },
  },
  {
    name: "ui-components-must-not-import-api-client",
    severity: "error",
    from: { path: "^src/(components/|features/[^/]+/components/)" },
    to: { path: "^src/lib/api-client(\\.|/)" },
  },
  {
    name: "shared-components-must-not-import-api",
    severity: "error",
    from: { path: "^src/components/" },
    to: { path: "^src/api/" },
  },
  {
    name: "no-src-cycles",
    severity: "error",
    from: { path: "^src/" },
    to: { circular: true },
  },
  // --- 后端规则（Node / TS 服务） ---
  {
    name: "domain-must-not-depend-on-outer-layers-or-framework",
    severity: "error",
    from: { path: "^src/modules/[^/]+/domain/" },
    to: {
      path: "^src/(modules/[^/]+/(interfaces|application|infrastructure)|config|middlewares|persistence|exceptions/handler)/",
    },
  },
  {
    // 按项目实际 Web / ORM 框架包名裁剪
    name: "domain-must-not-depend-on-external-frameworks",
    severity: "error",
    from: { path: "^src/modules/[^/]+/domain/" },
    to: {
      path: "^node_modules/(express|hono|fastify|@nestjs|drizzle-orm|@prisma/client|typeorm)(/|$)",
    },
  },
  {
    name: "pure-types-utils-exceptions-must-stay-independent",
    severity: "error",
    from: { path: "^src/(types/|utils/|exceptions/[^/]+\\.ts$)" },
    to: { path: "^src/(modules|config|middlewares|persistence|exceptions/handler)/" },
  },
  {
    name: "infrastructure-must-not-depend-on-interfaces",
    severity: "error",
    from: { path: "^src/modules/[^/]+/infrastructure/" },
    to: { path: "^src/modules/[^/]+/interfaces/" },
  },
  {
    name: "interfaces-must-not-depend-on-repositories-or-persistence",
    severity: "error",
    from: { path: "^src/modules/[^/]+/interfaces/" },
    to: { path: "^src/(modules/[^/]+/(domain/repository|infrastructure)|persistence)/" },
  },
  {
    name: "no-cross-module-internals",
    severity: "error",
    from: { path: "^src/modules/([^/]+)/" },
    to: {
      path: "^src/modules/[^/]+/",
      pathNot: ["^src/modules/$1/", "^src/modules/[^/]+/index\\.ts$"],
    },
  },
  {
    name: "no-module-cycles",
    severity: "error",
    from: { path: "^src/modules/" },
    to: { circular: true },
  },
];
```

## 四、验证命令

在 `package.json` 的 `scripts` 中挂载 `"lint:arch": "depcruise src --config .dependency-cruiser.cjs"`（沿用项目既有包管理器与测试框架，全新项目默认 `bun` 与 `Vitest`；无构建产物时以 `tsc --noEmit` 替代 `build`）：

```bash
bun run lint && bun run lint:arch && bun run build && bun run test
```
