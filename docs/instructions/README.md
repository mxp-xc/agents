# 个人指令维护

指令目标、公共指令和追加内容的含义见[个人指令术语](../../GLOSSARY.md)。

`agentctl instructions` 把公共指令和各 target 的追加内容拼成普通 Markdown，不启动 harness，不执行或上传源文件中的内容。默认整份写入各 harness 的全局指令路径；加 `--magpie` 时改为写入 magpie Library，由 magpie 写进各 agent；开发测试时通过 `--test` 显式切换到仓库内的 `generated/`，该目录是被 Git 忽略的可重建产物。

## 源文件

- `instructions/shared.md`：公共指令，纯 Markdown，所有 target 共用。`{{ }}` 等内容原样输出，不做任何替换。
- `instructions/agents/<target>.toml`：target 文件名即 CLI 中的名称。只允许 `[agentctl.*]` 控制配置与可选的 `[instructions]` 表：`[agentctl.target]` 的 `value` 是正式目标路径，`test_value` 是测试路径；可选 `[agentctl.magpie]` 的 `id` 指定 magpie 中的 agent id，省略时与 target 名称相同；可选 `[instructions]` 的 `append` 字符串提供该 target 独有的追加内容（省略或为空白时视作无追加内容；含反斜杠或双引号的 Markdown 建议用 TOML 多行字面量字符串 `'''...'''` 保留原文）。出现其他表或目录中残留独立 `.md` 文件会报错。
- `instructions/config.toml`：共用控制配置。`[agentctl.config-dir]` 是共享配置目录，`[agentctl.magpie]` 是 magpie Library 目录，`[agentctl.state-dir]` 是 `--magpie` 时的记录文件目录，均按 `value`/`test_value` 区分正式与测试路径。
- `instructions/config/`：随指令同步的共享配置（如 `references/coding-standards.md`），按目录结构原样镜像到 `[agentctl.config-dir]`，两种同步方式都会写入。公共指令中引用这些文件时直接写正式路径 `~/.config/mxc/...`，`--test` 生成的指令里也是正式路径。

拼接规则与 magpie 一致：公共指令去掉首尾空白，有追加内容时空一行接上去掉首尾空白的追加内容，结尾保留一个换行。追加内容只能放在末尾，需要放在某个章节中间的规则应写进公共指令，或在追加内容里自带标题说明适用范围。若存在冲突，文件中出现的先后顺序不保证改变各 harness 的指令优先级。

当前有追加内容的 target 为 Codex（GitHub 工具、RTK 和 T3 Code 前端委派）与 Antigravity（T3 Code 子任务委派、后端开发委派、review/难题委派和 CodeGraph 块）。通用 T3 Code 规则写在公共指令中，各处 T3 Code 规则均限定仅在 T3 Code 会话中适用。

CodeGraph 的 `<!-- CODEGRAPH_START -->` 到 `<!-- CODEGRAPH_END -->` 块对其他 harness 由 `codegraph install` 直接写进各 agent 文件并自行维护，不放进公共指令（使用 `--magpie` 时它与 magpie 块并存）；`codegraph install` 的 `antigravity` target 不写 `GEMINI.md`，因此 Antigravity 的 CodeGraph 说明单独放在 `instructions/agents/antigravity.toml` 的 `[instructions].append` 中，由 magpie 分发。

新增 harness 时添加一个 TOML 文件并配置正式与测试路径，CLI 会自动发现；magpie 中的 agent id 与文件名不同时补上 `[agentctl.magpie]`。配置文件和 Markdown 使用 UTF-8。

## 目标路径

六个 harness 的全局指令路径见各 target 的 TOML。

Antigravity 写入 `~/.gemini/config/GEMINI.md`，与 magpie 的 `agy` 一致（`antigravity.toml` 中 `[agentctl.magpie] id = "agy"`）。官方文档中 App 和 CLI 读取 `~/.gemini/{AGENTS,GEMINI}.md` 与 `~/.gemini/config/{AGENTS,GEMINI}.md` 四个全局文件并叠加加载，IDE 及扩展只读 `~/.gemini/` 下的两个，不读 `config/` 下的。因此这里的指令只对 App 和 CLI 生效。四个文件只保留这一个，其余存在时内容会重复加载并占用 20,000 token 的规则预算；magpie 中也只开启 `agy`，不开启 `antigravity`。单文件上限 24 KB，超出按行截断。

WorkBuddy 桌面端通过内置 CodeBuddy CLI 读取 `~/.workbuddy/CODEBUDDY.md`，该文件是用户级全局指令；桌面端的"记忆"使用 `~/.workbuddy/memory/`，与个人指令不是同一套内容。magpie 不写 `CODEBUDDY.md`，而是把指令写进 `~/.workbuddy/app/app-config.json` 的 `personalization.customPrompt`；使用 `--magpie` 时 `CODEBUDDY.md` 中只保留 CodeGraph 块，避免两处重复。

相对路径相对于项目根目录，支持 `~` 和环境变量展开。正式目标的父目录必须预先存在；测试目标、`[agentctl.config-dir]` 和 magpie 追加文件的父目录在写入时自动创建，dry-run 和 check 不创建目录。指定 `--test` 时，所有用到的路径配置都必须提供 `test_value`，缺少时立即报错，避免意外回退到正式路径。

## 两种同步方式

写入正式路径的 `sync` 须经用户明确授权后执行，agent 不得自行运行；`--test`、`--dry-run` 和 `check` 不受此限制。当前正式环境使用 magpie，agent 运行 `sync` 和 `check` 时默认加 `--magpie`，用户另有指定除外。

**默认方式**：每个 target 的完整指令整份写入其全局指令文件，文件中其他内容会被覆盖。不依赖任何扩展。

**`--magpie`**（magpie 扩展，当前正式环境使用，magpie 中已开启 claude、agy、codex、opencode、dsh、workbuddy）：
- 公共指令写入 `<Library>/instructions.md`，每个 target 的追加内容写入 `<Library>/instructions/<id>.md`；target 没有追加内容时删除该文件。
- 写入后执行 `magpie library sync`，由 magpie 把"公共指令 + 追加内容"写进各 agent 文件末尾的 `<!-- magpie:begin -->` 到 `<!-- magpie:end -->` 块中。只在有文件变化时执行；`--test` 和 `--dry-run` 不执行。
- magpie 命令先从 `PATH` 查找，找不到时使用 `/Applications/magpie.app/Contents/MacOS/magpie`。
- magpie 只给在界面中开启了共享指令的 agent 写入。agentctl 不切换开关，只读取 `~/.config/magpie/library.json` 提示未开启的 target。
- 记录文件放在 `[agentctl.state-dir]/magpie/` 下，不写进 magpie Library，避免随 magpie 的同步上传。
- magpie 会把 Library 同步到云端，指令内容会随之上传。

## 日常操作

从仓库根目录运行：

```bash
uv run agentctl instructions sync --magpie --test --dry-run
uv run agentctl instructions sync --magpie --test
uv run agentctl instructions check --magpie --test
uv run agentctl instructions sync --magpie --dry-run
uv run agentctl instructions check --magpie
uv run agentctl instructions sync codex --test
uv run python -m unittest discover -s tests -v
```

省略 target 等同全部；也可以指定多个 target。子命令的 `--root` 可指定项目根目录，省略 `--test` 则操作正式路径。先用 `sync --dry-run` 查看目标和差异，确认后执行 `sync`。源文件或配置变更后重新生成，再运行全量 `check`（`--magpie` 时检查 Library 中的文件）；输出缺失、不一致时退出码为 1，配置和读写错误为 2，成功为 0。

生成器为每个目标保存上次生成内容：默认方式放在目标旁的隐藏文件 `.<文件名>.agentctl-state`，`--magpie` 时放在记录文件目录。记录用于识别生成文件和检测人工修改，也包含指令内容，应与目标文件一样保护。记录缺失或内容不一致时，默认拒绝覆盖或删除与本次生成结果不同的文件（包括在 magpie 界面中改过的内容）；软链接也默认拒绝覆盖。要预览或执行此类覆盖必须显式加 `--force`。强制覆盖会丢失原文件内容；目标是软链接时替换链接本身，不沿链接写入其目标。先备份再操作。`--dry-run` 不写入文件，带 `--force` 才能预览被保护目标的替换内容。

写入前先检查全部选中目标，内容不变时不重写；写入使用目标目录中的临时文件和原子替换。每个目标使用独占锁，防止本工具的并发写入；进程异常终止可能遗留 `.<文件名>.agentctl.lock`，确认没有相关运行进程后再人工删除。写入前还会检查目标是否在预检后变化。跨多个目标不提供整体原子性：运行中失败时会列出已经更新的目标并停止后续写入。

## 迁移真实全局指令

将其他已有指令文件迁移到生成方式前：

1. 确认各 harness 的读取路径和当前文件类型，检查公共指令、追加内容及生成内容。
2. 用户确认迁移方案后，备份现有链接和文件；确认各 target 中的正式路径，使用带 `--force` 的 dry-run 预览目标和内容，再明确执行。
3. 检查生成文件及 harness 的实际加载行为，必要时从备份恢复。

从默认方式切到 `--magpie` 时，agent 文件里原有的整份指令不会被清理，magpie 的块会接在其后，需要先删除原有内容和对应的 `.agentctl-state`（保留 CodeGraph 块），再在 magpie 中开启该 agent。反过来切回默认方式时，先在 magpie 中关闭该 agent，再用 `--force` 整份覆盖。

本工具不会自动接入启动流程；如有需要，可由用户在确认启动方式和失败处理后自行选择性调用。当前已核查的 Antigravity、Codex、Claude Code、DeepSeek harness、OpenCode 和 WorkBuddy 全局指令路径不由 chezmoi 管理，chezmoi 另管理 OpenCode 配置。若将来选择由 chezmoi 管理生成结果，应先审查 source 和 apply 的覆盖行为并单独确定迁移方案；本工具不会修改 chezmoi。
