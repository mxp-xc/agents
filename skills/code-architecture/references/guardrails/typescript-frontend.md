# TypeScript 前端与全栈 Web 机械架构护栏

## 一、Oxlint + Oxfmt 配置

```bash
bun add -D oxlint tsrs oxfmt typescript dependency-cruiser
```

关键约束：
- 安装 `tsrs` 后 Oxlint 自动将其作为类型感知后端；`options.typeAware` 仅能写在根配置；全量类型检查交由第三节独立 `typecheck` 执行，避免 `typeCheck: true` 跳过 `ignorePatterns`。
- `plugins` 会覆盖默认插件集，须显式保留 `"oxc"`；`oxlint.config.ts` 需要 Node.js 解析，纯 Bun 且无 Node 环境改用 `.oxlintrc.json`。

```ts
// oxlint.config.ts
import { defineConfig } from "oxlint";

const NO_DIRECT_HTTP_MSG = "展示组件禁止直接发起网络请求，请经同域 api/ 封装访问。";

export default defineConfig({
  plugins: ["oxc", "typescript", "react", "unicorn", "import"],
  categories: { correctness: "error" },
  options: { typeAware: true },
  ignorePatterns: ["dist/**", ".next/**", "src/api/generated/**", "**/routeTree.gen.ts"],
  rules: {
    "max-lines": ["warn", { max: 350, skipBlankLines: true, skipComments: true }],
    "typescript/no-floating-promises": "error",
  },
  overrides: [
    // shadcn 原子组件豁免行数预警，保留其余 lint 与网络请求禁令
    { files: ["src/components/ui/**/*.{ts,tsx}"], rules: { "max-lines": "off" } },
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
  ],
});
```

```json
// .oxfmtrc.json
{
  "$schema": "./node_modules/oxfmt/configuration_schema.json",
  "ignorePatterns": ["dist/**", ".next/**", "src/api/generated/**", "**/routeTree.gen.ts"],
  "sortImports": {},
  "sortTailwindcss": {
    "stylesheet": "./src/index.css",
    "functions": ["cn", "clsx", "cva"]
  }
}
```

## 二、带修复提示的 `dependency-cruiser` 依赖红线

执行非交互初始化生成完整基座（**保留生成的 `options.tsConfig`、`doNotFollow` 与 `not-to-unresolvable`，不要整文件覆盖**），合并下方 `forbidden` 规则后运行 `bun run format` 对齐格式：

```bash
bunx depcruise --init oneshot
```

**防假绿陷阱与存量基线（必查）**：
1. **保留 `typescript` 且先于 `depcruise --init` 安装**：`dependency-cruiser` 依赖 `typescript` 编译器 API（版本满足 `>=2 <7 || >=7.1 <8`）；未安装时会扫描 `0 modules` 静默退出 0，若 `--init oneshot` 早于安装或 `.tsx` 创建执行，会生成 `extensions: []` 或缺失 `.tsx` 导致别名解析失效（删掉配置重跑 init，确认 `enhancedResolveOptions.extensions` 含 `.ts` 与 `.tsx`）。
2. **Solution-style `tsconfig.json` 与 `vite-env.d.ts`**：Vite 根 `tsconfig.json` 通常只含 `references` 不含 `paths`，必须将 `.dependency-cruiser.cjs` 的 `options.tsConfig.fileName` 指向含 `paths` 的 `tsconfig.app.json`（或主 tsconfig），否则 `@/` 路径解析失败导致规则静默假绿；若默认 `not-to-dev-dep` 误报 `src/vite-env.d.ts` 引用 `vite/client`，在 `not-to-dev-dep.from.pathNot` 豁免 `"[.]d[.]ts$"`（或改在 `tsconfig.app.json` 配 `"types": ["vite/client"]`）。
3. **外部包路径正则**：统一用 `(^|/)node_modules/` 而非 `^node_modules/`，兼容 `bun` isolated linker 与 `pnpm` 解析后的真实软链路径。
4. **Monorepo 与存量基线冻结**：Monorepo 在各子包目录分别配置并执行（跨 Workspace 契约由 `packages/contracts` 的 `exports` 守住）。既有项目或未上线分批重整时，运行 `bunx depcruise-baseline src --config .dependency-cruiser.cjs` 生成 `.dependency-cruiser-known-violations.json` 并在校验脚本加 `--ignore-known`。

```js
// 合并到 .dependency-cruiser.cjs 的 forbidden 数组（每条含修复提示 comment，配合 --output-type err-long 输出）
const ROUTES_DIR = "(app|routes|pages)";
const FEATURE_PUBLIC_ENTRY = "^src/features/[^/]+/(index\\.tsx?|server/index\\.ts|index\\.server\\.ts)$";
const UI_FRAMEWORKS = "(^|/)node_modules/(react|react-dom|@tanstack|zustand|axios|ky)(/|$)";

const forbidden = [
  {
    name: "shared-layers-must-not-depend-on-features-or-routes",
    comment: "共享基础层禁止反向依赖 features 或路由层，请将业务特定逻辑移回对应 feature。",
    severity: "error",
    from: { path: "^src/(api|components|hooks|lib|stores|types|config)/" },
    to: { path: `^src/(features|${ROUTES_DIR})/` },
  },
  {
    name: "ui-primitives-must-stay-isolated",
    comment: "components/ui 原子组件须保持纯净，禁止依赖业务组件、stores 或 api-client。",
    severity: "error",
    from: { path: "^src/components/ui/" },
    to: { path: "^src/(components/|stores/|lib/(api-client|query-client)(\\.|/))", pathNot: "^src/components/ui/" },
  },
  {
    name: "pure-frontend-types-and-utils-must-stay-independent",
    comment: "src/types 与 src/lib/utils 须保持零 React/状态库/网络客户端依赖。",
    severity: "error",
    from: { path: "^src/(types/|lib/utils(\\.ts$|/))" },
    to: { path: `^src/(api|components|hooks|stores|config|features|${ROUTES_DIR})/|^src/lib/(api-client|query-client)(\\.|/)|${UI_FRAMEWORKS}` },
  },
  {
    name: "features-must-not-depend-on-routes",
    comment: "features 业务域禁止反向依赖路由层，请由路由层注入导航回调或路由参数。",
    severity: "error",
    from: { path: "^src/features/" },
    to: { path: `^src/${ROUTES_DIR}/` },
  },
  {
    name: "no-route-into-feature-internals",
    comment: "路由层仅可从 features/<domain>/index.ts（或全栈 server/index.ts）公开门面导入，禁止直连内部文件。",
    severity: "error",
    from: { path: `^src/${ROUTES_DIR}/` },
    to: { path: "^src/features/[^/]+/", pathNot: FEATURE_PUBLIC_ENTRY },
  },
  {
    name: "no-cross-feature-internals",
    comment: "跨业务域禁止直引内部文件，请从目标 features/<target>/index.ts（服务端逻辑走 server/index.ts）导入。",
    severity: "error",
    from: { path: "^src/features/([^/]+)/" },
    to: { path: "^src/features/[^/]+/", pathNot: ["^src/features/$1/", FEATURE_PUBLIC_ENTRY] },
  },
  {
    name: "feature-model-must-stay-pure",
    comment: "feature 的 model/schemas 须保持纯数据与规则，禁止依赖 UI、Hooks 或网络客户端。",
    severity: "error",
    from: { path: "^src/features/[^/]+/(schemas|model)(\\.ts$|/)" },
    to: { path: `^src/(api|components|hooks|stores|config|${ROUTES_DIR})/|^src/lib/(api-client|query-client)(\\.|/)|^src/features/[^/]+/(api|components)(/|\\.tsx?$)|${UI_FRAMEWORKS}` },
  },
  {
    name: "components-must-not-bypass-feature-api",
    comment: "展示组件禁止直连 api-client、query-client 或 src/api/，请经同域 features/<domain>/api/ Hooks 或 props 取数。",
    severity: "error",
    from: { path: "^src/(components/|features/[^/]+/components/)" },
    to: { path: "^src/(api/|lib/(api-client|query-client)(\\.|/))" },
  },
  {
    // 全栈元框架（Next.js App Router / TanStack Start）启用：禁止任何客户端模块导入服务端代码（含 server/index.ts）
    name: "no-client-into-server-only",
    comment: "客户端模块禁止导入 features/*/server/ 或 *.server.ts，防止服务端密钥或数据库代码泄漏进浏览器产物。",
    severity: "error",
    from: { path: "^src/", pathNot: "^src/(app/|routes/|features/[^/]+/server/|.*\\.server\\.ts$)" },
    to: { path: "^src/features/[^/]+/server/|\\.server\\.ts$" },
  },
  {
    name: "no-src-cycles",
    comment: "禁止循环依赖，请下沉共享纯类型至 src/types 或调整单向依赖。",
    severity: "error",
    from: { path: "^src/" },
    to: { circular: true },
  },
];
```

## 三、验证脚本与 `red-green` 探针

`package.json` 的 `scripts`（`lint:arch` 必带 `--output-type err-long` 打印 `comment`；Vite solution-style 根 `tsconfig.json` 不含文件，直接 `--noEmit` 会空跑退出 0，须指定 `-p tsconfig.app.json` 或 `-b`；Next.js 单 `tsconfig.json` 用 `tsrs --noEmit`）：

```json
{
  "scripts": {
    "lint": "oxlint",
    "typecheck": "tsrs -p tsconfig.app.json --noEmit",
    "format": "oxfmt",
    "format:check": "oxfmt --check",
    "lint:arch": "depcruise src --config .dependency-cruiser.cjs --output-type err-long",
    "test": "vitest run"
  }
}
```

```bash
bun run lint && bun run typecheck && bun run format:check && bun run lint:arch && bun run build && bun run test
# Next.js / TanStack Start 含 Drizzle DB 时同步执行迁移漂移门禁
bunx drizzle-kit check && bunx drizzle-kit generate && test -z "$(git status --porcelain -- drizzle/)"
```

**`red-green` 探针**：
1. 在 `src/components/` 或路由层插入使用 `@/` 别名的越界导入（如 `import ... from "@/features/orders/model"`）-> 跑 `bun run lint:arch` 确认报红并打印 `comment` -> 撤销并复跑全绿（同时证明 `tsconfig.app.json` 路径解析生效）。
2. 在 `src/` 任一业务文件临时植入类型错误 -> 跑 `bun run typecheck` 确认报红 -> 撤销并复跑全绿。
