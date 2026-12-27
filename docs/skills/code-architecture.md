# code-architecture 维护说明

修改工作流、档位判定标准、参考文件索引或展示文案前先读本文，再定位对应文件。运行时规则以 [SKILL.md](../../skills/code-architecture/SKILL.md) 为准。

通用要求见 [Skill 通用维护约定](README.md)。

## 能力定位

- 自主触发（model-invoked）：面向新建项目、新增独立业务模块、未上线早期代码结构整理，以及既有系统补齐规范与架构护栏的场景；不设置 `disable-model-invocation: true`。
- 职责范围：覆盖目录骨架与分层边界、技术栈选型与运行期陷阱、落盘 `docs/CODING_STANDARDS.md`、交付标杆垂直切片及接入自动化架构护栏。

## 目录职责与单一事实源

| 位置 | 单一事实源职责 |
| --- | --- |
| [SKILL.md](../../skills/code-architecture/SKILL.md) | 触发指针、5 步闭环（含极简平铺早退与按步内联指针）、硬红线（Must）与默认起点（Default）总纲、降级策略 |
| [references/architecture-principles.md](../../skills/code-architecture/references/architecture-principles.md) | 初始化 A/B/C 分流、运行阶段策略、4 档位判定表与默认阈值、三区目录拓扑与空间红线、三层响应与错误边界、规则归属与反过度设计 5 检 |
| [references/ddd-guide.md](../../skills/code-architecture/references/ddd-guide.md) | 界限上下文拆包 4 问、四层目录骨架与门面拓扑、聚合行为锚点、写/读调用树、跨模块协作与 L1/L2 裁剪对照 |
| [references/coding-standards-template.md](../../skills/code-architecture/references/coding-standards-template.md) | 目标仓库 `docs/CODING_STANDARDS.md` 规范模板 |
| [references/stacks/java.md](../../skills/code-architecture/references/stacks/java.md) | Java / Spring Boot 包骨架（L1 DDD + 单域映射）、起手选型与运行期陷阱 |
| [references/stacks/python.md](../../skills/code-architecture/references/stacks/python.md) | Python / FastAPI / CLI 骨架（务实分层 + L1 DDD 映射）、`ErrorCode` 与 `NAMING_CONVENTION` 锚点、SQLAlchemy/Alembic 陷阱 |
| [references/stacks/typescript-frontend.md](../../skills/code-architecture/references/stacks/typescript-frontend.md) | TypeScript 前端 Web（Vite/React 默认选型与 Next/Nuxt/Vue 适配、`routes / features` 骨架、数据流与登录防环） |
| [references/stacks/typescript-backend.md](../../skills/code-architecture/references/stacks/typescript-backend.md) | TypeScript / Node 后端（Hono/Drizzle 选型、L1 DDD 与单域映射、Hono `onError`/Node 原生 TS 约束与 `ErrorCode` 锚点） |
| [references/guardrails/java.md](../../skills/code-architecture/references/guardrails/java.md) | Java 机械护栏（ArchUnit 规则与单域裁剪、Spotless/Checkstyle/NullAway 陷阱、验证命令与 `red-green` 探针） |
| [references/guardrails/python.md](../../skills/code-architecture/references/guardrails/python.md) | Python 机械护栏（`pyproject.toml` Ruff/import-linter 务实分层与 L1 DDD 合约、Alembic 漂移校验与 `red-green` 探针） |
| [references/guardrails/typescript-frontend.md](../../skills/code-architecture/references/guardrails/typescript-frontend.md) | 前端 Oxc（Oxlint + tsrs + Oxfmt）与 `dependency-cruiser` 规则、防假绿陷阱及 `@/` 别名探针 |
| [references/guardrails/typescript-backend.md](../../skills/code-architecture/references/guardrails/typescript-backend.md) | 后端纯净版 Oxc 与 `dependency-cruiser` 规则（DDD + 单域务实分层）、Drizzle 漂移门禁及 `#/` 别名探针 |
| [agents/openai.yaml](../../skills/code-architecture/agents/openai.yaml) | 英文展示文案、按需适配型 `default_prompt` 与 `allow_implicit_invocation: true` 策略 |

## 扩展约定

新增技术栈支持时，在 `skills/code-architecture/references/stacks/<stack>.md` 添加设计骨架与运行期陷阱，在 `skills/code-architecture/references/guardrails/<stack>.md` 添加对应机械护栏配置、工具防假绿陷阱、验证命令与 `red-green` 探针，并在 [SKILL.md](../../skills/code-architecture/SKILL.md) 对应步骤指针与上表中登记。

## 写作与维护原则

- **按阶段与分支渐进披露**：指针直接绑定在消费它的执行步骤内，防止首轮预加载无关参考；设计决策与护栏配置按阶段拆分，工具级防假绿陷阱与对应配置同文件内聚。
- **高信噪比与正向锚点**：优先用伪代码分支、单向依赖图、调用树与 5–8 行正向代码锚点，不堆积跨语言重复样板类或否定式教学 `diff`。
- **区分红线与默认起点**：显式标注不可妥协的架构红线（Must）与可按场景调整的默认起点（Default）。
- **独立分发**：所有引用落在 `skills/code-architecture/` 内部，不回链仓库外层 `docs/`、`AGENTS.md` 或 `instructions/`，不出现特定业务项目私有词。

## 修改与验证

1. 核对 `SKILL.md` frontmatter 未启用 `disable-model-invocation: true`，且 `agents/openai.yaml` 中 `allow_implicit_invocation` 为 `true`。
2. 运行链接与独立分发边界检查（确认 `skills/code-architecture/` 内全部相对链接存在且不越出目录）：

```bash
uv run --no-sync python -c "import pathlib, re; root = pathlib.Path('skills/code-architecture').resolve(); errs = [f'{p} -> {m.group(1)}' for p in root.rglob('*.md') for m in re.finditer(r'\[[^\]]+\]\(([^)]+)\)', re.sub(r'\`[^\`]+\`', '', re.sub(r'^\`{3,}.*?^\`{3,}', '', p.read_text(), flags=re.S|re.M))) if not m.group(1).startswith(('http://','https://','#')) and (not (t := (p.parent / m.group(1).split('#')[0]).resolve()).exists() or not t.is_relative_to(root))]; assert not errs, '\n'.join(errs); print('OK')"
```

3. 运行仓库测试 `uv run --no-sync python -m unittest discover -s tests`，确保全绿。
