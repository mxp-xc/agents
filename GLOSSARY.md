# 个人指令术语

用于描述由公共指令和各 harness 追加内容组成的个人指令。

## 术语

**指令目标（target）**：
一套面向特定 harness 的个人指令配置，由 `instructions/agents/<target>.toml` 定义输出位置，并通过可选的 `[instructions].append` 提供追加内容。

**公共指令**：
`instructions/shared.md` 中对所有指令目标生效的纯 Markdown，对应 magpie Library 的共享指令。

**追加内容**：
某个指令目标独有的 Markdown，拼接在公共指令末尾（中间空一行），对应 magpie Library 中该 agent 的追加指令。

**共用配置（config）**：
`instructions/config.toml` 中各 target 共用的控制配置，包括共享配置目录、magpie Library 位置和记录文件目录。
