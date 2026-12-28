# TypeScript 机械架构护栏

统一覆盖全栈 Web、前端 SPA、独立 Node/TS 后端与 Workspace Monorepo。按项目实际存在的半区（客户端 / 服务端）裁剪规则。

## 一、安装、双级验证脚本与 `red-green` 探针

```bash
bun add -D oxlint tsrs oxfmt typescript dependency-cruiser
# Workspace Monorepo 额外安装依赖一致性校验工具
bun add -D sherif
```

`package.json` 的 `scripts`（Vite solution-style `tsconfig.json` 用 `tsrs -p tsconfig.app.json --noEmit`；单 `tsconfig.json` 用 `tsrs --noEmit`；Project References 用 `tsrs -b --noEmit`）：

```json
{
  "scripts": {
    "lint": "oxlint",
    "typecheck": "tsrs --noEmit",
    "format": "oxfmt",
    "format:check": "oxfmt --check",
    "lint:arch": "depcruise src --config .dependency-cruiser.cjs --output-type err-long",
    "test": "vitest run",
    "check": "bun run lint && bun run typecheck && bun run format:check && bun run lint:arch && bun run test"
  }
}
```

```bash
# 1. 秒级无容器内循环（每次改码必跑；含 PGlite 内存真 PG 迁移与离线单测）
bun run check

# 2. 全量外循环（改表、改构建、Workspace 发版与交付前必跑）
bun run build                                                                          # 有构建产物时
bunx sherif                                                                            # Workspace Monorepo
bunx drizzle-kit check && bunx drizzle-kit generate && test -z "$(git status --porcelain -- drizzle/)"
```

**`red-green` 探针**：

1. 在任一受保护边界植入使用项目主别名的临时越界导入（如在 `src/modules/orders/services/` 导入 `hono` 或另一模块的 `tables/`，或在前端 `src/components/` 导入 `@/features/orders/models`）→ 跑 `bun run lint:arch` 确认报红并打印 `comment` → 撤销并复跑全绿。
2. 在 `src/` 任一业务文件植入临时类型错误 → 跑 `bun run typecheck` 确认报红 → 撤销并复跑全绿。

## 二、Oxlint + `tsrs` + Oxfmt 配置

- 安装 `tsrs` 后 Oxlint 自动启用类型感知；`options.typeAware` 仅写在根配置；全量类型检查由独立 `typecheck` 脚本执行，避免 `typeCheck: true` 跳过 `ignorePatterns`。
- `plugins` 会覆盖默认插件集，须保留 `"oxc"`；无前端代码时移除 `"react"` 插件与 `.oxfmtrc.json` 中的 `sortTailwindcss`；纯 Bun 无 Node 环境改用 `.oxlintrc.json`。

```ts
// oxlint.config.ts（纯后端移除 "react" 与组件 fetch override）
import { defineConfig } from "oxlint";

const NO_DIRECT_HTTP_MSG = "展示组件禁止直接发起网络请求，请经同域 api 封装访问。";
const NO_RAW_ENV_MSG = "禁止直读 process.env，请从 src/config/env.ts 导入已校验环境变量。";

export default defineConfig({
  plugins: ["oxc", "typescript", "react", "unicorn", "import"],
  categories: { correctness: "error" },
  options: { typeAware: true },
  ignorePatterns: [
    "dist/**",
    ".next/**",
    "drizzle/**",
    "src/api/generated/**",
    "**/routeTree.gen.ts",
  ],
  rules: {
    "typescript/no-floating-promises": "error",
    "typescript/no-explicit-any": "error",
    "typescript/ban-ts-comment": "error",
    "no-restricted-properties": [
      "error",
      { object: "process", property: "env", message: NO_RAW_ENV_MSG },
    ],
  },
  overrides: [
    {
      files: [
        "src/config/env*.ts",
        "**/*.test.{ts,tsx}",
        "**/vitest.config.ts",
        "**/drizzle.config.ts",
      ],
      rules: { "no-restricted-properties": "off" },
    },
    {
      files: ["src/components/**/*.{ts,tsx}", "src/features/*/components/**/*.{ts,tsx}"],
      rules: {
        "no-restricted-globals": ["error", { name: "fetch", message: NO_DIRECT_HTTP_MSG }],
      },
    },
  ],
});
```

```json
// .oxfmtrc.json（纯后端删除 sortTailwindcss）
{
  "$schema": "./node_modules/oxfmt/configuration_schema.json",
  "ignorePatterns": [
    "dist/**",
    ".next/**",
    "drizzle/**",
    "src/api/generated/**",
    "**/routeTree.gen.ts"
  ],
  "sortImports": {},
  "sortTailwindcss": {
    "stylesheet": "./src/index.css",
    "functions": ["cn", "clsx", "cva"]
  }
}
```

## 三、带修复提示的 `dependency-cruiser` 依赖红线

执行非交互初始化生成基座（**保留生成的 `options.tsConfig`、`doNotFollow` 与 `not-to-unresolvable`，不要整文件覆盖**），合并下方 `forbidden` 规则后运行格式化：

```bash
bunx depcruise --init oneshot
```

**防假绿陷阱与基线冻结（必查）**：

1. **先安装 `typescript`（确保与当前 `dependency-cruiser` 兼容）再跑 `--init oneshot`**：缺 `typescript` 会扫描 `0 modules` 静默退出 0；早于 `.tsx` 创建初始化会漏 `.tsx` 扩展名导致别名失效（删配置重跑 init，确认 `enhancedResolveOptions.extensions` 含 `.ts`/`.tsx`）。
2. **Solution-style `tsconfig.json` 与 `vite-env.d.ts`**：Vite 根 `tsconfig.json` 仅含 `references` 时，将 `.dependency-cruiser.cjs` 的 `options.tsConfig.fileName` 指向含 `paths` 的 `tsconfig.app.json`；`not-to-dev-dep` 误报 `.d.ts` 时在 `from.pathNot` 豁免 `"[.]d[.]ts$"`；使用 `node:async_hooks` 时移除默认 `no-deprecated-core` 对 `^async_hooks$` 的误报。
3. **外部包路径正则与 Monorepo / 存量基线**：统一写 `(^|/)node_modules/` 兼容 `bun`/`pnpm`；Monorepo 各子包分别校验（根级禁 `apps/A` 导 `apps/B`）；存量分批重整用 `bunx depcruise-baseline src --config .dependency-cruiser.cjs` 生成基线并加 `--ignore-known`。

```js
// 合并到 .dependency-cruiser.cjs 的 forbidden 数组（配合 --output-type err-long 打印修复提示 comment）
const ROUTES_DIR = "(app|routes|pages)";
const WEB_PKGS = "(^|/)node_modules/(express|hono|@hono|fastify|@nestjs)(/|$)";
const ORM_PKGS = "(^|/)node_modules/(drizzle-orm|@prisma/client|typeorm)(/|$)";
const UI_PKGS = "(^|/)node_modules/(react|react-dom|@tanstack|zustand|axios|ky)(/|$)";
const SERVER_INFRA =
  "^src/(config|security|middlewares|handlers|persistence|observability|clients)(\\.ts$|/)";

const forbidden = [
  // ── 通用与服务端模块边界（同时兼容目录与单文件槽位） ──
  {
    name: "no-cross-module-internals-or-tables",
    comment:
      "禁止跨模块直引内部文件或 tables。请从 src/modules/<target>/index.ts 公开门面导入，或改用事件解耦。",
    severity: "error",
    from: { path: "^src/modules/([^/]+)/" },
    to: {
      path: "^src/modules/[^/]+/",
      pathNot: ["^src/modules/$1/", "^src/modules/[^/]+/index\\.ts$"],
    },
  },
  {
    name: "entrypoints-must-use-module-index",
    comment:
      "cli / workers 与全栈顶层路由仅可从 src/modules/<target>/index.ts（或模块 routes）导入。",
    severity: "error",
    from: { path: `^src/(workers?|cli|${ROUTES_DIR})(\\.ts$|/)` },
    to: {
      path: "^src/modules/[^/]+/",
      pathNot: "^src/modules/[^/]+/(index\\.ts$|routes?(\\.ts$|/))",
    },
  },
  {
    name: "module-index-must-not-export-internals",
    comment: "模块公开门面 index.ts 禁导出 tables/repositories，仅导出服务门面、公开类型与事件。",
    severity: "error",
    from: { path: "^src/modules/[^/]+/index\\.ts$" },
    to: { path: "^src/modules/[^/]+/(tables?|repos?|repositories)(\\.ts$|/)" },
  },
  {
    name: "routes-must-not-touch-persistence",
    comment:
      "模块 routes 与顶层路由禁止绕过 services 直触 repositories、tables、persistence 或 ORM。",
    severity: "error",
    from: { path: `^src/(modules/[^/]+/routes?(\\.ts$|/)|${ROUTES_DIR}/)` },
    to: {
      path: `^src/(modules/[^/]+/(repos?|repositories|tables?)(\\.ts$|/)|persistence/)|${ORM_PKGS}`,
    },
  },
  {
    name: "server-business-and-clients-must-not-depend-on-web-layer",
    comment:
      "services / contracts / rules / repositories / tables / clients 禁止反向依赖 routes、middlewares、handlers 或 Web 框架。",
    severity: "error",
    from: {
      path: "^src/(modules/[^/]+/(services?|contracts?|rules?|repos?|repositories|tables?)|clients)(\\.ts$|/)",
    },
    to: {
      path: `^src/(modules/[^/]+/routes?(\\.ts$|/)|(middlewares|handlers)(\\.ts$|/))|${WEB_PKGS}`,
    },
  },
  {
    name: "contracts-and-rules-must-stay-pure",
    comment:
      "contracts / rules 须保持纯内存零 IO，禁止依赖 services、repositories、tables、ORM 或基础设施。",
    severity: "error",
    from: { path: "^src/modules/[^/]+/(contracts?|rules?)(\\.ts$|/)" },
    to: {
      path: `^src/modules/[^/]+/(routes?|services?|repos?|repositories|tables?)(\\.ts$|/)|${SERVER_INFRA}|${ORM_PKGS}`,
    },
  },
  {
    name: "server-infra-must-not-depend-on-modules",
    comment: "带框架服务端设施禁止反向依赖 src/modules/，请通过参数或接口反转依赖。",
    severity: "error",
    from: { path: SERVER_INFRA },
    to: { path: "^src/modules/" },
  },
  {
    name: "pure-common-must-stay-framework-free",
    comment: "src/{errors,types,utils} 与 src/lib/utils 须零外部框架与零业务依赖。",
    severity: "error",
    from: { path: "^src/(errors|types|utils|lib/utils)(\\.ts$|/)" },
    to: {
      path: `^src/(modules|features|${ROUTES_DIR}|components|hooks|stores|api)/|^src/lib/(api-client|query-client)(\\.|/)|${SERVER_INFRA}|${WEB_PKGS}|${ORM_PKGS}|${UI_PKGS}`,
    },
  },

  // ── 前端与全栈客户端半区边界（纯后端项目可删去此段） ──
  {
    name: "no-client-into-server",
    comment:
      "客户端半区（features/components/hooks/stores/lib）严禁导入服务端代码（modules/security/middlewares/handlers/persistence/observability/clients 及 *.server.ts）。",
    severity: "error",
    from: { path: "^src/(features|components|hooks|stores|lib)/" },
    to: {
      path: `^src/(modules|security|middlewares|handlers|persistence|observability|clients)(\\.ts$|/)|\\.server\\.ts$`,
    },
  },
  {
    name: "shared-ui-must-not-depend-on-features-or-routes",
    comment: "共享前端基础层禁止反向依赖 features 或路由层。",
    severity: "error",
    from: { path: "^src/(api|components|hooks|lib|stores|config)/" },
    to: { path: `^src/(features|${ROUTES_DIR})/` },
  },
  {
    name: "features-must-not-depend-on-routes",
    comment: "features 业务域禁反向依赖路由层，请由路由层注入回调或参数。",
    severity: "error",
    from: { path: "^src/features/" },
    to: { path: `^src/${ROUTES_DIR}/` },
  },
  {
    name: "no-route-or-cross-feature-internals",
    comment: "路由与跨业务域仅可从 features/<target>/index.ts 公开门面导入。",
    severity: "error",
    from: { path: `^src/(${ROUTES_DIR}/|features/([^/]+)/)` },
    to: {
      path: "^src/features/[^/]+/",
      pathNot: ["^src/features/$2/", "^src/features/[^/]+/index\\.tsx?$"],
    },
  },
  {
    name: "feature-models-must-stay-pure",
    comment: "feature 的 models 须保持纯数据与规则，禁依赖 UI、Hooks 或网络客户端。",
    severity: "error",
    from: { path: "^src/features/[^/]+/models?(\\.ts$|/)" },
    to: {
      path: `^src/(api|components|hooks|stores|${ROUTES_DIR})/|^src/lib/(api-client|query-client)(\\.|/)|^src/features/[^/]+/(api|components|hooks)(/|\\.tsx?$)|${UI_PKGS}`,
    },
  },
  {
    name: "components-must-not-bypass-feature-api",
    comment:
      "展示组件禁直连 api-client、query-client 或 src/api/，请经同域 features/<domain>/api Hooks 取数。",
    severity: "error",
    from: { path: "^src/(components/|features/[^/]+/components/)" },
    to: { path: "^src/(api/|lib/(api-client|query-client)(\\.|/))" },
  },
  {
    name: "no-src-cycles",
    comment: "禁止循环依赖，请下沉纯技术原语至 src/types 或改用事件解耦。",
    severity: "error",
    from: { path: "^src/" },
    to: { circular: true },
  },
];
```
