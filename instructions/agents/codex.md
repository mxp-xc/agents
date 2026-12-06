## Codex 专属

- 处理 GitHub 任务时，优先调用 `github` 技能库工具，不可用时回退至 `gh` CLI。
- RTK：Shell 命令默认直接运行 `rtk <cmd> [args...]`（未知命令会自动透传，无需预检子命令；仅在需确认参数时查 `--help`）。确需完整原始输出或实测存在兼容问题时，改用 `rtk bypass <cmd> [args...]` 并说明原因。
