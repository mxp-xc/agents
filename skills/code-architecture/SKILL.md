---
name: code-architecture
description: "Design or restructure modular code architecture and automated boundary guardrails (tach, dependency-cruiser, Spring Modulith, ArchUnit). Use when bootstrapping a repo, adding or splitting business modules, untangling pre-launch code, or setting up docs/CODING_STANDARDS.md."
---

# 代码架构与模块化边界

## 入口分流

先检查目标仓库是否存在 `docs/CODING_STANDARDS.md`（或其他明确架构规范）：

- **已有规范**：遵循既有约定，跳过全仓蓝图重建。新增或拆分模块时先读 [architecture-principles.md](references/architecture-principles.md)（拆包 4 问与边界红线）及第 2 步对应栈参考，落地后同步更新 `docs/CODING_STANDARDS.md` 与护栏模块配置；补齐护栏时读第 4 步对应手册；完成后均执行第 5 步全量验证。
- **无规范（存量代码或全新项目）**：依次完成以下 5 步。

## 执行步骤

### 1. 盘点现状与定型拓扑

读取 [architecture-principles.md](references/architecture-principles.md)，盘点 `AGENTS.md`、`GLOSSARY.md`、`docs/adr/`、存量代码与构建脚本，明确 4 项现状（空仓标明为空）：

- 仓库形态（全新项目 / 存量无规范）与运行阶段（未上线早期 / 已上线；缺信息时默认未上线早期并在蓝图写明假设）。
- 部署拓扑与入口形态（单应用 / 全栈单仓 / Monorepo；HTTP / SSE / Worker / CLI）及既有模块边界。
- 持久层、迁移方案与外部服务调用需求（无 DB 或无外部依赖标明无）。
- 既有构建、lint、类型与测试命令。

默认采用单一主干架构（硬门面模块化单体 + 垂直切片）。完成标准：已输出 4 项盘点结果与运行阶段。

### 2. 输出 1 页架构蓝图

仅加载命中的技术栈参考（多语言或 Monorepo 按子包分别加载）：

- Python（FastAPI / 异步服务 / CLI）：[stacks/python.md](references/stacks/python.md)
- TypeScript（全栈 Web / 前端 SPA / 独立后端 / Monorepo）：[stacks/typescript.md](references/stacks/typescript.md)
- Java / Spring Boot：[stacks/java.md](references/stacks/java.md)

输出 1 页架构蓝图，覆盖 5 项（偏离默认起点时写明理由）：

1. **目录骨架与表归属**：项目根边界、模块固定槽位、根包设施映射及各模块独占表清单。
2. **依赖方向与门面拓扑**：模块公开门面、单向依赖图与跨模块事件通道。
3. **响应与错误协议**：业务异常通道、HTTP `2xx` 信封（或已上线系统既有契约）与非 HTTP 入口错误边界。
4. **横切与持久化选型**：ORM/迁移、校验、鉴权/追踪、短事务与外部客户端防腐边界。
5. **状态建模与双级验证**：核心状态枚举/判别联合位置，以及秒级无容器内循环与全量外循环验证命令。

**门禁**：无规范仓库将蓝图交用户确认后再进入第 3 步；用户要求端到端直接落地或处于非交互子任务时，直接推进并在汇报中说明依据。

完成标准：蓝图覆盖 5 项，已获确认或已记录直接推进的依据。

### 3. 落盘路由规范与标杆垂直切片

读取 [coding-standards-template.md](references/coding-standards-template.md)，在目标仓库创建或补齐精简版 `docs/CODING_STANDARDS.md`。若目标仓库存在 `AGENTS.md`（或空仓初始化新建 `AGENTS.md`），补 1 行指针指向规范文档与验证命令。

同步落盘目录骨架与 1 个标杆垂直切片，使受保护目录与模块真实存在：

- **全新项目**：选取 1 个核心用例实现端到端纵向切片（含关系型 DB 时附首条基线迁移）及单测/离线集成测试；纯前端交付贯穿路由、页面、数据 Hook 与请求客户端的切片（配真实后端或 MSW 测试）。
- **未上线早期重整**：体量可控时一次全部迁入目标模块骨架；仅当存量规模超出单次范围时，先重整 1 个核心模块并用护栏基线冻结剩余存量，在 `docs/CODING_STANDARDS.md` 登记豁免与清理条件。
- **已上线补规范与护栏**：保持既有接口契约、HTTP 状态码与表结构兼容，以既有核心用例作为验证切片，存量豁免项登记在 `docs/CODING_STANDARDS.md`。

完成标准：`docs/CODING_STANDARDS.md` 已落盘（仓库存在或新建 `AGENTS.md` 时已补指针）；受保护目录与标杆切片就位且业务测试通过。

### 4. 接入带修复提示的机械护栏与 `red-green` 探针实测

仅读取命中的护栏手册（其他语言选用等价静态依赖与类型检查工具）：

- Python：[guardrails/python.md](references/guardrails/python.md)
- TypeScript（全栈 / 前端 / 后端 / Monorepo）：[guardrails/typescript.md](references/guardrails/typescript.md)
- Java / Spring Boot：[guardrails/java.md](references/guardrails/java.md)

按护栏手册接入最小核心边界（跨模块门面、接入层禁直触表/仓储、业务与基建禁反向依赖）及防假绿配置；仅对仓库当前真实存在的目录与半区声明规则，不预埋未建槽位；自定义报错规则附简明修复提示。

**`red-green` 探针实测**：按对应护栏手册插入一条临时架构越界引用，确认架构检查非零报红并输出修复提示，随后撤销并复跑全绿。

完成标准：护栏已挂入默认验证脚本并完成架构越界 `red-green` 实测；`docs/CODING_STANDARDS.md` 已回填准确命令与基线/豁免记录。

### 5. 全量验证与交接

执行完整构建、静态检查、类型检查、架构护栏、测试与数据库迁移校验命令，对照 `docs/CODING_STANDARDS.md` 核对文件归属、依赖方向、表所有权与错误边界（无可用 DB 或容器环境时，真库集成测试与迁移校验显式标注跳过并在汇报中列出，不计入退出码 0）。

完成标准：全部已执行命令退出码为 0；最终汇报列出落盘文件、每条命令及退出码（含跳过项与原因），接入或修改护栏时用 1 行确认探针命中的规则名并已恢复全绿。

## 离线降级策略

无法安装第三方护栏库时，在测试套件中编写静态 AST/import 检查单测替代，并在 `docs/CODING_STANDARDS.md` 记录限制与替换条件。
