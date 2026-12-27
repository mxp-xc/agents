# code-architecture 维护说明

修改工作流、架构选档、参考索引或展示文案前先读本文；运行时规则以 [SKILL.md](../../skills/code-architecture/SKILL.md) 为准，通用要求见 [Skill 通用维护约定](README.md)。

## 能力定位

- 自主触发（model-invoked）：面向新建项目、新增独立业务模块、未上线早期重整与存量系统补齐规范/护栏，不设 `disable-model-invocation: true`。
- 职责范围：覆盖模块与数据所有权边界、两档架构（普通项目 / DDD）、各栈选型与运行期陷阱、精简 `docs/CODING_STANDARDS.md` 与 `AGENTS.md` 指针、标杆垂直切片及带修复提示的自动化护栏。

## 目录职责与单一事实源

| 位置 | 单一事实源职责 |
| --- | --- |
| [SKILL.md](../../skills/code-architecture/SKILL.md) | 触发指针、入口分流、5 步闭环、门禁与离线降级 |
| [references/architecture-principles.md](../../skills/code-architecture/references/architecture-principles.md) | 阶段策略、两档判定与阈值、目录与数据红线、响应/错误协议、规则归属与反过度设计 |
| [references/ddd-guide.md](../../skills/code-architecture/references/ddd-guide.md) | 界限上下文拆包 4 问、跨模块协作、DDD 四层启用判据、骨架与聚合/调用锚点 |
| [references/coding-standards-template.md](../../skills/code-architecture/references/coding-standards-template.md) | 目标仓库精简版 `docs/CODING_STANDARDS.md` 模板 |
| [references/stacks/java.md](../../skills/code-architecture/references/stacks/java.md) | Java / Spring Boot 4 骨架、Gradle/选型与 Jimmer/jOOQ 约束 |
| [references/stacks/python.md](../../skills/code-architecture/references/stacks/python.md) | Python / FastAPI / CLI 骨架、Pydantic/ErrorCode 与 SQLAlchemy/Alembic 陷阱 |
| [references/stacks/typescript-frontend.md](../../skills/code-architecture/references/stacks/typescript-frontend.md) | TS 前端 SPA（Vite + React）与全栈（Next.js / TanStack Start）骨架、数据流与登录防环 |
| [references/stacks/typescript-backend.md](../../skills/code-architecture/references/stacks/typescript-backend.md) | TS / Node 独立后端与 Monorepo 骨架、Hono/Drizzle 选型与 `ErrorCode` 锚点 |
| [references/guardrails/java.md](../../skills/code-architecture/references/guardrails/java.md) | Spring Modulith 2.0 + ArchUnit 规则、Spotless/Checkstyle/NullAway、迁移校验与探针 |
| [references/guardrails/python.md](../../skills/code-architecture/references/guardrails/python.md) | `pyproject.toml` 内 `[tool.tach]`、AST 边界单测、Ruff/ty、Alembic 校验与探针 |
| [references/guardrails/typescript-frontend.md](../../skills/code-architecture/references/guardrails/typescript-frontend.md) | 前端/全栈 Oxc、`dependency-cruiser` 规则（含 `server-only` 与服务端门面）、防假绿陷阱与探针 |
| [references/guardrails/typescript-backend.md](../../skills/code-architecture/references/guardrails/typescript-backend.md) | 后端 Oxc、`dependency-cruiser` 规则、Drizzle 漂移门禁与探针 |
| [agents/openai.yaml](../../skills/code-architecture/agents/openai.yaml) | 英文展示文案、`default_prompt` 与 `allow_implicit_invocation: true` |

## 扩展与维护约定

- 新增技术栈时，成对补充 `references/stacks/<stack>.md` 与 `references/guardrails/<stack>.md`，并在 [SKILL.md](../../skills/code-architecture/SKILL.md) 对应步骤指针与上表中登记。
- 严格分层承载，避免跨文件复述：指针绑定在消费步骤内；工具级防假绿陷阱与对应配置同文件内聚；区分硬红线（Must）与默认起点（Default）。

## 修改与验证

1. 核对 `SKILL.md` frontmatter 未启用 `disable-model-invocation: true`，且 `agents/openai.yaml` 中 `allow_implicit_invocation` 为 `true`。
2. 运行链接与独立分发边界检查（确认 `skills/code-architecture/` 内全部相对链接存在且不越界）：

```bash
uv run --no-sync python -c "import pathlib, re; root = pathlib.Path('skills/code-architecture').resolve(); errs = [f'{p} -> {m.group(1)}' for p in root.rglob('*.md') for m in re.finditer(r'\[[^\]]+\]\(([^)]+)\)', re.sub(r'\`[^\`]+\`', '', re.sub(r'^\`{3,}.*?^\`{3,}', '', p.read_text(), flags=re.S|re.M))) if not m.group(1).startswith(('http://','https://','#')) and (not (t := (p.parent / m.group(1).split('#')[0]).resolve()).exists() or not t.is_relative_to(root))]; assert not errs, '\n'.join(errs); print('OK')"
```

3. 运行仓库测试 `uv run --no-sync python -m unittest discover -s tests`，确保全绿。
