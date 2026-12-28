---
name: mxc-setup
description: Run personal project setup modules, such as local AGENTS rules and a worktree init CLI.
disable-model-invocation: true
---

# 个人项目初始化

为目标仓库按模块补齐个人开发基础配置。用户指定单个或多个模块时只执行对应项；未指定时按注册表顺序执行全部模块。

## 1. 公共盘点

先确认当前工作区路径、主工作区路径及是否为 linked worktree（`git worktree list --porcelain`），再进入所选模块。

## 2. 模块注册表

按选定范围读取并执行对应模块文档：

| 模块                 | 用途                                                                           | 规范文档                                                             |
| -------------------- | ------------------------------------------------------------------------------ | -------------------------------------------------------------------- |
| `local-agents-rules` | 创建本机私有规则文件 `AGENTS.local.md` 并在 `AGENTS.md` 加入条件读取入口       | [references/local-agents-rules.md](references/local-agents-rules.md) |
| `worktree-cli`       | 提供带 `init` 子命令的本地开发 CLI，新建 worktree 时自动装好依赖并同步本地配置 | [references/worktree-cli.md](references/worktree-cli.md)             |

### 模块衔接

- 同时执行两个模块时，将 `AGENTS.local.md` 加入 `worktree-cli` 的符号链接同步项。

## 3. 收尾

1. 完成所选模块的验证并清理临时测试产物。
2. 核对当前工作区（及已写入文件的主工作区）的 `git status`，确认只出现预期改动且不含未忽略的本地文件。
3. 在回复中汇总改动文件、验证结果，以及可直接配置到 worktree 钩子（如 T3 Code）的 `init` 命令。
