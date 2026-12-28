# code-architecture 维护说明

修改工作流、架构原则、参考索引或展示文案前先读本文；运行时规则以 [SKILL.md](../../skills/code-architecture/SKILL.md) 为准，通用要求见 [Skill 通用维护约定](README.md)。

## 能力定位

- 自主触发（model-invoked）：面向新建项目、新增独立业务模块、未上线早期重整与存量系统补齐规范/护栏，不设 `disable-model-invocation: true`。
- 职责范围：面向 AI-Native 研发提供硬门面模块化垂直切片骨架、数据表所有权隔离、短事务与外部调用边界、高密路由版 `docs/CODING_STANDARDS.md`、`AGENTS.md` 指针、标杆垂直切片及带修复提示的双级机械护栏。

## 目录职责与单一事实源

| 位置                                                                                                              | 单一事实源职责                                                                                       |
| ----------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| [SKILL.md](../../skills/code-architecture/SKILL.md)                                                               | 触发指针、入口分流、5 步闭环、门禁与离线降级                                                         |
| [references/architecture-principles.md](../../skills/code-architecture/references/architecture-principles.md)     | 通用工程准则、目录与拆包协作、数据/空间红线、响应与错误协议、短事务与外部调用边界                    |
| [references/coding-standards-template.md](../../skills/code-architecture/references/coding-standards-template.md) | 目标仓库高密路由版 `docs/CODING_STANDARDS.md` 模板                                                   |
| [references/stacks/python.md](../../skills/code-architecture/references/stacks/python.md)                         | Python / FastAPI / CLI 自包含项目根、固定槽位、异步/事务/Alembic 与外部客户端落地方案                |
| [references/stacks/typescript.md](../../skills/code-architecture/references/stacks/typescript.md)                 | TypeScript 全栈单仓、Monorepo Live Types、前端 SPA 与独立后端落地方案                                |
| [references/stacks/java.md](../../skills/code-architecture/references/stacks/java.md)                             | Java / Spring Boot 单项目与 Gradle 多模块骨架、零 Lombok 纪律、Jimmer/jOOQ 与 Modulith 事件方案      |
| [references/guardrails/python.md](../../skills/code-architecture/references/guardrails/python.md)                 | `pyproject.toml` 内 `[tool.tach]` / Ruff / pytest 配置、`ty` 与 Alembic 校验命令、AST 边界单测与探针 |
| [references/guardrails/typescript.md](../../skills/code-architecture/references/guardrails/typescript.md)         | Oxlint / `tsrs` / Oxfmt、`dependency-cruiser` 统一前后端与全栈隔离规则、防假绿陷阱与双级验证探针     |
| [references/guardrails/java.md](../../skills/code-architecture/references/guardrails/java.md)                     | Spring Modulith + ArchUnit 核心边界、Spotless / JSpecify + NullAway、模块化分级测试与探针            |
| [agents/openai.yaml](../../skills/code-architecture/agents/openai.yaml)                                           | 英文展示文案、`default_prompt` 与 `allow_implicit_invocation: true`                                  |

## 扩展与维护约定

- 新增技术栈时，成对补充 `references/stacks/<stack>.md` 与 `references/guardrails/<stack>.md`，并在 [SKILL.md](../../skills/code-architecture/SKILL.md) 对应步骤指针与上表中登记。
- 严格分层承载，避免跨文件复述：指针绑定在消费步骤内；工具级防假绿陷阱与对应配置同文件内聚；区分硬红线（Must）与默认起点（Default）。

## 修改与验证

1. 核对 `SKILL.md` frontmatter 未启用 `disable-model-invocation: true`，`agents/openai.yaml` 中 `allow_implicit_invocation` 为 `true` 且全部 UI 文案为英文（`short_description` 25–64 字符）。
2. 运行链接与独立分发边界检查（确认 `skills/code-architecture/` 内全部相对链接存在且不越界、无外部 `$skill` 依赖引用）：

```bash
uv run python -c "import pathlib, re; root = pathlib.Path('skills/code-architecture').resolve(); errs = [f'{p} -> {m.group(1)}' for p in root.rglob('*.md') for m in re.finditer(r'\[[^\]]+\]\(([^)]+)\)', re.sub(r'\`[^\`]+\`', '', re.sub(r'^\`{3,}.*?^\`{3,}', '', p.read_text(), flags=re.S|re.M))) if not m.group(1).startswith(('http://','https://','#')) and (not (t := (p.parent / m.group(1).split('#')[0]).resolve()).exists() or not t.is_relative_to(root))]; assert not errs, '\n'.join(errs); print('OK')"
```

3. 运行仓库测试 `uv run python -m unittest discover -s tests` 与格式化校验 `uv run agentctl fmt --check`，确保全绿。
