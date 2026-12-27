# TypeScript / Node 后端机械架构护栏

在项目目录骨架与标杆垂直切片就位后，接入 Oxc（Oxlint + tsrs + Oxfmt）与 `dependency-cruiser` 并完成 `red-green` 探针验证。

## 一、Oxlint + Oxfmt 配置（纯后端版）

```bash
bun add -D oxlint tsrs oxfmt typescript dependency-cruiser
```

关键约束：
- 安装 `tsrs` 后 Oxlint 自动将其作为类型感知后端（备选 `oxlint-tsgolint`）；`options.typeAware` 仅能写在根配置。
- **保留 `typescript` 开发依赖**：`dependency-cruiser` 依赖 `typescript` 编译器 API（版本满足 `>=2 <7 || >=7.1 <8`），即使类型检查由 `tsrs` 执行也不可省略，且须在 `depcruise --init` 之前安装。
- `plugins` 会覆盖默认插件集，须显式保留 `"oxc"`；纯后端不含 `"react"` 插件与 `sortTailwindcss`（保留不存在样式表的 `sortTailwindcss` 会导致 `oxfmt` 报错）。
- `oxlint.config.ts` 需要 Node.js 解析配置，纯 Bun 且无 Node 环境改用 `.oxlintrc.json`（同目录二选一）。
- 全量类型检查交由第三节的独立 `typecheck` 执行，避免 `typeCheck: true` 跳过 `ignorePatterns` 或在 CI 重复检查。

```ts
// oxlint.config.ts
import { defineConfig } from "oxlint";

export default defineConfig({
  plugins: ["oxc", "typescript", "unicorn", "import"],
  categories: {
    correctness: "error",
  },
  options: {
    typeAware: true,
  },
  ignorePatterns: ["dist/**", "drizzle/**"],
  rules: {
    "max-lines": ["error", { max: 350, skipBlankLines: true, skipComments: true }],
    "typescript/no-floating-promises": "error",
  },
});
```

```json
// .oxfmtrc.json
{
  "$schema": "./node_modules/oxfmt/configuration_schema.json",
  "ignorePatterns": ["dist/**", "drizzle/**"],
  "sortImports": {}
}
```

## 二、`dependency-cruiser` 依赖红线

先在已安装 `typescript` 的前提下执行非交互初始化生成完整基座（**保留生成的 `options.tsConfig`、`doNotFollow` 与 `not-to-unresolvable`，不要整文件覆盖**），按所选档位合并下方 `forbidden` 规则后运行 `bun run format` 对齐格式：

```bash
bunx depcruise --init oneshot
```

**防假绿陷阱与存量基线（必查）**：
- **`0 modules` / `missing-tsc-transpiler` 静默假绿**：未安装 `typescript` 时 `depcruise` 会扫描 0 个模块并退出 0；若 `--init oneshot` 早于 `typescript` 安装执行，会生成 `extensions: []` 导致 `#/` 子路径导入全部 unresolvable——删掉 `.dependency-cruiser.cjs` 重新 init，确认 `enhancedResolveOptions.extensions` 非空。使用 `node:async_hooks`（`AsyncLocalStorage`）时，需放行或移除默认模板 `no-deprecated-core` 中的 `^async_hooks$` 误报。
- **外部包路径正则**：统一用 `(^|/)node_modules/` 而非 `^node_modules/`，兼容 `bun` isolated linker 与 `pnpm` 解析后的真实软链路径。
- **Monorepo 与存量基线冻结**：Monorepo 在各子包目录分别执行（或改写 `^src/` 前缀）。既有项目或未上线分批重整时，运行 `bunx depcruise-baseline src --config .dependency-cruiser.cjs` 生成 `.dependency-cruiser-known-violations.json` 并在校验脚本加 `--ignore-known`，历史大文件在 `oxlint.config.ts` 的 `overrides` 豁免。

### 1. L1 模块化 DDD 规则（`src/modules/`）

```js
// 合并到 .dependency-cruiser.cjs 的 forbidden 数组（按实际 Web / ORM 框架包名裁剪）
const forbidden = [
  {
    name: "domain-must-not-depend-on-outer-layers-or-framework",
    severity: "error",
    from: { path: "^src/modules/[^/]+/domain/" },
    to: {
      path: "^src/(modules/[^/]+/(interfaces|application|infrastructure)|config|middlewares|persistence|exceptions/handler)/",
    },
  },
  {
    name: "domain-must-not-depend-on-external-frameworks",
    severity: "error",
    from: { path: "^src/modules/[^/]+/domain/" },
    to: {
      path: "(^|/)node_modules/(express|hono|@hono|fastify|@nestjs|drizzle-orm|@prisma/client|typeorm)(/|$)",
    },
  },
  {
    name: "pure-types-utils-exceptions-must-stay-independent",
    severity: "error",
    from: { path: "^src/(types/|utils/|exceptions/[^/]+\\.ts$)" },
    to: {
      path: "^src/(modules|config|middlewares|persistence|exceptions/handler)/|(^|/)node_modules/(express|hono|@hono|fastify|@nestjs|drizzle-orm|@prisma/client|typeorm)(/|$)",
    },
  },
  {
    name: "application-must-not-depend-on-interfaces",
    severity: "error",
    from: { path: "^src/modules/[^/]+/application/" },
    to: { path: "^src/modules/[^/]+/interfaces/" },
  },
  {
    name: "infrastructure-must-not-depend-on-interfaces",
    severity: "error",
    from: { path: "^src/modules/[^/]+/infrastructure/" },
    to: { path: "^src/modules/[^/]+/interfaces/" },
  },
  {
    // 兼容 domain/repository/ 子目录与放平后的 domain/*-repository.ts
    name: "interfaces-must-not-depend-on-repositories-or-persistence",
    severity: "error",
    from: { path: "^src/modules/[^/]+/interfaces/" },
    to: {
      path: "^src/(modules/[^/]+/(domain/(repository/|[^/]+-repository\\.ts$)|infrastructure/)|persistence/)",
    },
  },
  {
    // 模块门面固定为 index.ts（仅导出 application 门面与公开事件类型）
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

### 2. 单域务实分层替换段（省略 `src/modules/` 时）

采用 `src/api` -> `src/services` -> `src/repositories` + `src/db` 时，用以下规则替代上方 `modules/` 规则（防止正则匹配 0 文件静默假绿）：

```js
const forbidden = [
  {
    name: "api-must-not-bypass-services",
    severity: "error",
    from: { path: "^src/api/" },
    to: { path: "^src/(repositories|db|persistence)/" },
  },
  {
    name: "services-must-not-depend-on-api-or-web-frameworks",
    severity: "error",
    from: { path: "^src/services/" },
    to: {
      path: "^src/(api|middlewares|exceptions/handler)/|(^|/)node_modules/(express|hono|@hono|fastify)(/|$)",
    },
  },
  {
    name: "repositories-and-db-must-not-depend-on-api-or-services",
    severity: "error",
    from: { path: "^src/(repositories|db)/" },
    to: { path: "^src/(api|services)/" },
  },
  {
    name: "pure-types-utils-exceptions-must-stay-independent",
    severity: "error",
    from: { path: "^src/(types/|utils/|exceptions/[^/]+\\.ts$)" },
    to: {
      path: "^src/(api|services|repositories|db|config|middlewares|persistence|exceptions/handler)/|(^|/)node_modules/(express|hono|@hono|fastify|@nestjs|drizzle-orm|@prisma/client|typeorm)(/|$)",
    },
  },
  { name: "no-src-cycles", severity: "error", from: { path: "^src/" }, to: { circular: true } },
];
```

## 三、验证脚本、迁移漂移与 `red-green` 探针

在 `package.json` 的 `scripts` 挂载：

- `"lint": "oxlint"`
- `"typecheck": "tsrs --noEmit"`（使用 project references 时改为 `-b`；未装 `tsrs` 时换为 `tsc` 同等参数）
- `"format": "oxfmt"` / `"format:check": "oxfmt --check"`
- `"lint:arch": "depcruise src --config .dependency-cruiser.cjs"`
- `"test": "vitest run"`（避免 TTY 下进入 watch 模式卡死）

全量校验命令（纯源码运行无构建产物时省略 `build`）：

```bash
bun run lint && bun run typecheck && bun run format:check && bun run lint:arch && bun run test
```

含 Drizzle 迁移的后端项目，同步执行迁移历史与 CI 漂移门禁（`drizzle-kit check` 仅校验本地快照历史与并行分支冲突；字段重命名会触发交互提示，须先在本地生成提交）：

```bash
bunx drizzle-kit check && bunx drizzle-kit generate && test -z "$(git status --porcelain -- drizzle/)"
```

**`red-green` 探针（两项均需实测）**：
1. **架构别名/主路径探针**：在 `domain/`（或 `services/`）中临时插入一条使用项目主导入方式（启用 `#/*` 时用 `#/` 别名）的越界导入（如引入 `hono` 或 `interfaces/`）-> 运行 `bun run lint:arch` 确认报红失败 -> 撤销并复跑全绿。
2. **类型检查探针**：在 `src/` 任一文件临时植入一条类型错误 -> 运行 `bun run typecheck` 确认报红 -> 撤销并复跑全绿。
