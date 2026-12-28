# TypeScript 机械架构护栏

按项目实际存在的半区裁剪规则；Workspace Monorepo 在各子包独立跑 `depcruise src`，根上按需补 1 条 `apps/([^/]+)/` 禁运行时互引其他 `apps/`。

## 一、双级验证与 `red-green` 探针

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

- **内循环**：`bun run check`（每次改码必跑；含 PGlite 内存真 PG 迁移与离线单测）
- **外循环**：按需执行 `bun run build`、`bunx sherif`（Monorepo）、`bunx drizzle-kit check && bunx drizzle-kit generate`
- **`red-green` 探针**：在受保护边界用项目主别名插入临时越界导入（如 `services/` 导入 `hono` 或跨模块 `tables/`，或前端跨 feature 导入内部文件）→ 跑 `bun run lint:arch` 确认报红并输出 `comment` → 撤销复绿。

## 二、Oxlint 最小配置

`plugins` 须保留 `"oxc"`；`options.typeAware: true` 仅写根配置且需配套 `oxlint-tsgolint`/`tsrs`（沿用 `tsc` 仓库勿盲开），全量类型检查走 `typecheck` 脚本；纯 Bun 无 Node 环境改用 `.oxlintrc.json`。

```ts
// oxlint.config.ts（含前端时 plugins 加 "react"）
import { defineConfig } from "oxlint";

export default defineConfig({
  plugins: ["oxc", "typescript", "unicorn", "import"],
  categories: { correctness: "error" },
  options: { typeAware: true },
  ignorePatterns: ["node_modules/**", "dist/**", ".next/**", "drizzle/**", "**/routeTree.gen.ts"],
  rules: { "typescript/no-floating-promises": "error" },
});
```

## 三、`dependency-cruiser` 核心红线

执行 `bunx depcruise --init oneshot` 生成基座（**保留生成的 `options.tsConfig`、`doNotFollow` 与 `not-to-unresolvable`**），将常量放 `/** @type ... */` **上方**（防 `oxlint` 误报）并合并下方 `forbidden`；存量分批重整用 `depcruise-baseline` 加 `--ignore-known`。

**防假绿必查（3 条）**：

1. **`tsPreCompilationDeps` 必须改为 `"specify"`**：默认 `true` 不标记 `preCompilationOnly`，会导致所有 `preCompilationOnly: false` 规则永久假绿。
2. **未装 `typescript` 会扫 `0 modules` 静默退出 `0`**；早于 `.tsx` 创建初始化会漏 `.tsx`（删配置重跑 init）。
3. **Vite solution-style `tsconfig.json`**：将 `options.tsConfig.fileName` 指向含 `paths` 的 `tsconfig.app.json`；外部包正则写 `(^|/)node_modules/`（兼容 `bun`/`pnpm`）；`not-to-dev-dep` 误报 `.d.ts` 时豁免 `"[.]d[.]ts$"`，用 `node:async_hooks` 时移除 `no-deprecated-core` 对 `^async_hooks$` 误报。

```js
// 置于 /** @type {import('dependency-cruiser').IConfiguration} */ 上方
const ROUTES = "(?:app|routes|pages)";
const WEB_PKGS = "(^|/)node_modules/(express|hono|@hono|fastify|@nestjs)(/|$)";
const ORM_PKGS = "(^|/)node_modules/(drizzle-orm|@prisma/client|typeorm)(/|$)";

const forbidden = [
  {
    name: "no-cross-module-internals",
    comment: "跨模块仅可从 modules/<target>/index.ts 公开门面导入。",
    severity: "error",
    from: { path: "^src/modules/([^/]+)/" },
    to: {
      path: "^src/modules/[^/]+/",
      pathNot: ["^src/modules/$1/", "^src/modules/[^/]+/index\\.ts$"],
    },
  },
  {
    name: "entrypoints-use-module-facade",
    comment: "server / cli / workers 与顶层路由仅可从 modules/<target>/index.ts 或 routes/ 导入。",
    severity: "error",
    from: { path: `^src/(server\\.ts$|workers/|cli/|${ROUTES}/)` },
    to: { path: "^src/modules/[^/]+/", pathNot: "^src/modules/[^/]+/(index\\.ts$|routes/)" },
  },
  {
    name: "facade-and-routes-no-persistence",
    comment:
      "模块门面 index.ts 与路由禁直触 tables/、repositories/ 或 ORM（允许 import type 与透传会话）。",
    severity: "error",
    from: { path: `^src/(modules/[^/]+/(index\\.ts$|routes/)|${ROUTES}/)` },
    to: {
      path: `^src/modules/[^/]+/(tables|repositories)/|${ORM_PKGS}`,
      preCompilationOnly: false,
    },
  },
  {
    name: "business-no-web",
    comment: "业务层与 clients/ 禁依赖 routes/、middlewares/、handlers/ 或 Web 框架。",
    severity: "error",
    from: { path: "^src/(modules/[^/]+/(services|contracts|rules|repositories|tables)/|clients/)" },
    to: { path: `^src/(modules/[^/]+/routes/|(middlewares|handlers)/)|${WEB_PKGS}` },
  },
  {
    name: "infra-and-shared-no-business",
    comment: "根包基础设施、公共区与前端共享层禁反向依赖 modules/、features/ 或路由壳。",
    severity: "error",
    from: {
      path: "^src/(config|security|middlewares|handlers|persistence|observability|clients|errors|types|utils|components|hooks|stores|lib|api)/",
    },
    to: { path: `^src/(modules|features|${ROUTES})/` },
  },
  {
    name: "no-runtime-cycles",
    comment: "禁止运行时循环依赖，请下沉共享类型或改用事件解耦。",
    severity: "error",
    from: { path: "^src/" },
    to: { circular: true, preCompilationOnly: false },
  },
  // ── 全栈 / 前端按需保留（纯后端删去以下 2 条） ──
  {
    name: "no-client-into-server",
    comment: "客户端半区禁导入服务端模块、基建或 *.server.ts。",
    severity: "error",
    from: { path: "^src/(features|components|hooks|stores|lib)/" },
    to: {
      path: "^src/(modules|security|middlewares|handlers|persistence|observability|clients)/|\\.server\\.ts$",
    },
  },
  {
    name: "no-cross-feature-internals",
    comment: "路由与跨业务域仅可从 features/<target>/index.ts(x) 导入。",
    severity: "error",
    from: { path: `^src/(?:${ROUTES}/|features/([^/]+)/)` },
    to: {
      path: "^src/features/[^/]+/",
      pathNot: ["^src/features/$1/", "^src/features/[^/]+/index\\.tsx?$"],
    },
  },
];
```
