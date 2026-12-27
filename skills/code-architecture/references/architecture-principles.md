# 通用代码架构原则

在确定具体框架或是否启用 DDD 前，按本文完成初始化分流、运行阶段判定、档位选型、目录二分边界与统一响应/错误协议设计。

## 一、初始化分流与运行阶段策略

### 1. 首次初始化 3 分支决策流

新建编码规范统一放 `docs/CODING_STANDARDS.md`。

```text
检查目标仓库
├─ [分支 A] 已存在 docs/CODING_STANDARDS.md（或明确项目架构规范）
│   ├─ 直接以现有规范为准，跳过全仓重建蓝图
│   └─ 若缺少部分维度（如错误边界/护栏）-> 原样保留既有约定，直接补入该规范文件（或经确认合并至单一 docs/CODING_STANDARDS.md）
├─ [分支 B] 无规范文档，但有存量业务代码
│   └─ 盘点既有结构/配置/错误风格 -> 以既有结构为蓝图，仅对空白项引入默认标准 -> 确认后落盘 docs/CODING_STANDARDS.md
└─ [分支 C] 无规范文档且无存量代码的全新项目
    └─ 按第二节选定档位与默认蓝图 -> 确认后落盘 docs/CODING_STANDARDS.md
```

### 2. 未上线重整 vs 已上线渐进演进

```text
if 系统未上线 or 处于早期开发阶段:
  先按蓝图将耦合最重的 1 个核心模块重整为标杆垂直切片 -> 接入护栏并全绿 -> 分批迁移其余模块
else (已上线 or 存在外部稳定依赖):
  保持既有 HTTP/RPC/CLI 契约、状态码与表结构语义兼容
  先接入机械护栏锁定现状（历史遗留模块在 docs/CODING_STANDARDS.md 登记豁免范围与清理条件）
  按绞杀者（Strangler）模式演进：每次只抽离 1 个聚合或 1 条写路径，回归全绿再推进下一处
```

## 二、架构档位判定表

按业务复杂度选定档位并写入 `docs/CODING_STANDARDS.md`：

| 档位 | 判定条件 | 拓扑特征 | 后续动作 |
| --- | --- | --- | --- |
| 极简平铺 | 一次性脚本、单表无状态小工具 | 平铺入口 + 少量模块文件 | 早退：直落文件与基础验证 |
| 务实分层 | 前端 Web 应用、规则直白的单域 CRUD / 中小后端 | 后端横向分层（`api → services → repositories → db`）；前端按功能域垂直切分并单向依赖共享区（`routes / features → 共享区`） | 读目标 `stacks/*.md` |
| L1 模块化 DDD | 含 ≥2 个核心业务主表、状态机、权限归属或并发约束的单体后端 | `modules/<context>/` 内分四层 + 根包展平横切；省略单实现透传接口 | 读 [ddd-guide.md](ddd-guide.md) + `stacks/*.md` |
| L2 六边形 DDD | 多协议接入（HTTP+MQ+gRPC）、多团队长周期协作或强制纯领域隔离 | `domain` 零框架与 ORM 依赖；领域模型与持久化模型物理分离；显式 Port/Adapter 与 CQRS | 读 [ddd-guide.md](ddd-guide.md) + `stacks/*.md` |

默认收敛阈值（Default，具体硬阈值以各栈护栏与目标仓 `docs/CODING_STANDARDS.md` 为准）：单文件 ≤350 行；函数/方法入参 >4 个封装不可变参数对象（`Command` / `Query` / `Options`）；同职责文件 <3 个直接放平，满 3 个再建子目录。

## 三、三区目录二分法与空间依赖红线

### 1. 全局目录划分（业务区外按“是否含框架/IO”二分）

根包将业务区与技术目录物理分离，纯业务错误定义与全局异常拦截器分离（各语言具体目录名见 `stacks/*.md`）：

```text
目标仓库根包（如 com.example.app / src / app）
├── 【1. 业务区】             # 界限上下文 modules/<context>/、前端 features/<domain>/ 或横向业务分层
├── 【2. 带框架横切与装配区】  # 含 Web/ORM/MQ/容器依赖（核心业务层不可依赖）
│   ├── 应用配置与装配        # config/ 或 core/（环境变量、文档、时钟、连接池）
│   ├── 请求拦截与中间件      # filters/ 或 middlewares/（追踪、认证）
│   ├── 审计/幂等横切         # 按需（aop/、decorators/ 等）
│   ├── 全局异常拦截器        # 与纯业务错误定义物理隔离
│   └── 公共持久与外部基建    # persistence/ 或 db/（mq/、scheduler/ 按需同级展开）
└── 【3. 无框架公共区】       # 零框架、零 Web/DB/IO 依赖（所有层可依赖，独立于业务与横切区）
    ├── 跨模块共享类型        # types/（enums/、vo/、dto/，按职责命名）
    ├── 纯无状态工具函数      # utils/
    └── 纯业务错误定义        # ErrorCode 契约、通用错误码与单一默认业务异常/错误
```

单模块私有的枚举、错误码、DTO 与工具留在各自模块内，跨 ≥2 个模块复用时再提入无框架公共区；当前无需求的子目录按需再建。

### 2. 空间依赖红线（Must）

```text
[合法]  DDD 四层：   interfaces ──▶ application ──▶ domain ◀── infrastructure
[合法]  务实分层：   后端 api ──▶ services ──▶ repositories ──▶ db；前端 routes ──▶ features ──▶ 共享区（routes 可直连共享区）
[合法]  任意层       ──▶ 无框架公共区

[阻断]  核心业务层 (domain / services) ──✕──▶ 接入层 / 带框架横切区 / Web、ORM、持久层、MQ 外部包
[阻断]  应用层 (application)           ──✕──▶ 接入层 / 接入层 DTO
[阻断]  持久/基础设施层                 ──✕──▶ 接入层 / 接入层 DTO
[阻断]  接入层                         ──✕──▶ 绕过业务层直接调用写侧持久化实现
[阻断]  无框架公共区                    ──✕──▶ 业务区 / 带框架横切区 / 外部框架包
```

## 四、响应协议、错误边界与分层错误码

将**内部错误建模**与**外部 HTTP 传输协议**解耦为三层定位（CLI、MQ Worker 等非 HTTP 形态按对应退出码/死信协议定义边界）：

| 维度 | 定位 | 规则与裁量边界 |
| --- | --- | --- |
| **内部唯一业务错误 + 模块分散错误码** | **Must**（存量已有成熟体系除外） | 服务端收敛到单一默认业务异常/错误 `BusinessException` / `BusinessError(errorCode, message?, cause?)`（`message` 缺省取 `errorCode.defaultMessage`，仅暴露只读 `errorCode`，不按模块派生子类），携带全大写点分层 `ErrorCode`（两层 `<DOMAIN>.<REASON>` 或三层 `<DOMAIN>.<ACTION>.<REASON>`，常量键名将 `.` 换为 `_`）；通用码放根包 `BaseErrorCode`，业务码归各模块私有（如 `ORDER.NOT_FOUND`、`ORDER.CANCEL.ALREADY_PAID`）；前端收敛到单一 `ApiError`。统一在接入层全局异常拦截器翻译为外部协议，`COMMON.SYSTEM.ERROR` 对外固定通用文案，原始异常与堆栈只记 ERROR 日志。 |
| **请求追踪头与载荷洁净** | **Must / Default** | 入口生成或透传追踪 ID 绑定请求日志上下文（MDC / `contextvars` / `AsyncLocalStorage`）并回写响应头（**Must**），头名默认 `X-Trace-Id`（**Default**，已有 `traceparent` / `X-Request-Id` 网关标准时沿用）；业务 `data` 载荷保持洁净，不混入追踪 ID（**Must**）。 |
| **全量 `HTTP 200 + ApiResponse` 信封** | **Default（可替换）** | 无外部契约的自研配套业务系统 / 管理后台默认采用；面向第三方开放的 Public REST API、Webhook、OAuth 或依赖 HTTP 4xx/5xx 做网关告警/CDN 缓存的系统，在蓝图中**主动切换为语义化 HTTP 状态码 + 统一错误体（如 RFC 9457 `ProblemDetails` 或 `{ code, message }`，2xx 直返资源 DTO）**，内部单一业务错误通道保持不变。 |

HTTP 服务端请求与异常链路（唯一事实源，各技术栈按对应机制实现）：

```text
HTTP Request -> 追踪入口 (绑定日志上下文 + 写追踪响应头) -> 集中鉴权入口 (注入操作者，未认证抛 AUTH.UNAUTHENTICATED)
  -> 接入层路由与声明式入参校验 (失败由全局拦截器映射为 COMMON.PARAM.INVALID)
  -> [正常] 调用应用/服务层 -> 返回契约响应（默认 HTTP 200 + { "code": "SUCCESS", "message": "success", "data": <payload> }）
  -> [异常] 抛出业务错误或未预期异常 -> 全局异常拦截器翻译为统一失败响应（默认 HTTP 200 + { "code": "<ERR>", "message": "<msg>", "data": null }）
```

默认通用错误码集 `BaseErrorCode`（括号内为对外默认文案，可按国际化或既有契约调整）：
- `SUCCESS`（`success`）：请求成功
- `COMMON.PARAM.INVALID`（`请求参数不合法`）：入参格式或声明式校验失败
- `AUTH.UNAUTHENTICATED`（`未登录或身份凭证无效`）：缺失凭证或 Token 失效
- `AUTH.FORBIDDEN`（`无权限执行该操作`）：角色不匹配或非资源归属人越权
- `COMMON.RESOURCE.NOT_FOUND`（`请求的资源不存在`）：通用路径或资源不存在
- `COMMON.SYSTEM.ERROR`（`系统繁忙，请稍后重试`）：未预期异常兜底，不回传原始异常或堆栈

## 五、业务规则归属与反过度设计检查

### 1. 业务规则归属

| 规则或场景 | 归属位置 |
| --- | --- |
| 字段格式、范围、非空、枚举合法性 | 接入层声明式校验（Bean Validation / Pydantic / Zod）+ 值对象构造自校验 |
| 状态流转与跨操作不变量 | 强类型状态枚举方法或领域实体行为方法（违规抛业务错误） |
| 主子集合强一致不变量 | 聚合根封装内部集合与业务动词方法 |
| 单事务增删改与幂等落库 | `application` / `services` 写事务入口 + 数据库唯一约束/条件更新 |
| 身份提取 vs 角色/归属防越权 | 身份解析放集中鉴权入口；角色与资源归属核验放用例事务内（操作者 ID 取自认证上下文） |
| 参与者业务资格（如账号启用态） | 对应主体模块的 `application` 门面或 Policy |
| 组合筛选、分页列表与统计看板 | 只读事务内直接走 Read View / 只读查询投影（同快照查总数与当前页） |

### 2. 反过度设计 5 项检查

1. **删除测试**：删掉某接口或包装类后调用方复杂度未增反降，直接移除该纯透传中间人。
2. **单一实现**：可预见周期内仅有唯一实现且单测无需替换时，L1/务实分层直接写具体实现。
3. **贫血空转**：实体若沦为纯数据容器、外层套多层转发，合并透传层并将状态判断收进实体或枚举。
4. **空壳目录**：同职责文件未达第二节阈值时直接放平，等真实增长再拆子目录。
5. **不可机检**：某边界规则无法写成自动化 import 断言时，先收口目录边界再落代码（或显式注明靠评审守住）。
