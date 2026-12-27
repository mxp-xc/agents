# TypeScript 前端 Web 机械架构护栏

在项目目录骨架与标杆垂直切片就位后，接入 Oxc（Oxlint + tsrs + Oxfmt）与 `dependency-cruiser` 并完成 `red-green` 探针验证。

## 一、Oxlint + Oxfmt 配置

```bash
bun add -D oxlint tsrs oxfmt typescript dependency-cruiser
```

关键约束：
- 安装 `tsrs` 后 Oxlint 自动将其作为类型感知后端（备选 `oxlint-tsgolint`）；`options.typeAware` 仅能写在根配置。
- **保留 `typescript` 开发依赖**：`dependency-cruiser` 依赖 `typescript` 编译器 API（版本满足 `>=2 <7 || >=7.1 <8`），即使类型检查由 `tsrs` 执行也不可卸载，且须在 `depcruise --init` 之前安装。
- `plugins` 会覆盖默认插件集，须显式保留 `"oxc"`。
- `oxlint.config.ts` 需要 Node.js 解析配置，纯 Bun 且无 Node 环境改用 `.oxlintrc.json`（同目录二选一）。
- 全量类型检查交由第三节的独立 `typecheck` 执行，避免 `typeCheck: true` 跳过 `ignorePatterns` 或在 CI 重复检查。

```ts
// oxlint.config.ts
import { defineConfig } from "oxlint";

const NO_DIRECT_HTTP_MSG = "展示组件禁止直接发起网络请求，请经同域 api/ 封装访问。";

export default defineConfig({
  plugins: ["oxc", "typescript", "react", "unicorn", "import"],
  categories: {
    correctness: "error",
  },
  options: {
    typeAware: true,
  },
  ignorePatterns: ["dist/**", "src/api/generated/**", "**/routeTree.gen.ts"],
  rules: {
    "max-lines": ["error", { max: 350, skipBlankLines: true, skipComments: true }],
    "typescript/no-floating-promises": "error",
  },
  overrides: [
    // shadcn 原子组件豁免行数上限，保留其余 lint 与网络请求禁令
    {
      files: ["src/components/ui/**/*.{ts,tsx}"],
      rules: {
        "max-lines": "off",
      },
    },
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
  "ignorePatterns": ["dist/**", "src/api/generated/**", "**/routeTree.gen.ts"],
  "sortImports": {},
  "sortTailwindcss": {
    "stylesheet": "./src/index.css",
    "functions": ["cn", "clsx", "cva"]
  }
}
```

## 二、`dependency-cruiser` 依赖红线

先在已安装 `typescript` 的前提下执行非交互初始化生成完整基座（**保留生成的 `options.tsConfig`、`doNotFollow` 与 `not-to-unresolvable`，不要整文件覆盖**），将下方 `forbidden` 规则合并进 `.dependency-cruiser.cjs` 后运行 `bun run format` 对齐格式：

```bash
bunx depcruise --init oneshot
```

**防假绿陷阱与存量基线（必查）**：
1. **`0 modules` / `missing-tsc-transpiler` 静默假绿**：未安装 `typescript` 时 `depcruise` 会扫描 0 个模块并退出 0；若 `--init oneshot` 早于 `typescript` 安装或 `.tsx` 文件创建执行，会生成 `extensions: []` 或缺失 `.tsx` 导致路径别名解析失效——删掉 `.dependency-cruiser.cjs` 重新 init，确认 `enhancedResolveOptions.extensions` 包含 `.ts` 与 `.tsx`。
2. **Solution-style `tsconfig.json`**：Vite 根 `tsconfig.json` 通常只含 `references` 不含 `paths`。必须将 `.dependency-cruiser.cjs` 的 `options.tsConfig.fileName` 指向含 `paths` 的 `tsconfig.app.json`（或主 tsconfig），否则 `@/` 路径解析失败导致规则静默假绿。
3. **外部包路径正则**：统一用 `(^|/)node_modules/` 而非 `^node_modules/`，兼容 `bun` isolated linker 与 `pnpm` 解析后的真实软链路径。
4. **Monorepo 与存量基线冻结**：Monorepo 在各子包目录分别配置并执行（或改写 `^src/` 前缀）。既有项目或未上线分批重整时，运行 `bunx depcruise-baseline src --config .dependency-cruiser.cjs` 生成 `.dependency-cruiser-known-violations.json` 并在校验脚本加 `--ignore-known`，历史大文件在 `oxlint.config.ts` 的 `overrides` 豁免。

```js
// 合并到 .dependency-cruiser.cjs 的 forbidden 数组（Next/Nuxt/Vue 按 stacks/typescript-frontend.md 替换路径前缀）
const forbidden = [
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
      path: "^src/(api|components|hooks|stores|config|routes|pages|features)/|^src/lib/(api-client|query-client)(\\.|/)|(^|/)node_modules/(react|react-dom|@tanstack|zustand|axios|ky)(/|$)",
    },
  },
  {
    name: "features-must-not-depend-on-routes",
    severity: "error",
    from: { path: "^src/features/" },
    to: { path: "^src/(routes|pages)/" },
  },
  {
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
      path: "^src/(api|components|hooks|stores|config|routes|pages)/|^src/lib/(api-client|query-client)(\\.|/)|^src/features/[^/]+/(api|components)(/|\\.tsx?$)|(^|/)node_modules/(react|react-dom|@tanstack|zustand|axios|ky)(/|$)",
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
];
```

## 三、验证脚本与 `red-green` 探针

在 `package.json` 的 `scripts` 挂载：

- `"lint": "oxlint"`
- `"typecheck": "tsrs -p tsconfig.app.json --noEmit"`（Vite solution-style 根 `tsconfig.json` 不含文件，直接跑 `--noEmit` 会空跑退出 0，须指定 `-p tsconfig.app.json` 或 `-b`；未装 `tsrs` 时换为 `tsc` 同等参数）
- `"format": "oxfmt"` / `"format:check": "oxfmt --check"`
- `"lint:arch": "depcruise src --config .dependency-cruiser.cjs"`
- `"test": "vitest run"`（避免 TTY 下进入 watch 模式卡死）

全量校验命令：

```bash
bun run lint && bun run typecheck && bun run format:check && bun run lint:arch && bun run build && bun run test
```

**`red-green` 探针（两项均需实测）**：
1. **架构别名探针**：在 `src/components/` 或 `src/routes/` 插入一条使用 `@/` 别名的越界导入（如 `import ... from "@/features/orders/model"`）-> 运行 `bun run lint:arch` 确认报红失败 -> 撤销并复跑全绿（同时证明 `tsconfig.app.json` 路径解析生效）。
2. **类型检查探针**：在 `src/` 任一业务文件临时植入一条类型错误 -> 运行 `bun run typecheck` 确认报红 -> 撤销并复跑全绿。
