# mxc-setup 维护说明

面向个人项目的模块化初始化技能，按注册表组织独立初始化项。运行时规则以 [SKILL.md](../../skills/mxc-setup/SKILL.md) 为准，通用要求见 [Skill 通用维护约定](README.md)。

## 目录职责

| 位置                                                                                        | 职责（单一事实源）                                                                               |
| ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| [SKILL.md](../../skills/mxc-setup/SKILL.md)                                                 | 仅手动触发配置、公共盘点、模块注册表、模块间衔接与收尾                                           |
| [references/local-agents-rules.md](../../skills/mxc-setup/references/local-agents-rules.md) | `local-agents-rules` 模块：忽略规则、`AGENTS.local.md` 与 `AGENTS.md` 入口及完成标准             |
| [references/worktree-cli.md](../../skills/mxc-setup/references/worktree-cli.md)             | `worktree-cli` 模块：新建 worktree 时自动装依赖、拷贝/链接环境变量与本地文件的核心目标与验证要求 |
| [agents/openai.yaml](../../skills/mxc-setup/agents/openai.yaml)                             | 英文 UI 文案与 `allow_implicit_invocation: false`                                                |

## 扩展约定

后续新增个人项目初始化模块时：

1. 在 `skills/mxc-setup/references/` 下新增 `<module>.md`，写明目标、核心约束与完成标准，保留实现弹性，不写过度细碎的微管理规则。
2. 在 [SKILL.md](../../skills/mxc-setup/SKILL.md) 的模块注册表中新增一行，如有跨模块衔接则在“模块衔接”中声明。
3. 同步检查上表、[SKILL.md](../../skills/mxc-setup/SKILL.md) 的 `description`、[agents/openai.yaml](../../skills/mxc-setup/agents/openai.yaml) 与 [docs/README.md](../README.md) 的登记描述。

## 维护边界

- 仅手动触发：`SKILL.md` 设置 `disable-model-invocation: true`，`agents/openai.yaml` 设置 `allow_implicit_invocation: false`，`description` 保持面向人类的一行英文概要。
- 轻约束与通用性：聚焦目标与必要底线，把实现方式交给 agent 按目标仓库现状自由发挥；不硬编码特定语言样板、固定脚本路径或具体业务仓库名。
- 独立分发：`skills/mxc-setup/` 内不引用仓库外层的 `docs/`、`learning/` 或 `AGENTS.md`，不出现未随包分发的 `$skill` 引用。

## 验证方式

1. 核对 `SKILL.md` frontmatter 包含 `disable-model-invocation: true`，`agents/openai.yaml` 中 `allow_implicit_invocation` 为 `false`。
2. 运行分发洁净与空白检查（新增文件先通过 `git add -N` 纳入检查，避免 `git diff --check` 漏检未跟踪文件）：
   ```bash
   rg -n '\]\((\.\./|/)|\$[a-z]{2,}[a-z0-9-]*|[—–]' skills/mxc-setup/SKILL.md skills/mxc-setup/references
   git add -N skills/mxc-setup docs/skills/mxc-setup.md && git diff --check
   ```
3. 冒烟验证：在临时 Git 仓库中执行一次完整初始化，验证 `AGENTS.local.md` 忽略与 `AGENTS.md` 入口，以及临时 `git worktree add` 中运行 `init` 后的依赖安装、拷贝/链接与幂等性。
