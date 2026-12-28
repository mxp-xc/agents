# clean-cut 维护说明

面向需要直接交付精简终态、不留过渡态、历史遗留与保姆式/防御式冗余的任务（代码重构与清理、规范与文档重写、存量数据切换、本机软件卸载与服务器下线）。运行时规则以 [SKILL.md](../../skills/clean-cut/SKILL.md) 为准，通用维护要求见 [Skill 通用维护约定](README.md)。

## 目录职责

| 位置                                                                              | 职责（单一事实源）                                              |
| --------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| [SKILL.md](../../skills/clean-cut/SKILL.md)                                       | 触发配置、终态视角与高信号增量准则、三步流程与分支参考指针      |
| [references/code-and-data.md](../../skills/clean-cut/references/code-and-data.md) | 代码、测试、迁移脚本、文档与数据的过渡态及保姆式/防御式冗余细则 |
| [references/environment.md](../../skills/clean-cut/references/environment.md)     | 本机（macOS）与 Linux 服务器卸载、下线、配置撤销与残留检索位置  |
| [agents/openai.yaml](../../skills/clean-cut/agents/openai.yaml)                   | 英文 UI 文案与 `allow_implicit_invocation: false`               |

## 维护边界

- 仅手动触发：`SKILL.md` 设置 `disable-model-invocation: true`，`agents/openai.yaml` 设置 `allow_implicit_invocation: false`，防止模型在日常任务中擅自删除历史内容，同时保持零常驻上下文开销；正文保留手动启用防线，兜底可能忽略上述字段的分发目标。
- 触发陷阱：在 Antigravity 下，由于 `disable-model-invocation: true` 隐藏了技能列表，实测将 `$clean-cut` 与前文紧贴（如 `文档$clean-cut`）未触发技能加载；显式调用时应作为独立词元输入（前后留空格）。
- 与 `self-contained` 的分工：`clean-cut` 清除过渡态、变更背景、中间产物、旧标识遗留及保姆式/防御式冗余（路径改写仅针对耦合旧标识的项）；`self-contained` 消除对话上下文与一般本机宿主绑定，确保交付物换会话、换机器可读可跑。
- 独立分发：`skills/clean-cut/` 内不引用仓库外层的 `docs/`、`learning/` 或 `AGENTS.md`，也不依赖其他未随包分发的 `$skill`。

## 验证方式

1. 核对 `SKILL.md` frontmatter 已设置 `disable-model-invocation: true`，`description` 为面向人的单行英文摘要；`agents/openai.yaml` 全部 UI 文案为英文、`short_description` 在 25–64 字符内且 `allow_implicit_invocation: false`。
2. 检查外链越界、内部引用存在性、`$skill` 依赖与空白格式：
   ```bash
   rg -n '\]\((\.\./|/)|\$[a-z]{2,}[a-z0-9-]*' skills/clean-cut/SKILL.md skills/clean-cut/references
   test -f skills/clean-cut/references/code-and-data.md && test -f skills/clean-cut/references/environment.md
   git diff --check
   ```
3. 冒烟验证：
   - 过渡文档重写：取一份含迁移过程的交接文档草稿（含旧域名下线说明、切换日期、审批或备案记录、等待生效的临时状态、收尾建议，以及目录名带旧域名的本机绝对路径），执行 `$clean-cut` 后确认：迁移叙事、变更背景与临时状态全部移出正文，移出的待办与外部依赖出现在最终回复中，耦合旧域名的路径改为新标识、相对当前文件的路径或语义说明（不以本机磁盘存在为由保留），且正文不夹带本次调用过程。
   - 边界与误伤检查：
     - 含目标形态长期限制/待办的文档、以技能自身为对象的文档，确认长期限制与合法引用保留；commit/PR 正文与部署说明中的变更原因照常保留。
     - 目标形态尚未生效时，确认暂停并向用户说明，不把未生效状态写成既成事实；归他人负责的内容保持原样并写明原因；可能服务仓库外使用方的兼容逻辑先向用户确认。
   - 高信号增量检查：对包含项目特有约定（如业务异常走 HTTP 200 信封）、默认常识/多余备注（如鉴权返回 401、规范备注里写“接口层禁止导出 ORM”、括号免责说明）与外部入口参数校验的文档/代码执行 `$clean-cut`，确认特有约定与外部入口校验保留，默认常识、防假想敌冗余与多余备注被删去且不补注。
   - 代码与数据分支：确认兼容分支、开关与叠加迁移脚本被清除或合并，旧标识复查零命中；保留项与存疑项均附原因或排查证据。
   - 本机与服务器分支：按 [environment.md](../../skills/clean-cut/references/environment.md) 检索残留，共享配置移除目标条目后验证其余使用方正常。
