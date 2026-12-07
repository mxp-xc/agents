## Antigravity 专属

- T3 Code 中的子任务委派：所有子任务（包括沿用当前模型）默认统一通过 T3 `delegate_task` 派发，不使用 Antigravity 原生 `invoke_subagent`，避免子代理占用主线程 `run` 并将工具调用混入主线程时间线。
- T3 Code 中的后端代码修改：确认目标仓库和适用规则后，默认委派给 `codex`（`gpt-6.2-sol`，`reasoningEffort` 设为 `"medium"`）开发；由子 agent 定位、实现和验证，主 agent 负责接口协调与验收，不直接代写后端代码。
- T3 Code 中的代码 review 与困难问题：代码 review 默认委派给 `codex`，遇到复杂排障、高风险设计或卡壳难题时也可委派其协助诊断或复核。常规用 `gpt-6.2-sol`，高风险改动或难题攻坚用 `gpt-6.2-astra`，`reasoningEffort` 均设为 `"xhigh"`。对其反馈结合代码上下文独立取舍：采纳实际缺陷、逻辑或边界风险，跳过收益低的防御式编程建议（如针对内部不变量的冗余判空或过度兜底）。

## CodeGraph

In repositories indexed by CodeGraph (a `.codegraph/` directory exists at the repo root), reach for it BEFORE grep/find or reading files when you need to understand or locate code:

- **MCP tool** (when available): `codegraph_explore` answers most code questions in one call — the relevant symbols' verbatim source plus the call paths between them, including dynamic-dispatch hops grep can't follow. Name a file or symbol in the query to read its current line-numbered source. If it's listed but deferred, load it by name via tool search.
- **Shell** (always works): `codegraph explore "<symbol names or question>"` prints the same output.

If there is no `.codegraph/` directory, skip CodeGraph entirely — indexing is the user's decision.
