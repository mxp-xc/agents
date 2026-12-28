# Agents Workflow

个人 agents workflow 能力库，用来维护通用指令、可复用的 `skills`、专用 `agents` 和可执行 `commands`。

## 目录

- `instructions/`: 个人指令、生成模板及各 harness 配置。
- `src/`: 仓库级 CLI `agentctl` 的实现。
- `skills/`: 可复用技能。每个技能聚焦一种稳定能力或工作方法。
- `agents/`: 专用 agent 配置。每个 agent 定义角色、边界、输入输出和协作方式。
- `commands/`: 可直接触发的 workflow 命令。每个命令描述触发场景、步骤和验收方式。
- `docs/`: 能力介绍、维护约定和限制，按目录和主题组织，见[文档索引](docs/README.md)。
- `learning/`: 隔离的学习、调研和选型材料，不参与任何 skill、agent 或 command 的发现与执行；结论稳定后再提炼到能力目录。

## 约定

- 能力内容以 Markdown 为主；仓库级 CLI 使用 Python 和 uv。
- 文件名使用小写短横线，例如 `code-review.md`。
- 新增能力时优先补齐使用场景、输入、输出、约束和验证方式。
- 临时产物按[公共指令](instructions/shared.md#工具与临时文件)中的规则存放。

## 个人全局指令

各客户端的全局指令由公共指令 [instructions/shared.md](instructions/shared.md) 加上对应 target 的追加内容组成：

| 客户端                  | 全局指令文件                                                                  |
| ----------------------- | ----------------------------------------------------------------------------- |
| Antigravity（App、CLI） | `~/.gemini/config/GEMINI.md`                                                  |
| Codex                   | `~/.codex/AGENTS.md`                                                          |
| Claude Code             | `~/.claude/CLAUDE.md`                                                         |
| DeepSeek harness        | `~/.dsh/AGENTS.md`                                                            |
| OpenCode                | `~/.config/opencode/AGENTS.md`                                                |
| WorkBuddy               | `~/.workbuddy/CODEBUDDY.md`（magpie 改写 `~/.workbuddy/app/app-config.json`） |

修改源文件后，经用户确认再运行 `uv run agentctl instructions sync --magpie`；启动新会话以加载最新指令。

`agentctl instructions` 默认把完整指令写到上述全局路径；加 `--magpie` 时改为写入 magpie Library，由 magpie 写进各 agent；开发测试可显式使用仓库内的测试目标配置。维护个人指令、运行 CLI 和迁移到真实路径前，先阅读[个人指令维护说明](docs/instructions/README.md)。

## 快速开始

1. 在 `skills/` 记录可复用能力。
2. 在 `agents/` 记录面向任务或角色的 agent。
3. 在 `commands/` 记录可执行工作流。
4. 在 `learning/` 隔离尚未固化的研究结论。
