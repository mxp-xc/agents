# project-atlas 维护说明

面向需要快速接手既有代码仓的开发者，通过只读分析产出分层 Markdown 档案与离线 HTML 展示文档。运行时规则以 [SKILL.md](../../skills/project-atlas/SKILL.md) 为准，通用维护要求见 [Skill 通用维护约定](README.md)。

## 目录职责

| 位置                                                                                        | 职责（单一事实源）                                                          |
| ------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| [SKILL.md](../../skills/project-atlas/SKILL.md)                                             | 触发配置、边界与安全护栏、阶段 0 盘点与授权、5 步执行流与降级               |
| [references/evidence-sources.md](../../skills/project-atlas/references/evidence-sources.md) | 运行期证据来源、生产防全扫与脱敏规则、`evidence_sources` 字段定义           |
| [references/perspectives.md](../../skills/project-atlas/references/perspectives.md)         | 状态枚举、目录与 Frontmatter 规范、视角与落点映射、避坑门槛、跨项目裁剪     |
| [references/presentation.md](../../skills/project-atlas/references/presentation.md)         | HTML 分页规则、`presentation` 跨页契约、内联 SVG 与离线约束、结构校验与修复 |
| [agents/openai.yaml](../../skills/project-atlas/agents/openai.yaml)                         | 英文 UI 文案与 `allow_implicit_invocation: false`                           |

## 维护边界

- 仅手动触发：`SKILL.md` 设置 `disable-model-invocation: true`，`agents/openai.yaml` 设置 `allow_implicit_invocation: false`，避免日常开发被隐式触发。
- 规则与展示分离：只含 Markdown 规则，不引入前端构建链或中间 JSON；子 Agent 直接写各自特性目录，主 Agent 汇总精简摘要，避免大项目撑满单个上下文；跨页视觉与导航契约落盘到 `sources/index.md` frontmatter，保证增量更新一致且无需读取大 HTML。
- 独立分发：`skills/project-atlas/` 内不引用仓库外层的 `docs/`、`learning/` 或 `AGENTS.md`，不出现具体业务项目名称或未随包分发的 `$skill` 强依赖。

## 验证方式

1. 核对 `SKILL.md` frontmatter 已设置 `disable-model-invocation: true`，`agents/openai.yaml` 中 `allow_implicit_invocation` 为 `false`。
2. 运行外链与分发洁净检查，确认无越出目录链接、无未随包分发的 `$skill` 引用，且 `git diff --check` 无空白错误：
   ```bash
   rg -n '\]\((\.\./|/)|\$[a-z]{2,}[a-z0-9-]*' skills/project-atlas/SKILL.md skills/project-atlas/references
   ```
3. 冒烟验证：在小型代码仓执行一次，检查 `docs/atlas/sources/` 目录树与 frontmatter 字段，以及 `references/presentation.md` 中的 HTML 闭合、锚点与跨页 `href` 检查全部通过。
