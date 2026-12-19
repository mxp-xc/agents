---
name: code-architecture
description: "Bootstrap or reorganize code architecture: directory skeleton, layer boundaries, pragmatic DDD modules, docs/CODING_STANDARDS.md, and architecture guardrails (e.g., ArchUnit, dependency-cruiser, import-linter). Use when starting a project or module, restructuring pre-launch code with blurred boundaries, or adding standards and guardrails to an existing repo."
---

# 代码架构与务实 DDD

为新建项目、独立业务模块或未上线早期代码建立分层边界、`docs/CODING_STANDARDS.md`、统一响应与错误边界、自动化架构护栏及标杆垂直切片（Walking Skeleton）。

```text
[1. 存量优先分流] ──▶ [2. 选档位出 1 页蓝图] ──▶ [3. 落盘规范与机械护栏] ──▶ [4. 交付标杆垂直切片] ──▶ [5. 验证与交接]
```

## 适用场景与输入输出

| 维度 | 内容 |
| --- | --- |
| 触发场景 | ① 新项目或新业务模块写代码前立骨架<br>② 未上线代码职责错位、反向依赖或单文件膨胀需结构整理<br>③ 既有系统补齐 `docs/CODING_STANDARDS.md` 与自动化架构护栏 |
| 输入 | 目标仓库现有规范文档、存量代码、业务需求规格、目标技术栈与运行阶段；若存在 `GLOSSARY.md` 或 `docs/adr/`，一并作为术语与既有决策输入 |
| 输出 | 1 页架构蓝图、`docs/CODING_STANDARDS.md`、自动化架构护栏测试、1 个贯穿全层的标杆垂直切片及验证汇报 |

## 按需加载指针

按下图只读当前分支与目标技术栈需要的文件：

```text
读 references/architecture-principles.md          # 必读：初始化分支、运行阶段、档位选型、目录二分边界、响应与错误边界、通用阈值
├── 选定 L1 模块化 DDD / L2 六边形 DDD？
│   └── 读 references/ddd-guide.md                # 界限上下文拆分、四层内部职责、跨模块协作、L1/L2 裁剪
├── 按目标技术栈加载（可多选，位于 references/stacks/）：
│   ├── Java / Spring Boot     ──▶ 读 references/stacks/java.md
│   ├── Python / FastAPI / CLI ──▶ 读 references/stacks/python.md
│   └── TypeScript 前后端      ──▶ 读 references/stacks/typescript-web.md
└── 准备落盘规范文档时
    └── 读 references/coding-standards-template.md
```

## 执行步骤

按顺序执行以下 5 步，每步满足完成标准后进入下一步。

### 1. 存量检查与初始化分流

读取 [architecture-principles.md](references/architecture-principles.md)，检查目标仓库是否存在 `docs/CODING_STANDARDS.md`（或其他明确架构规范）、存量业务代码、`GLOSSARY.md` 与 `docs/adr/`，并确定两项前提：

- 初始化分支：按 [architecture-principles.md](references/architecture-principles.md) 的 A/B/C 三分支决策流确定规范基准来源（已有规范直接沿用并补齐缺失项；有代码无规范以存量结构为基准；全新项目按复杂度选定架构档位）。
- 运行阶段：依据生产部署配置、发布记录或用户说明判定为“已上线”或“未上线早期”；无明确信息时默认按未上线早期处理，并在蓝图中写明假设。

完成标准：已明确初始化分支（A/B/C）、运行阶段（已上线或未上线早期）、架构档位及规范基准来源。

### 2. 输出 1 页架构蓝图

按上方指针加载对应技术栈参考（选定 L1/L2 时一并读 [ddd-guide.md](references/ddd-guide.md)），输出包含以下 5 项的 1 页蓝图（分支 A 已有完整规范时直接沿用并仅列缺失增量）：

1. 目录骨架：按目标技术栈约定划分业务区、带框架横切与装配区（配置、追踪/鉴权拦截、全局异常拦截、公共持久基建等）和无框架公共区（共享类型、纯工具、纯业务错误定义），具体目录命名见对应 `references/stacks/*.md`。
2. 层间与模块依赖图：标明单向依赖方向与跨模块访问门面。
3. 响应与错误协议（按形态适用）：HTTP 服务端 API 按 [architecture-principles.md](references/architecture-principles.md) 明确统一响应契约（已有外部契约则从契约）、单一默认业务异常/错误类型与点分层错误码；前端或 CLI 明确错误边界与退出码约定。
4. 横切与持久选型：ORM/持久与迁移方案、声明式入参校验、集中鉴权与身份注入入口。
5. 状态建模：核心业务状态枚举与合法流转收拢位置。

门禁：分支 B/C 将蓝图交用户确认后再进入第 3 步；仅当用户明确要求端到端直接落地，或当前处于不可交互子任务委派时，才按默认推进并在最终汇报中说明依据。

完成标准：蓝图覆盖上述 5 项；分支 B/C 已获用户确认，或已记录按默认推进的依据。

### 3. 落盘 `docs/CODING_STANDARDS.md` 与机械护栏

读取 [coding-standards-template.md](references/coding-standards-template.md)，在目标仓库创建或补齐 `docs/CODING_STANDARDS.md`。

按对应 `references/stacks/*.md` 接入自动化架构护栏并挂入默认测试或 lint 命令（其他技术栈选用等价静态依赖与类型检查工具），必检以下边界规则：

1. 层间单向依赖（接入层不跳过业务层写库，持久层不反向依赖接入层）。
2. 核心业务/领域层不依赖外部框架与带框架横切区。
3. 无框架公共区保持独立，不反向依赖业务区或带框架横切区。
4. 多业务模块仅经公开门面协作且无循环依赖；前端附加共享区不依赖业务功能域（`features/`）、展示组件不直接发起网络请求；含关系型数据库时补齐迁移漂移检查。

验证护栏有效性的 *red* 检查：向任一受保护层插入一条临时越界 import，运行护栏确认变红报错后立即撤销，再复跑确认恢复全绿。

完成标准：`docs/CODING_STANDARDS.md` 已落盘；护栏命令已通过“临时越界变红 -> 撤销恢复全绿”实测。

### 4. 交付 1 个标杆垂直切片（Walking Skeleton）

选取 1 个核心业务用例，按蓝图实现贯穿接入层、应用/服务层、领域/核心层到持久化的纵向切片（含关系型数据库时附带首条基线迁移），配套真实集成与单元测试；纯前端项目交付 1 条贯穿路由、业务页、数据 Hook 与 HTTP 客户端的切片，配合真实后端或 MSW 集成测试。若任务仅为已上线系统补齐规范与护栏，以既有核心用例作为验证切片，保留正常运行的业务代码。

未上线早期代码按 [architecture-principles.md](references/architecture-principles.md) 的重整顺序推进：先将耦合最重的核心模块重整为标杆切片并跑绿全套检查，再分批迁移其余模块。

完成标准：标杆切片贯穿全部层级与横切入口，业务测试与架构护栏测试全部通过。

### 5. 验证与交接

在目标仓库执行完整构建、业务测试、架构护栏与数据库迁移校验命令，对照 `docs/CODING_STANDARDS.md` 核对文件归属、依赖方向、响应/错误边界与状态枚举。

完成标准：全部验证命令退出码为 0，且最终汇报包含：落盘文件清单、架构档位、每条验证命令及退出码、第 3 步越界变红验证记录。

## 核心架构底线

所有非脚本项目必须守住以下 4 条底线（完整依赖图与细则见 [architecture-principles.md](references/architecture-principles.md)）：

1. 强类型状态流转：用强类型枚举或值对象封装业务状态与合法转移判断，替代裸字符串驱动流转。
2. 统一响应与单一业务错误模型：HTTP 服务端 API 无外部契约冲突时采用统一响应结构与追踪头（默认细节见 [architecture-principles.md](references/architecture-principles.md)）；全系统收敛到单一默认业务异常/错误类型（如 `BusinessException` / `BusinessError`），各模块独立维护全大写点分层错误码。
3. 横切能力集中前置：鉴权解析、请求追踪、入参格式校验与全局异常拦截收口在集中入口一次完成。
4. 契约与存储分离：对外契约模型（DTO/Schema）、核心领域模型与存储实体分离建模，跨模块共享按职责归入无框架公共区（如 `types/`、`utils/` 或 `lib/utils`）。

## 约束与降级策略

- 反过度设计：简单 CRUD 不建 1:1 透传接口；列表与分页查询直接走只读投影，不绕经写侧聚合根。
- 已上线契约保护：已上线系统或存在外部稳定依赖时，保持现有接口契约、HTTP 状态码与表结构兼容；未经用户明确同意，不破坏既有契约或改写存量数据。
- 受限环境降级：离线环境无法安装第三方护栏库时，在测试套件中编写静态 AST/正则 import 检查测试替代，并在 `docs/CODING_STANDARDS.md` 记录限制与替换条件。
