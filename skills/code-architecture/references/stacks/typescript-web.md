# TypeScript（前端 Web / Node 后端）代码架构落地方案

按前端 Web 应用与 Node/TS 后端服务分别组织目录与护栏（通用原则见 [architecture-principles.md](../architecture-principles.md)，Node 后端四层细则见 [ddd-guide.md](../ddd-guide.md)）。

## 一、前端 Web 应用（`app / features / shared`）

包含登录态、多视图状态或异步请求的前端应用，按职责拆分为应用壳（`app/`）、业务特征域（`features/`）与无业务共享内核（`shared/`），避免把路由、请求、鉴权与业务视图堆进单一入口组件（如 `App.tsx`）。若使用 Next.js、Nuxt、Remix 等带目录约定的元框架，保留框架自身路由目录，将 `features/` 与 `shared/` 按同等边界规则并置。

### 1. 前端目录结构与调用链示例（以 React SPA 与 `orders` 域为例）

其他前端框架将 `hooks/` 替换为对应形态（如 Vue 的 `composables/`）；存在账号切换或竞态请求时，优先使用项目既定数据请求库（如 TanStack Query / SWR）的取消与缓存隔离机制，或统一会话请求守卫丢弃在途旧响应。

```text
src/
├── main.tsx
├── app/                         # 应用壳与会话底座：路由表、全局 Provider、登录态管理
│   └── session/
│       └── sessionStore.ts      # 登录态、Token、登出与缓存清理
├── shared/                      # 零业务耦合共享内核（不反向 import features/*）
│   ├── api/client.ts            # 统一 HTTP 客户端（读 X-Trace-Id 响应头；按项目接口契约解包响应）
│   ├── ui/                      # 通用基础 UI 组件
│   └── utils/                   # 纯无状态格式化/时间工具
└── features/                    # 业务特征域：按业务垂直分包，跨 feature 仅经 index.ts 导出
    └── orders/
        ├── index.ts             # 对外唯一导出入口
        ├── api.ts               # 调用 shared/api/client 并按需做响应结构校验（如 Zod/Valibot 或契约生成类型）
        ├── model.ts             # 领域类型、状态枚举与纯派生计算函数
        ├── hooks/               # useOrders.ts（串联 api.ts 与异步/缓存状态）
        └── components/          # 纯渲染与交互组件（不直接发裸网络请求）
```

```text
前端数据流向示例（无外部既定契约时默认解包 {code, message, data}；已有接口契约时从契约）：
  <OrderListPage> (features/orders/components/)
    └── useOrders() (features/orders/hooks/)
          └── fetchOrders() (features/orders/api.ts)
                ├── httpClient.get() (shared/api/client.ts)
                │     ├── 提取响应头 X-Trace-Id
                │     └── 校验 body.code === "SUCCESS"（失败转统一业务错误提示）
                └── 按项目校验方案解析业务载荷（如 OrderListSchema.parse(body.data)）
```

### 2. 前端代码形态对比示例（以 React 为例）

```diff
 // features/orders/components/OrderList.tsx
 export function OrderList() {
-  // 反例：组件内直接裸调 fetch、手写 Token 头、无结构校验
-  useEffect(() => {
-    fetch("/api/orders", { headers: { Authorization: token } })
-      .then(r => r.json())
-      .then(res => setOrders(res.data));
-  }, []);

+  // 正例：组件只消费同域 hook 与纯模型函数
+  const { orders, isLoading, error, cancelOrder } = useOrders();
+  return <OrderTable items={orders} onCancel={cancelOrder} />;
 }
```

## 二、Node / TypeScript 后端服务（`modules/` + 展平横切）

业务域收拢在 `src/modules/` 下按界限上下文垂直分包（内部四层同构，由 `index.ts` 暴露对外门面）；非业务横切与无框架公共类型展平在 `src/` 根目录。

### 1. 后端目录结构与依赖边界示例（以 `orders`/`inventory` 域为例）

```text
src/
├── bootstrap.ts                 # 集中装配：依赖注入、中间件、全局异常拦截器、路由挂载
│
├── modules/                     # 【1. 业务区】唯一业务入口，跨模块仅通过对方 index.ts (application 门面) 协作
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
│   └── handler/                 # [带框架] 全局异常拦截中间件（无外部契约时默认返回 HTTP 200 + ApiResponse 失败体，已有契约从契约）
│
├── types/                       # 【4. 无框架公共类型】
│   ├── enums/                   # 跨模块公共枚举
│   ├── vo/                      # Branded ID、时间区间等不可变值对象
│   └── dto/                     # ApiResponse<T>、PageQuery、PageResult
└── utils/                       # 【5. 无框架纯工具】纯无状态通用函数
```

### 2. 统一响应与 `BusinessError` 代码示例

以下为代码形态示例，具体业务错误码（以 `orders` 域为例）按项目实际契约调整：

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

### 1. 结构约束规则示例（以 ESLint Flat Config 为例）

沿用项目既有 Linter（如 ESLint、Biome、Oxlint）；全新项目由脚手架或 `eslint --init` 生成基础配置，再合并以下结构规则片段（路径、扩展名与受限网络客户端如 `fetch`/`axios` 按项目实际替换）：

```js
// 合并到既有 eslint.config.{mjs,ts} 的规则片段示例
const architectureRules = [
  {
    files: ["src/**/*.{ts,tsx}"],
    rules: {
      "max-lines": ["error", { max: 350, skipBlankLines: true, skipComments: true }],
    },
  },
  // 前端项目按需启用：禁止展示组件直接发裸网络请求（如使用 axios 等库，同步加 no-restricted-imports）
  {
    files: ["src/features/*/components/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-globals": [
        "error",
        { name: "fetch", message: "展示组件禁止直接发起网络请求，请经同域数据层与共享客户端访问。" },
      ],
    },
  },
];
```

### 2. dependency-cruiser 依赖红线示例

先执行 `npx depcruise --init`（或等价包管理器命令）生成包含 `options.tsConfig` 与 `doNotFollow` 的基座配置，再将以下 `forbidden` 规则片段按项目实际根目录、横切目录名与文件后缀裁剪后合并入 `forbidden` 数组：

```text
后端规则：
  [1] modules/*/domain/               ──✕──▶ interfaces / application / infrastructure / 带框架横切区
  [2] types / utils / business-error  ──✕──▶ modules / 带框架横切区
  [3] modules/*/infrastructure/       ──✕──▶ modules/*/interfaces/
  [4] modules/*/interfaces/           ──✕──▶ domain/repository / infrastructure / persistence
  [5] modules/<A>/                    ──✕──▶ modules/<B>/(interfaces|domain|infrastructure)/ 且无循环依赖

前端规则：
  [6] shared/                         ──✕──▶ features/
  [7] features/<A>/                   ──✕──▶ features/<B>/* (仅允许 features/<B>/index)
```

```js
// 合并到 depcruise --init 生成配置的 forbidden 数组片段示例
const forbidden = [
  // --- 后端规则示例（Node / TS 服务） ---
  {
    name: "domain-must-not-depend-on-outer-layers-or-framework",
    severity: "error",
    from: { path: "^src/modules/[^/]+/domain/" },
    to: {
      path: "^src/(modules/[^/]+/(interfaces|application|infrastructure)|config|middlewares|persistence|exceptions/handler)/",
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
  // --- 前端规则示例（Web 应用） ---
  {
    name: "shared-must-not-depend-on-features",
    severity: "error",
    from: { path: "^src/shared/" },
    to: { path: "^src/features/" },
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
];
```

## 四、验证命令

将 `dependency-cruiser` 挂入项目 `lint` 或独立脚本（如 `lint:arch`），沿用目标项目既有包管理器（新项目默认 `bun`），无构建产物时以类型检查（如 `tsc --noEmit`）替代 `build`。以下为默认脚本名示例：

```bash
bun run lint && bun run lint:arch && bun run build && bun run test
```
