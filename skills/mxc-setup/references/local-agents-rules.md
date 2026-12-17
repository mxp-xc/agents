# 本地规则模块（`local-agents-rules`）

为目标仓库配置本机私有规则文件 `AGENTS.local.md`，并在 `AGENTS.md` 加入条件读取入口。

## 目标与要求

1. 忽略规则：确保 `AGENTS.local.md` 被 Git 忽略（`git check-ignore -q AGENTS.local.md` 返回 0）。仓库可提交忽略规则时写入根目录 `.gitignore`（在 linked worktree 中执行时可同时写入 `$(git rev-parse --git-common-dir)/info/exclude` 使主工作区立即生效）；纯个人使用不想改动 `.gitignore` 时，只写公共 `info/exclude`。
2. 本机规则文件：在主工作区根目录创建 `AGENTS.local.md`。已有文件时保留原内容；新建时只留简短占位标题，具体内容由用户补充。
3. 仓库入口：在 `AGENTS.md` 开头（有顶层标题时紧接标题之后）加入：

   ```markdown
   本机规则（文件存在时读取）：@AGENTS.local.md
   ```

   已有 `@AGENTS.local.md` 引用时保持不变；尚无 `AGENTS.md` 时新建（若仓库仅用 `CLAUDE.md`，在回复中提示即可）。

## 完成标准

- 当前工作区与主工作区均已忽略 `AGENTS.local.md`，主工作区存在该文件且未出现在 `git status` 未跟踪列表中。
- `AGENTS.md` 中恰好有一处 `@AGENTS.local.md` 条件读取入口。
