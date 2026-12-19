# code-architecture 维护说明

修改工作流、档位判定标准、参考文件索引或展示文案前先读本文，再定位对应文件。运行时规则以 [SKILL.md](../../skills/code-architecture/SKILL.md) 为准。

通用要求见 [Skill 通用维护约定](README.md)。

## 能力定位

- 自主触发（model-invoked）：面向新建项目、新增独立业务模块、未上线早期代码结构整理，以及既有系统补齐规范与架构护栏的场景；不设置 `disable-model-invocation: true`。
- 职责范围：覆盖目录骨架与分层边界、技术栈关键选型、落盘 `docs/CODING_STANDARDS.md`、接入自动化架构护栏并交付标杆垂直切片。

## 目录职责与单一事实源

| 位置 | 单一事实源职责 |
| --- | --- |
| [SKILL.md](../../skills/code-architecture/SKILL.md) | 触发指针、按需加载路由图、执行步骤与完成标准、通用边界规则、核心底线与降级策略 |
| [references/architecture-principles.md](../../skills/code-architecture/references/architecture-principles.md) | 初始化分支、运行阶段策略、架构档位与通用阈值、目录二分边界、统一响应与错误边界、规则归属与反过度设计检查 |
| [references/ddd-guide.md](../../skills/code-architecture/references/ddd-guide.md) | 界限上下文拆分、模块内四层结构、跨模块协作、L1/L2 裁剪对照与假 DDD 反模式 |
| [references/coding-standards-template.md](../../skills/code-architecture/references/coding-standards-template.md) | 目标仓库 `docs/CODING_STANDARDS.md` 规范模板 |
| [references/stacks/java.md](../../skills/code-architecture/references/stacks/java.md) | Java / Spring Boot 目录示例、起手选型、正反模式与自动化护栏 |
| [references/stacks/python.md](../../skills/code-architecture/references/stacks/python.md) | Python / FastAPI / CLI 目录示例、异常与迁移规范及自动化护栏 |
| [references/stacks/typescript-web.md](../../skills/code-architecture/references/stacks/typescript-web.md) | 前端 Web（Vite SPA 默认选型、数据流与错误边界）与 Node/TS 后端目录示例、错误模型及自动化护栏 |
| [agents/openai.yaml](../../skills/code-architecture/agents/openai.yaml) | 展示名称、简述、默认提示词与 `allow_implicit_invocation: true` 策略 |

## 扩展约定

新增技术栈支持时，在 `skills/code-architecture/references/stacks/` 下添加 `<stack>.md`（包含目录结构示例、依赖图、适用形态的响应/错误边界接入、可运行机械护栏配置及验证命令），并在 [SKILL.md](../../skills/code-architecture/SKILL.md) 的按需加载路由图和上表中登记。

## 写作与维护原则

- 渐进式披露与消除重复：`SKILL.md` 只保留工作流步骤、完成标准、读取路由指针与核心底线，不在 `SKILL.md` 重复展开 `architecture-principles.md`、`ddd-guide.md` 与 `references/stacks/*.md` 的规则及具体技术栈细节。
- 视觉优先：优先用伪代码分支（`if/else`）、调用树、ASCII 依赖图、浅层文件树和 `diff` 正反例替代大段文字叙述。
- 独立分发：所有引用落在 `skills/code-architecture/` 内部，不回链仓库外层 `docs/`、`AGENTS.md` 或 `instructions/`，不出现特定业务项目私有词。

## 修改与验证

1. 核对 `SKILL.md` frontmatter 未启用 `disable-model-invocation: true`，且 `agents/openai.yaml` 中 `allow_implicit_invocation` 为 `true`。
2. 检查 `skills/code-architecture/` 内全部相对链接目标均存在，且无越出目录的引用。
3. 运行仓库测试 `uv run python -m unittest discover -s tests`，确保全绿。
