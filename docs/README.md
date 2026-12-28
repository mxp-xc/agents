# 项目文档

存放本仓库能力的介绍、维护约定和限制。维护某项能力前，先读取对应说明；执行时使用的规则仍放在该能力目录中。

## 组织约定

- 按所说明的仓库目录和主题归组，例如 `docs/skills/<skill>.md`、`docs/agents/<agent>.md`；内容形成独立主题后再拆分目录。
- 说明适用场景、相关入口、目录职责、修改限制和验证方式，链接到已有规则，避免复制整份执行流程。
- 只记录当前约定和已知陷阱。尚未固化的调研放 `learning/`，一次性交付和过程产物按个人通用指令存放。
- 新增说明时在下方登记；修改能力的目录、引用方式或维护约定时，同步核对对应文档与读取入口。

## 维护说明

- [个人指令维护说明](instructions/README.md)：公共指令、target 追加内容、两种同步方式与全局指令迁移。
- [Skill 通用维护约定](skills/README.md)：所有 skill 的独立分发与资源引用边界。
- [refactor-advisor](skills/refactor-advisor.md)：领域与公共资源的划分、引用方向、扩展边界和验证要求。
- [orchestrate-development](skills/orchestrate-development.md)：开发协调流程、正式版本与草案的维护边界、实现入口和验证要求。
- [code-architecture](skills/code-architecture.md)：AI-Native 模块化代码架构、垂直切片边界、未上线整改与自动化护栏技能的维护边界与扩展方式。
- [project-atlas](skills/project-atlas.md)：既有工程业务与架构图谱测绘技能的目录职责、维护边界与验证方式。
- [mxc-setup](skills/mxc-setup.md)：个人项目模块化初始化技能（含本地规则与 worktree 初始化 CLI）的目录职责、扩展约定与验证方式。
- [self-contained](skills/self-contained.md)：文档、代码与配置自包含交付技能的触发边界、分支结构、与 `clean-cut` 的分工和验证方式。
- [clean-cut](skills/clean-cut.md)：终态直达、遗留清理与高信号裁剪技能的触发边界、分支参考、与 `self-contained` 的分工和验证方式。
