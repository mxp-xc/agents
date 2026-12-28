# self-contained 维护说明

面向需要脱离当前对话或当前主机留存、迁移、交接的独立交付物（方案、设计文档、计划、ADR、项目文档、代码注释、交接 Prompt、PR/Issue 正文、Skill，以及源码、脚本、配置文件与测试），清除对话耦合与本机宿主绑定，按交付边界改写为自包含表达、经核实的链接或可移植路径解析。运行时规则以 [SKILL.md](../../skills/self-contained/SKILL.md) 为准，通用维护要求见 [Skill 通用维护约定](README.md)。

## 目录职责

| 位置                                                                                       | 职责（单一事实源）                                         |
| ------------------------------------------------------------------------------------------ | ---------------------------------------------------------- |
| [SKILL.md](../../skills/self-contained/SKILL.md)                                           | 触发配置、交付边界、保护边界、4 步流程与分支路由指针       |
| [references/prose.md](../../skills/self-contained/references/prose.md)                     | 文本与文档的悬空指代定义、处置规则与引用形式规范           |
| [references/code-and-config.md](../../skills/self-contained/references/code-and-config.md) | 允许依赖的已知约定、5 类宿主绑定排查改写规则与代码验证要求 |
| [agents/openai.yaml](../../skills/self-contained/agents/openai.yaml)                       | 英文 UI 文案与 `allow_implicit_invocation: false`          |

## 维护边界

- 仅手动触发：`SKILL.md` 设置 `disable-model-invocation: true`，`agents/openai.yaml` 设置 `allow_implicit_invocation: false`，避免在日常读写文档与代码时被隐式高频触发，同时保持零常驻上下文开销。
- 与 `clean-cut` 的分工：前者处理交付物换会话、换机器后能否读懂和运行；后者处理交付后有没有残留过渡态、中间产物、旧内容与保姆式/防御式冗余。
- 独立分发：`skills/self-contained/` 内不引用仓库外层的 `docs/`、`learning/` 或 `AGENTS.md`，也不强依赖其他未随包分发的 `$skill`。

## 验证方式

1. 核对 `SKILL.md` frontmatter 已设置 `disable-model-invocation: true`，`description` 为面向人的单行英文摘要；`agents/openai.yaml` 全部 UI 文案为英文、`short_description` 在 25–64 字符内且 `allow_implicit_invocation: false`。
2. 检查外链、分发洁净度以及空白格式：
   ```bash
   rg -n '\]\((\.\./|/)|\$[a-z]{2,}[a-z0-9-]*' skills/self-contained/SKILL.md skills/self-contained/references
   git diff --check
   ```
3. 冒烟验证：
   - 文本分支：取一份带会话代号（如“方案 B”“策略 1+2.2”“V2”）、相对时间与模糊代码指代的草稿，分别以“同仓协作”与“脱离仓库的交付物”执行一次，确认过程噪声被删除、有效代号全文统一展开、同仓模式替换为经核实的相对路径链接、脱离仓库模式无仓库路径残留。
   - 文本成品形态：草拟直接复制的正文（如 PR/Issue 正文或交接 Prompt）时，成品不混入修改清单，待补缺口在成品外单行提示。
   - 独立分发包边界：编辑 Skill 目录文件时走“独立分发包”边界，不引入 `../../docs/` 等包外链接，包内脚本只锚定自身文件位置。
   - 代码与配置分支：取一段含 `/Users/<name>/.codex` 硬编码路径、仓库绝对路径、裸相对路径 `open("config/a.yaml")` 及绝对路径 shebang 的代码/配置，确认用户目录优先官方覆盖变量再回落默认子路径且核实了 `~` 展开，程序自带资源锚定当前文件位置，目标项目定位使用 `.git` 存在性检查（兼容 worktree）或 `git rev-parse --show-toplevel`，并保留 CLI 用户输入路径的 CWD 语义。
   - 被忽略文件引用：在文档链接与代码读取中分别放入被 `.gitignore` 忽略的文件路径，确认文档判为悬空指代并改写/迁入受控文件，代码区分自动生成或可选覆盖文件与非法静态依赖。
   - 本机路径回扫：对持久化文档和代码产物运行 `rg -n '/Users/|/home/|C:\\Users\\|/tmp/|worktrees' <产物>`，确认每处命中均有明确判定（已改写，或属于占位示例/反例、检测规则本身、合法系统路径）。
