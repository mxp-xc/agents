---
name: code-architecture
description: "Code architecture, pragmatic DDD boundaries, docs/CODING_STANDARDS.md, and import guardrails (ArchUnit, dependency-cruiser, import-linter). Use when bootstrapping a project or module, restructuring entangled pre-launch code, or retrofitting architecture standards and guardrails."
---

# 代码架构与务实 DDD

为新建项目、独立业务模块、未上线早期代码或需补齐护栏的既有系统建立分层边界、`docs/CODING_STANDARDS.md`、标杆垂直切片与自动化架构护栏。

## 执行步骤

按顺序执行以下 5 步，每步满足完成标准后再进入下一步；各参考文件只在对应步骤命中条件时按需读取，未命中不预加载。

### 1. 存量盘点与档位分流

读取 [architecture-principles.md](references/architecture-principles.md)，盘点目标仓库现状：检查 `docs/CODING_STANDARDS.md`（或其他明确架构规范）、`GLOSSARY.md`、`docs/adr/`、存量代码与构建脚本，明确以下 4 项现状（全新空仓标明为空）：

- 初始化分支（A/B/C）与运行阶段（已上线或未上线早期；无明确信息时默认按未上线早期处理并在蓝图写明假设）。
- 既有模块拓扑与目录归属。
- 既有响应/错误形态、持久与迁移方案（无 DB 标明无）。
- 既有构建、lint、类型与测试命令。

据此按 [architecture-principles.md](references/architecture-principles.md) 选定架构档位。

**【极简平铺】早退**：若任务判定为一次性脚本或单表无状态小工具，直接落平铺文件与基础验证命令，跳过第 2–4 步，直达第 5 步收尾。

完成标准：已输出 4 项盘点结果、初始化分支（A/B/C）、运行阶段与架构档位。

### 2. 输出 1 页架构蓝图

仅加载命中的设计参考（全栈或 Monorepo 按子包分别加载对应子栈）：

- 选定 L1 模块化 DDD 或 L2 六边形 DDD：读 [ddd-guide.md](references/ddd-guide.md)
- Java / Spring Boot：读 [stacks/java.md](references/stacks/java.md)
- Python / FastAPI / 服务 / CLI：读 [stacks/python.md](references/stacks/python.md)
- TypeScript 前端 Web（Vite / React / Next / Nuxt / Vue）：读 [stacks/typescript-frontend.md](references/stacks/typescript-frontend.md)
- TypeScript / Node 后端服务：读 [stacks/typescript-backend.md](references/stacks/typescript-backend.md)

输出 1 页架构蓝图，覆盖以下 5 项（分支 A 已有完整规范时直接沿用并仅列缺失增量；偏离默认起点时写明理由）：

1. **目录骨架**：业务区、带框架横切与装配区、无框架公共区的实际目录映射（按单域/多域与所选档位裁剪）。
2. **层间与模块依赖图**：单向依赖方向与跨模块公开门面。
3. **响应与错误协议**：内部唯一业务错误通道与错误码归属；HTTP 服务端明确沿用既有契约、默认 `ApiResponse` 信封或语义化 HTTP 状态码；前端/CLI 明确错误边界与退出码。
4. **横切与持久选型**：ORM 与迁移方案、声明式校验、集中追踪与鉴权入口。
5. **状态建模**：核心业务状态枚举与合法流转收拢位置。

**门禁**：分支 B/C 将蓝图交用户确认后再进入第 3 步；用户明确要求端到端直接落地或处于不可交互子任务委派时，按蓝图直接推进并在最终汇报说明依据。

完成标准：蓝图覆盖 5 项；分支 B/C 已获用户确认，或已记录按默认推进的依据。

### 3. 落盘 `docs/CODING_STANDARDS.md` 与标杆垂直切片

读取 [coding-standards-template.md](references/coding-standards-template.md)，在目标仓库创建或补齐 `docs/CODING_STANDARDS.md`。

同步落盘代码骨架与 1 个标杆垂直切片（Walking Skeleton），使全部受保护目录与模块真实存在：

- **全新项目（分支 C）**：选取 1 个核心用例实现贯穿接入层、应用/服务层、领域/核心层到持久化的纵向切片（含关系型数据库时附带首条基线迁移），配套单元与集成测试；纯前端交付贯穿路由、业务页、数据 Hook 与 HTTP 客户端的切片（配合真实后端或 MSW 测试）。
- **未上线早期重整**：先将耦合最重的 1 个核心模块重整为标杆切片，其余未迁移模块在第 4 步纳入基线冻结跑绿后，再按同一循环分批迁移并收缩基线。
- **已上线补规范与护栏**：保留正常运行的业务代码，以既有核心用例作为验证切片，并将历史遗留豁免项登记在 `docs/CODING_STANDARDS.md`。

完成标准：`docs/CODING_STANDARDS.md` 已落盘；受保护目录/包与标杆切片（或既有核心切片）已就位且业务测试通过。

### 4. 接入机械架构护栏与 `red-green` 探针实测

仅读取目标技术栈对应的护栏手册（其他语言选用等价静态依赖与类型检查工具）：

- Java / Spring Boot：读 [guardrails/java.md](references/guardrails/java.md)
- Python：读 [guardrails/python.md](references/guardrails/python.md)
- TypeScript 前端 Web：读 [guardrails/typescript-frontend.md](references/guardrails/typescript-frontend.md)
- TypeScript / Node 后端：读 [guardrails/typescript-backend.md](references/guardrails/typescript-backend.md)

按护栏手册配置自动化架构、静态质量与数据库迁移检查并挂入默认验证脚本，覆盖：层间单向依赖、核心业务层与无框架公共区零外部框架依赖、多模块仅经公开门面协作且无循环依赖；前端附加共享区独立与展示组件禁直接请求；含关系型数据库附加迁移一致性与漂移检查。

**`red-green` 探针实测**：向任一受保护层插入一条临时越界引用（启用 `@/`、`#/` 等路径别名时须使用路径别名导入；字节码分析工具如 ArchUnit 须实际使用该类型，仅写未使用 `import` 会被编译器擦除），运行护栏命令确认变红报错（非零退出码），随后撤销该临时改动并复跑确认恢复全绿。前端或独立类型检查首次接入时，同样用一条临时类型错误确认 `typecheck` 变红后撤销。

完成标准：护栏规则已挂入项目验证命令并完成“主导入/别名越界变红 -> 撤销全绿”实测；已回填 `docs/CODING_STANDARDS.md` 第 5 节验证命令与第 6 节基线/豁免。

### 5. 全量验证与交接

在目标仓库执行完整构建、静态检查、类型检查、架构护栏、测试与数据库迁移校验命令，对照 `docs/CODING_STANDARDS.md` 核对文件归属、依赖方向、错误边界与状态枚举（【极简平铺】早退仅执行基础验证命令并汇报退出码，免 `docs/CODING_STANDARDS.md` 核对与探针记录；无可用数据库或容器环境时，集成测试与迁移校验标记为跳过并在汇报中逐条列出，不计入退出码 0）。

完成标准：全部已执行验证命令退出码为 0；最终汇报包含落盘文件清单、架构档位、每条验证命令及退出码（含跳过项及原因），非极简平铺项目附第 4 步 `red-green` 探针验证记录。

## 硬红线（Must）与默认起点（Default）

所有非极简平铺项目按以下两层约束执行（细则见 [architecture-principles.md](references/architecture-principles.md)）：

| 级别 | 规则 | 裁量边界 |
| --- | --- | --- |
| **硬红线（Must）** | 1. 空间依赖单向与无框架公共区独立，由机械护栏守住<br>2. 强类型状态流转封装在枚举或实体行为内<br>3. 对外契约模型（DTO/Schema）与存储实体分离（DDD L1/L2 再分离领域模型）<br>4. 服务端收敛到单一默认业务异常/错误类型 + 模块分散错误码，前端收敛到单一 `ApiError`；横切鉴权、追踪与全局异常拦截集中前置<br>5. 业务载荷 `data` 不混入 `traceId`；含 DB 项目由迁移工具托管 DDL | 不可妥协；存量已上线项目仅在 `docs/CODING_STANDARDS.md` 登记明确豁免范围与清理条件 |
| **默认起点（Default）** | 1. 各栈默认技术选型表与目录细粒度命名<br>2. 无外部契约时采用 `HTTP 200 + ApiResponse` 信封与 `X-Trace-Id` 响应头<br>3. 单文件 ≤350 行、函数入参 >4 个封装参数对象、同职责文件 <3 个放平 | 遇更契合业务或生态的场景（如公开 REST API 用语义化 4xx/5xx、既有网关追踪头、单域裁剪）可在第 2 步蓝图主动调整并写明理由 |

## 约束与降级策略

- **反过度设计**：简单 CRUD 不建单实现透传接口；列表与分页查询直接走只读投影，不绕经写侧聚合根。
- **已上线契约保护**：已上线系统或存在外部稳定依赖时，保持现有接口契约、HTTP 状态码与表结构兼容；未经用户明确同意，不破坏既有契约或改写存量数据。
- **受限环境降级**：离线环境无法安装第三方护栏库时，在测试套件中编写静态 AST/正则 import 检查测试替代，并在 `docs/CODING_STANDARDS.md` 记录限制与替换条件。
