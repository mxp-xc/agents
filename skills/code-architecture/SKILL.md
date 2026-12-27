---
name: code-architecture
description: "Bootstrap or restructure code architecture: module/DDD boundaries, docs/CODING_STANDARDS.md, and automated import guardrails. Use for new projects or modules, entangled pre-launch code, or retrofitting architecture guardrails."
---

# 代码架构与模块化边界

## 入口分流

先检查目标仓库是否存在 `docs/CODING_STANDARDS.md`（或其他明确架构规范）：

- **已有规范**：遵循既有约定，跳过全仓蓝图重建。仅在新增模块、局部拆 DDD 或补齐护栏时按需读取第 2、4 步对应参考，完成后执行第 5 步全量验证。
- **无规范（存量代码或全新项目）**：依次完成以下 5 步。

## 执行步骤

### 1. 存量盘点与架构选档

读取 [architecture-principles.md](references/architecture-principles.md)，盘点 `AGENTS.md`、`GLOSSARY.md`、`docs/adr/`、存量代码与构建脚本，明确 4 项现状（空仓标明为空）：

- 仓库形态（存量无规范 / 全新项目）与运行阶段（已上线 / 未上线早期；缺信息时默认未上线早期并在蓝图写明假设）。
- 既有模块拓扑、目录归属与多入口形态（HTTP / Worker / CLI / Monorepo）。
- 既有响应/错误形态、持久层与迁移方案（无 DB 标明无）。
- 既有构建、lint、类型与测试命令。

据此按 [architecture-principles.md](references/architecture-principles.md) 选定架构档位（**普通项目** 或 **DDD**）。

完成标准：已输出 4 项盘点结果、运行阶段与架构档位。

### 2. 输出 1 页架构蓝图

仅加载命中的设计参考（全栈或 Monorepo 按子包分别加载）：

- 多模块拆包、跨模块协作或局部/全量 DDD：[ddd-guide.md](references/ddd-guide.md)
- Java / Spring Boot：[stacks/java.md](references/stacks/java.md)
- Python / FastAPI / 服务 / CLI：[stacks/python.md](references/stacks/python.md)
- TypeScript 前端 Web（Vite / React SPA）或全栈应用（Next.js / TanStack Start）：[stacks/typescript-frontend.md](references/stacks/typescript-frontend.md)
- TypeScript / Node 独立后端（前后端分离 / Monorepo API）：[stacks/typescript-backend.md](references/stacks/typescript-backend.md)

输出 1 页架构蓝图，覆盖 5 项（偏离默认起点时写明理由）：

1. **目录骨架与模块归属**：`modules/`（前端为 `features/`）与根包基础设施目录映射、各业务模块独占的数据表归属。
2. **依赖方向与门面拓扑**：模块公开门面、单向依赖方向，以及是否对核心域或全仓启用 DDD 四层。
3. **响应与错误协议**：内部唯一业务错误通道与错误码归属；HTTP 默认通用/协议异常走语义化 4xx/5xx、业务成功与领域业务异常走 2xx 统一信封 `{ code, message, data }`（或既有契约）；前端/CLI 明确错误边界与退出码。
4. **横切、持久与外部防腐**：ORM 与迁移方案、声明式校验、追踪与鉴权入口；含 LLM/外部非确定性调用时明确防腐网关与 Schema 边界。
5. **状态建模**：核心业务状态枚举/判别联合与合法流转收拢位置。

**门禁**：无规范仓库将蓝图交用户确认后再进入第 3 步；用户要求端到端直接落地或处于非交互子任务时，直接推进并在汇报中说明依据。

完成标准：蓝图覆盖 5 项，已获确认或已记录按默认推进的依据。

### 3. 落盘精简规范与标杆垂直切片

读取 [coding-standards-template.md](references/coding-standards-template.md)，在目标仓库创建或补齐精简版 `docs/CODING_STANDARDS.md`。若仓库存在或新建根级 `AGENTS.md`，补 1 行指针指向规范文档与验证命令。

同步落盘目录骨架与 1 个标杆垂直切片（Walking Skeleton），使受保护目录与模块真实存在：

- **全新项目**：选取 1 个核心用例实现端到端纵向切片（含关系型 DB 时附首条基线迁移）及单元/集成测试；纯前端交付贯穿路由、页面、数据 Hook 与 HTTP 客户端的切片（配真实后端或 MSW 测试）。
- **未上线早期重整**：先将耦合最重的 1 个核心模块重整为标杆切片，其余未迁移模块在第 4 步基线冻结跑绿后再分批迁移。
- **已上线补规范与护栏**：保留正常运行代码，以既有核心用例作为验证切片，历史遗留豁免项登记在 `docs/CODING_STANDARDS.md`。

完成标准：`docs/CODING_STANDARDS.md` 已落盘（存在 `AGENTS.md` 时已补指针）；受保护目录与标杆切片就位且业务测试通过。

### 4. 接入带修复提示的机械护栏与 `red-green` 探针实测

仅读取目标技术栈对应的护栏手册（其他语言选用等价静态依赖与类型检查工具）：

- Java / Spring Boot：[guardrails/java.md](references/guardrails/java.md)
- Python：[guardrails/python.md](references/guardrails/python.md)
- TypeScript 前端或全栈 Web（Vite / Next.js / TanStack Start）：[guardrails/typescript-frontend.md](references/guardrails/typescript-frontend.md)
- TypeScript / Node 独立后端：[guardrails/typescript-backend.md](references/guardrails/typescript-backend.md)

按护栏手册配置自动化架构、静态质量与数据库迁移检查（含 Drizzle DB 的全栈 Web 同步接入 `drizzle-kit check`），挂入默认验证脚本；支持自定义报错信息的护栏规则均附修复提示。

**`red-green` 探针实测**：按对应护栏手册插入一条临时越界引用确认非零报红并输出修复提示，随后撤销并复跑全绿；首次接入独立类型检查时，同法用临时类型错误验证 `typecheck` 报红后撤销。

完成标准：护栏已挂入默认验证脚本并完成 `red-green` 实测；已回填规范文档中的验证命令与基线/豁免记录。

### 5. 全量验证与交接

执行完整构建、静态检查、类型检查、架构护栏、测试与数据库迁移校验命令，对照 `docs/CODING_STANDARDS.md` 核对文件归属、依赖方向、表所有权、错误边界与状态枚举（无可用 DB 或容器环境时，集成测试与迁移校验显式标注跳过并在汇报中列出，不计入退出码 0）。

完成标准：全部已执行命令退出码为 0；最终汇报列出落盘文件、架构档位、每条命令及退出码（含跳过项与原因），接入或修改护栏时附第 4 步探针记录。

## 约束与降级策略

- **硬红线与默认起点**：统一见 [architecture-principles.md](references/architecture-principles.md)。
- **已上线契约保护**：已上线或有外部稳定依赖的系统，保持既有接口契约、HTTP 状态码与表结构兼容；未经用户明确同意，不破坏既有契约或改写存量数据。
- **离线环境降级**：无法安装第三方护栏库时，在测试套件中编写静态 AST/import 检查单测替代，并在 `docs/CODING_STANDARDS.md` 记录限制与替换条件。
