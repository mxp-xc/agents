# TypeScript / Node 后端机械架构护栏

## 一、Oxlint + Oxfmt 配置

```bash
bun add -D oxlint tsrs oxfmt typescript dependency-cruiser
```

关键约束：
- 安装 `tsrs` 后 Oxlint 自动将其作为类型感知后端（备选 `oxlint-tsgolint`）；`options.typeAware` 仅能写在根配置；全量类型检查交由第三节独立 `typecheck` 执行，避免 `typeCheck: true` 跳过 `ignorePatterns`。
- `plugins` 会覆盖默认插件集，须显式保留 `"oxc"`；后端不含 `"react"` 插件与 `sortTailwindcss`（保留不存在样式表的 `sortTailwindcss` 会导致 `oxfmt` 报错）。
- `oxlint.config.ts` 需要 Node.js 解析配置，纯 Bun 且无 Node 环境改用 `.oxlintrc.json`（二选一）。

```ts
// oxlint.config.ts
import { defineConfig } from "oxlint";

export default defineConfig({
  plugins: ["oxc", "typescript", "unicorn", "import"],
  categories: { correctness: "error" },
  options: { typeAware: true },
  ignorePatterns: ["dist/**", "drizzle/**"],
  rules: {
    "max-lines": ["warn", { max: 350, skipBlankLines: true, skipComments: true }],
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

## 二、带修复提示的 `dependency-cruiser` 依赖红线

执行非交互初始化生成完整基座（**保留生成的 `options.tsConfig`、`doNotFollow` 与 `not-to-unresolvable`，不要整文件覆盖**），合并下方 `forbidden` 规则后运行 `bun run format` 对齐格式：

```bash
bunx depcruise --init oneshot
```

**防假绿陷阱与存量基线（必查）**：
- **保留 `typescript` 且先于 `depcruise --init` 安装**：`dependency-cruiser` 依赖 `typescript` 编译器 API（版本满足 `>=2 <7 || >=7.1 <8`）；未安装时会扫描 `0 modules` 静默退出 0，若 `--init oneshot` 早于安装执行会生成 `extensions: []` 导致 `#/` 导入全部 unresolvable（删掉配置重跑 init，确认 `enhancedResolveOptions.extensions` 含 `.ts`）。使用 `node:async_hooks`（`AsyncLocalStorage`）时，放行或移除默认模板 `no-deprecated-core` 中的 `^async_hooks$` 误报。
- **外部包路径正则**：统一用 `(^|/)node_modules/` 而非 `^node_modules/`，兼容 `bun` isolated linker 与 `pnpm` 解析后的真实软链路径。
- **Monorepo 与存量基线冻结**：Monorepo 在各子包目录分别执行（跨 Workspace 边界由各包 `package.json` 的 `exports` 守住）。既有项目或未上线分批重整时，运行 `bunx depcruise-baseline src --config .dependency-cruiser.cjs` 生成 `.dependency-cruiser-known-violations.json` 并在校验脚本加 `--ignore-known`。

```js
// 合并到 .dependency-cruiser.cjs 的 forbidden 数组（每条含修复提示 comment，配合 --output-type err-long 输出）
const WEB_PKGS = "(^|/)node_modules/(express|hono|@hono|fastify|@nestjs)(/|$)";
const ORM_PKGS = "(^|/)node_modules/(drizzle-orm|@prisma/client|typeorm)(/|$)";
const ROOT_INFRA = "^src/(config|middlewares|handlers|persistence|gateways)(\\.ts$|/)";

const forbidden = [
  {
    name: "no-cross-module-internals-or-tables",
    comment: "禁止跨模块直引内部文件或表 Schema。请改为从 src/modules/<target>/index.ts 公开门面导入，或通过领域事件解耦。",
    severity: "error",
    from: { path: "^src/modules/([^/]+)/" },
    to: { path: "^src/modules/[^/]+/", pathNot: ["^src/modules/$1/", "^src/modules/[^/]+/index\\.ts$"] },
  },
  {
    name: "entrypoints-must-use-module-index",
    comment: "worker.ts / cli.ts 等入口仅可从 src/modules/<target>/index.ts 公开门面导入，禁止直连模块内部文件。",
    severity: "error",
    from: { path: "^src/(worker|cli)(\\.ts$|/)" },
    to: { path: "^src/modules/[^/]+/", pathNot: "^src/modules/[^/]+/index\\.ts$" },
  },
  {
    name: "module-index-must-not-export-internals",
    comment: "模块公开门面 index.ts 禁止暴露 table/repo/infrastructure/interfaces，请仅导出服务门面、公开类型与领域事件。",
    severity: "error",
    from: { path: "^src/modules/[^/]+/index\\.ts$" },
    to: { path: "^src/modules/[^/]+/(table|repo|infrastructure|interfaces)(\\.ts$|/)" },
  },
  {
    name: "routes-must-not-bypass-service-to-persistence",
    comment: "routes/interfaces 禁止绕过 service/application 直调 repo、table、infrastructure 或 ORM。",
    severity: "error",
    from: { path: "^src/modules/[^/]+/(routes|interfaces)(\\.ts$|/)" },
    to: { path: `^src/(modules/[^/]+/(repo|table|infrastructure)(\\.ts$|/)|persistence/)|${ORM_PKGS}` },
  },
  {
    name: "service-and-persistence-must-not-depend-on-web-layer",
    comment: "service/application/repo/infrastructure 禁止反向依赖 routes/interfaces 或 Web 框架，请将 HTTP 协议解析留在接入层。",
    severity: "error",
    from: { path: "^src/modules/[^/]+/(service|state|repo|table|application|domain|infrastructure)(\\.ts$|/)" },
    to: { path: `^src/(modules/[^/]+/(routes|interfaces)(\\.ts$|/)|(middlewares|handlers)(\\.ts$|/))|${WEB_PKGS}` },
  },
  {
    name: "state-and-domain-must-stay-pure",
    comment: "state 与 domain 层须保持纯内存可测，禁止依赖 repo、table、infrastructure、ORM 或 IO 基础设施。",
    severity: "error",
    from: { path: "^src/modules/[^/]+/(state|domain)(\\.ts$|/)" },
    to: { path: `^src/modules/[^/]+/(routes|interfaces|service|application|repo|table|infrastructure)(\\.ts$|/)|${ROOT_INFRA}|${ORM_PKGS}` },
  },
  {
    // 局部或全量 DDD 模块生效（普通模块无 application/ 目录时零误报）
    name: "ddd-application-must-not-depend-on-infrastructure-or-orm",
    comment: "DDD application 层禁止直连 infrastructure/ 或 ORM 包，请依赖 domain/ 中定义的 Repository Port 接口。",
    severity: "error",
    from: { path: "^src/modules/[^/]+/application/" },
    to: { path: `^src/(modules/[^/]+/infrastructure/|persistence/)|${ORM_PKGS}` },
  },
  {
    name: "root-infra-must-not-depend-on-modules",
    comment: "根包基础设施目录禁止反向依赖 src/modules/ 业务模块，请通过参数或公共接口反转依赖。",
    severity: "error",
    from: { path: ROOT_INFRA },
    to: { path: "^src/modules/" },
  },
  {
    name: "pure-common-must-stay-framework-free",
    comment: "src/{errors,types,utils} 须保持零外部框架与零业务模块依赖，带 Web/ORM 依赖的代码移入根包对应设施目录。",
    severity: "error",
    from: { path: "^src/(errors|types|utils)(\\.ts$|/)" },
    to: { path: `^src/modules/|${ROOT_INFRA}|${WEB_PKGS}|${ORM_PKGS}` },
  },
  {
    name: "no-module-cycles",
    comment: "禁止业务模块间循环依赖，请提取共享类型至 src/types/ 或改用领域事件解耦。",
    severity: "error",
    from: { path: "^src/modules/" },
    to: { circular: true },
  },
];
```

## 三、验证脚本、迁移漂移与 `red-green` 探针

`package.json` 的 `scripts`（`lint:arch` 必带 `--output-type err-long` 打印 `comment`；使用 project references 时 `typecheck` 改 `-b`，未装 `tsrs` 换 `tsc`；`vitest run` 防 TTY 进入 watch）：

```json
{
  "scripts": {
    "lint": "oxlint",
    "typecheck": "tsrs --noEmit",
    "format": "oxfmt",
    "format:check": "oxfmt --check",
    "lint:arch": "depcruise src --config .dependency-cruiser.cjs --output-type err-long",
    "test": "vitest run"
  }
}
```

```bash
# 全量校验（纯源码运行省略 build）
bun run lint && bun run typecheck && bun run format:check && bun run lint:arch && bun run test
# 含 Drizzle DB 时同步执行迁移历史与 CI 漂移门禁（字段重命名先在本地生成提交）
bunx drizzle-kit check && bunx drizzle-kit generate && test -z "$(git status --porcelain -- drizzle/)"
```

**`red-green` 探针**：
1. 在 `src/modules/orders/service.ts` 临时插入使用项目主导入方式（启用 `#/*` 时用 `#/` 别名）的越界导入（如 `hono` 或另一模块的 `table.ts`）-> 跑 `bun run lint:arch` 确认报红并打印 `comment` -> 撤销并复跑全绿。
2. 在 `src/` 任一文件临时植入类型错误 -> 跑 `bun run typecheck` 确认报红 -> 撤销并复跑全绿。
