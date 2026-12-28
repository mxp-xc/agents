# TypeScript 机械架构护栏

统一覆盖全栈 Web、前端 SPA、独立 Node/TS 后端与 Workspace Monorepo。仅按项目实际存在的半区裁剪规则。

## 一、双级验证脚本与 `red-green` 探针

`package.json` 的 `scripts`（Vite solution-style `tsconfig.json` 用 `tsrs -p tsconfig.app.json --noEmit`；Project References 用 `tsrs -b --noEmit`）：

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
bun run build                                    # 有构建产物时
bunx sherif                                      # Workspace Monorepo
bunx drizzle-kit check && bunx drizzle-kit generate
```

**`red-green` 探针**：在受保护边界植入使用项目主别名的临时越界导入（如在 `src/modules/orders/services/` 导入 `hono` 或另一模块的 `tables/`，或前端跨 feature 导入内部文件）→ 跑 `bun run lint:arch` 确认报红并打印 `comment` → 撤销并复跑全绿。

## 二、Oxlint 最小配置

- `plugins` 会覆盖默认插件集，须保留 `"oxc"`；`options.typeAware` 仅写在根配置，全量类型检查走独立 `typecheck` 脚本（避免 `typeCheck: true` 跳过 `ignorePatterns`）；纯 Bun 无 Node 环境改用 `.oxlintrc.json`。

```ts
// oxlint.config.ts（含前端时 plugins 加 "react"）
import { defineConfig } from "oxlint";

export default defineConfig({
  plugins: ["oxc", "typescript", "unicorn", "import"],
  categories: { correctness: "error" },
  options: { typeAware: true },
  ignorePatterns: [
    "dist/**",
    ".next/**",
    "drizzle/**",
    "src/api/generated/**",
    "**/routeTree.gen.ts",
  ],
  rules: { "typescript/no-floating-promises": "error" },
});
```

## 三、`dependency-cruiser` 核心依赖红线

执行 `bunx depcruise --init oneshot` 生成基座（**保留生成的 `options.tsConfig`、`doNotFollow` 与 `not-to-unresolvable`，不要整文件覆盖**），将下方常量放在 `/** @type ... */` **上方**后合并 `forbidden` 数组：

**防假绿必查（3 条）**：

1. **未装 `typescript` 会扫描 `0 modules` 静默退出 `0`**；早于 `.tsx` 创建初始化会漏 `.tsx` 扩展名（删配置重跑 init）。
2. **Vite solution-style `tsconfig.json`**：将 `options.tsConfig.fileName` 指向含 `paths` 的 `tsconfig.app.json`；`not-to-dev-dep` 误报 `.d.ts` 时豁免 `"[.]d[.]ts$"`；用 `node:async_hooks` 时移除 `no-deprecated-core` 对 `^async_hooks$` 误报。
3. **跨包与存量基线**：外部包正则统一写 `(^|/)node_modules/`（兼容 `bun`/`pnpm`）；辅助常量须置于 `/** @type ... */` 上方（防 `oxlint` 误报）；存量分批重整用 `bunx depcruise-baseline src --config .dependency-cruiser.cjs` 并加 `--ignore-known`。

```js
// 置于 /** @type {import('dependency-cruiser').IConfiguration} */ 上方
const ROUTES_DIR = "(?:app|routes|pages)";
const WEB_PKGS = "(^|/)node_modules/(express|hono|@hono|fastify|@nestjs)(/|$)";
const ORM_PKGS = "(^|/)node_modules/(drizzle-orm|@prisma/client|typeorm)(/|$)";

const forbidden = [
  // ── 服务端与通用核心边界（5 条 + 防环） ──
  {
    name: "no-cross-module-internals",
    comment: "跨模块仅可从 src/modules/<target>/index.ts 公开门面导入。",
    severity: "error",
    from: { path: "^src/modules/([^/]+)/" },
    to: {
      path: "^src/modules/[^/]+/",
      pathNot: ["^src/modules/$1/", "^src/modules/[^/]+/index\\.ts$"],
    },
  },
  {
    name: "entrypoints-use-module-facade",
    comment:
      "server / cli / workers 与顶层路由仅可从 src/modules/<target>/index.ts 或模块 routes 导入。",
    severity: "error",
    from: { path: `^src/(server|workers?|cli|${ROUTES_DIR})(\\.ts$|/)` },
    to: {
      path: "^src/modules/[^/]+/",
      pathNot: "^src/modules/[^/]+/(index\\.ts$|routes?(\\.ts$|/))",
    },
  },
  {
    name: "module-index-no-persistence",
    comment: "模块门面 index.ts 禁导出 tables/repositories。",
    severity: "error",
    from: { path: "^src/modules/[^/]+/index\\.ts$" },
    to: { path: "^src/modules/[^/]+/(tables?|repos?|repositories)(\\.ts$|/)" },
  },
  {
    name: "routes-no-tables-or-orm",
    comment:
      "路由禁直触模块 tables、repositories 或 ORM（允许透传 persistence 会话句柄与 import type）。",
    severity: "error",
    from: { path: `^src/(modules/[^/]+/routes?(\\.ts$|/)|${ROUTES_DIR}/)` },
    to: {
      path: `^src/modules/[^/]+/(tables?|repos?|repositories)(\\.ts$|/)|${ORM_PKGS}`,
      preCompilationOnly: false,
    },
  },
  {
    name: "business-and-clients-no-web",
    comment: "模块业务层与 clients 禁反向依赖 routes、middlewares、handlers 或 Web 框架。",
    severity: "error",
    from: {
      path: "^src/(modules/[^/]+/(services?|contracts?|rules?|repos?|repositories|tables?)|clients)(\\.ts$|/)",
    },
    to: {
      path: `^src/(modules/[^/]+/routes?(\\.ts$|/)|(middlewares|handlers)(\\.ts$|/))|${WEB_PKGS}`,
    },
  },
  {
    name: "infra-and-common-no-business",
    comment: "根包基础设施与公共区禁反向依赖 modules/ 或 features/。",
    severity: "error",
    from: {
      path: "^src/(config|security|middlewares|handlers|persistence|observability|clients|errors|types|utils|lib/utils)(\\.ts$|/)",
    },
    to: { path: "^src/(modules|features)/" },
  },
  {
    name: "no-runtime-cycles",
    comment: "禁止运行时循环依赖，请下沉共享类型或改用事件解耦。",
    severity: "error",
    from: { path: "^src/" },
    to: { circular: true, preCompilationOnly: false },
  },

  // ── 全栈 / 前端半区按需追加（纯后端项目删去以下 2 条） ──
  {
    name: "no-client-into-server",
    comment: "客户端半区禁导入服务端模块、基建或 *.server.ts。",
    severity: "error",
    from: { path: "^src/(features|components|hooks|stores|lib)/" },
    to: {
      path: "^src/(modules|security|middlewares|handlers|persistence|observability|clients)(\\.ts$|/)|\\.server\\.ts$",
    },
  },
  {
    name: "no-route-or-cross-feature-internals",
    comment: "路由与跨业务域仅可从 features/<target>/index.ts(x) 导入。",
    severity: "error",
    from: { path: `^src/(?:${ROUTES_DIR}/|features/([^/]+)/)` },
    to: {
      path: "^src/features/[^/]+/",
      pathNot: ["^src/features/$1/", "^src/features/[^/]+/index\\.tsx?$"],
    },
  },
];
```
