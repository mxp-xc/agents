# cold-read 维护说明

面向需要脱离当前对话留存或交接的独立交付物（方案、设计文档、计划、ADR、项目文档、代码注释、交接 Prompt、PR/Issue 正文、Skill 等），清除对话耦合与悬空指代，并按读者边界改写为自包含表达或经核实的链接。运行时规则以 [SKILL.md](../../skills/cold-read/SKILL.md) 为准，通用维护要求见 [Skill 通用维护约定](README.md)。

## 目录职责

| 位置 | 职责（单一事实源） |
| --- | --- |
| [SKILL.md](../../skills/cold-read/SKILL.md) | 触发配置、读者边界定义、处理规则、引用形式、保护边界与执行步骤 |
| [agents/openai.yaml](../../skills/cold-read/agents/openai.yaml) | 英文 UI 文案与 `allow_implicit_invocation: false` |

## 维护边界

- 仅手动触发：`SKILL.md` 设置 `disable-model-invocation: true`，`agents/openai.yaml` 设置 `allow_implicit_invocation: false`，避免在 Markdown 为主的仓库中被隐式高频触发，同时保持零常驻上下文开销。
- 与 `clean-cut` 的分工：`cold-read` 只处理交付文本与链接自包含，不改动代码逻辑或配置值；`clean-cut` 负责一步到位清除过渡态与历史遗留。
- 独立分发：`skills/cold-read/` 内不引用仓库外层的 `docs/`、`learning/` 或 `AGENTS.md`，也不强依赖其他未随包分发的 `$skill`。

## 验证方式

1. 核对 `SKILL.md` frontmatter 已设置 `disable-model-invocation: true`，`description` 为面向人的单行英文摘要；`agents/openai.yaml` 全部 UI 文案为英文且 `allow_implicit_invocation: false`。
2. 检查外链、分发洁净度以及空白格式：
   ```bash
   rg -n '\]\((\.\./|/)|\$[a-z]{2,}[a-z0-9-]*' skills/cold-read/SKILL.md
   git diff --check
   ```
3. 冒烟验证：
   - 取一份带会话代号（如“方案 B”“策略 1+2.2”“V2”）、相对时间与模糊代码指代的草稿，分别以“同仓读者”与“不绑定仓库的读者”执行一次，确认过程噪声被删除、有效代号全文统一展开、同仓模式替换为经核实的相对路径链接、纯方案模式无仓库路径残留。
   - 草拟直接复制的正文（如 PR/Issue 正文或交接 Prompt）时，成品不混入修改清单，待补缺口在成品外单行提示。
   - 编辑 Skill 目录文件时走“独立分发包”边界，不引入 `../../docs/` 等包外链接。
   - 在 worktree 中产出的持久化文档运行 `rg -n '/Users/|/tmp/|\.t3/worktrees' <产物>` 零命中。
