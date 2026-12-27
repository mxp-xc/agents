# 通用代码架构原则

## 一、存量与运行阶段策略

新建架构规范统一落盘 `docs/CODING_STANDARDS.md`：

- **存量无规范**：以既有目录、主版本、工具链与契约风格为基线，仅对空白项补入默认标准。
- **未上线早期重整**：先将耦合最重的 1 个核心模块重整为标杆垂直切片，跑通护栏后再分批迁移其余模块。
- **已上线渐进演进**：保持既有 HTTP/RPC/CLI 契约与表结构兼容，先接入护栏冻结历史豁免项（登记范围与清理条件），再按绞杀者（Strangler）模式每次仅抽离 1 个聚合或 1 条写路径。

## 二、两档架构判定（边界硬、内部薄）

按业务复杂度选定档位并写入 `docs/CODING_STANDARDS.md`：

| 档位 | 适用场景 | 拓扑特征 | 模型与接口策略 |
| --- | --- | --- | --- |
| **普通项目** | 日常绝大多数后端服务、CLI/Worker 与前端 Web 应用 | 后端 `modules/<domain>/` 收拢业务 + 精简基础设施平铺根包，模块暴露唯一公开门面、内部扁平（>15–20 文件按用例拆子目录）；前端 `routes/` + `features/<domain>/` + 展平共享区 | **双模型 + 富状态内聚**：对外契约（DTO/Schema）与存储实体分离，强类型状态流转收进状态枚举/判别联合；省略单实现透传接口与无增量的第三套内存映射 |
| **DDD（局部或全量）** | 多入站协议（HTTP + MQ + gRPC）、领域与库表异构，或复杂规则需零 IO 纯内存单测的核心域（可与普通模块同仓混排，或全仓启用） | 命中模块展开 `interfaces/`、`application/`、`domain/`、`infrastructure/` 四层物理隔离（细则见 [ddd-guide.md](ddd-guide.md)） | **三模型 + 显式 Port**：对外契约 ↔ 纯内存领域模型 ↔ 持久化实体分离，`domain` 零 Web/ORM/SQL/IO 依赖 |

默认收敛阈值（Default）：单文件 ~350–400 行设 `warn` 预警（不阻断 CI，避免诱发机械拆碎片文件）；函数/方法入参 >4 个封装不可变参数对象（`Command` / `Query` / `Options`）；同职责文件 <3 个直接放平，满 3 个再建子目录。

## 三、目录拓扑与空间/数据红线

### 1. 全局目录划分

业务域按域垂直收拢在 `modules/`（前端为 `features/`），精简后的基础设施按“带框架设施”与“无框架公共”平铺根包（各语言命名见 `stacks/*.md`）：

```text
目标仓库根包（如 com.example.app / src / app）
├── 入口装配            # Application / main / bootstrap（多入口同级放 worker/、cli/，共享 modules 门面）
├── modules/            # 业务容器：一级目录即界限上下文，外部仅经公开门面访问
│   └── <domain>/       # 普通模块扁平内聚；DDD 核心域展开四层；表 Schema/ORM Model 归属本模块
├── 带框架基础设施      # 严禁反向依赖 modules/：config/、logging/（Python/TS 日志与追踪上下文）、web/（或 middlewares/ + handlers/）、persistence/（或 db/）、gateways/（按需）
└── 无框架公共目录      # 零 Web/ORM/IO 依赖，所有层可依赖：errors/（ErrorCode 与单一业务异常）、types/（Actor/PageResult/共享 VO）、utils/（按需）
```

单模块私有的枚举、错误码、契约与工具留在模块内，跨 ≥2 模块复用再提入根包公共目录；无需求的目录按需再建；业务代码按域收进 `modules/<domain>/`，不拆为平行的 `controllers/` + `services/` + `repositories/` 按层镜像目录。

### 2. 空间依赖与数据所有权红线（Must）

```text
[合法]  普通多模块： 入口(HTTP/Worker/CLI) ──▶ 模块 service ──▶ 本模块 repo/model；跨模块仅调对方公开门面或领域事件
[合法]  DDD 模块：   interfaces ──▶ application ──▶ domain ◀── infrastructure
[合法]  前端 Web：   routes ──▶ features/index ──▶ 共享区（routes 可直连共享区）
[合法]  任意层       ──▶ 无框架公共目录

[阻断]  跨模块耦合： modules/A ──✕──▶ modules/B 的内部实现或表 Schema/ORM Model（数据表所有权隔离）
[阻断]  接入层越界： Controller/Router ──✕──▶ 绕过 Service 直调持久层/Repository 或直接暴露存储实体
[阻断]  业务层反向： service / domain / repo ──✕──▶ 接入层 / 接入层 DTO / Web 框架
[阻断]  基建反向：   根包基础设施 ──✕──▶ modules/**；无框架公共目录 ──✕──▶ 带框架基础设施或外部框架包
```

- **数据表所有权（Must）**：每张业务主表由唯一模块写入；表模型/Schema 定义在本模块内，优先由静态/编译护栏禁止跨模块导入（集中代码生成如 jOOQ 在单模块 Repository 收口或按模块拆分生成目标），跨模块外键只存标量 ID，跨模块复合读走对方批量查询门面或受控只读 SQL 视图。
- **非确定性外部/AI 防腐（Must）**：LLM、Agent 或不稳定第三方调用收口在模块或根包 `gateways/`，输入输出经强类型 Schema（Zod / Pydantic / Bean Validation）校验收敛，确保核心状态机确定且离线可测。
- **带修复提示的护栏（Default）**：支持自定义报错信息的护栏工具（ArchUnit `.because(...)`、`dependency-cruiser` `comment` 配 `--output-type err-long`、AST 单测 `assert`），每条规则写明违规原因与修复路径。

## 四、响应协议、错误边界与分层错误码

内部错误建模与外部传输协议解耦（HTTP 映射状态码，CLI/Worker 映射退出码或死信策略）：

- **唯一业务错误 + 模块分散错误码（Must）**：服务端收敛到单一 `BusinessException` / `BusinessError(errorCode, message?, cause?)`（`message` 缺省取 `errorCode.defaultMessage`，不按模块派生子类），携带全大写点分层 `ErrorCode`（`<DOMAIN>.<REASON>` 或 `<DOMAIN>.<ACTION>.<REASON>`，常量键名 `.` 换 `_`）；`ErrorCode` 仅含 `(code, defaultMessage)`，不硬编码 HTTP 状态码；通用码放根包 `errors/`，业务码归模块私有；前端收敛到单一 `ApiError`。`COMMON.SYSTEM.ERROR` 对外固定通用文案，原始堆栈仅记 ERROR 日志。
- **请求追踪与载荷洁净（Must / Default）**：入口生成或透传追踪 ID 绑定日志上下文（MDC / `contextvars` / `AsyncLocalStorage`）并回写响应头（默认 `X-Trace-Id`，接入已有 `traceparent` / `X-Request-Id` 网关标准时按网关头名）；业务响应载荷不混入追踪 ID。
- **分层 HTTP 状态码 + 统一信封（Default）**：所有 HTTP 响应采用同构信封 `{ code, message, data }`，由接入层与全局异常拦截器按错误类型分流（Service 层只返回纯 DTO 或抛业务异常，不组装信封）：
  - **通用/协议层异常 -> 语义化 `4xx / 5xx`**：`400`/`401`/`403`/`404`/`409`/`500` + `{ code, message, data: null }`，供网关、APM 与前端鉴权守卫原生识别；
  - **业务请求 -> HTTP `2xx` 统一信封**：成功返回 `200`（或 `201`）+ `{ code: "OK", message: "ok", data: T }`；领域业务异常（如订单状态不允许取消、库存不足等预期内业务拒绝）返回 `200` + `{ code: "<DOMAIN>.<REASON>", message, data: null }`，不触发 4xx 告警噪音。

HTTP 服务端请求与异常链路：

```text
HTTP Request -> 追踪入口 (绑定日志上下文 + 写追踪响应头) -> 集中鉴权入口 (注入 Actor，未认证抛 AUTH.UNAUTHENTICATED)
  -> 接入层路由与声明式入参校验 (失败映射为 400 + { code: "COMMON.PARAM.INVALID", message, data: null })
  -> [正常] 调用应用/服务层 -> 接入层封装 2xx + { code: "OK", message: "ok", data: T }
  -> [异常] 全局异常拦截器按 ErrorCode 分流：
       ├── BaseErrorCode / 通用协议异常 -> 语义化 4xx/5xx + { code, message, data: null }
       └── 领域业务异常 -> HTTP 200 + { code: "<DOMAIN>.<REASON>", message, data: null }
```

默认通用错误码集 `BaseErrorCode`（全局异常拦截器按右侧默认 HTTP 状态码映射；各模块自定义领域业务码默认走 HTTP `200` 信封）：
- `COMMON.PARAM.INVALID`（`请求参数不合法` -> `400`）：入参格式或声明式校验失败
- `AUTH.UNAUTHENTICATED`（`未登录或身份凭证无效` -> `401`）：缺失凭证或 Token 失效
- `AUTH.FORBIDDEN`（`无权限执行该操作` -> `403`）：角色不匹配或非资源归属人越权
- `COMMON.RESOURCE.NOT_FOUND`（`请求的资源不存在` -> `404`）：通用路径或资源不存在
- `COMMON.CONFLICT`（`资源状态冲突` -> `409`）：并发版本冲突或幂等重复
- `COMMON.SYSTEM.ERROR`（`系统繁忙，请稍后重试` -> `500`）：未预期异常兜底，不回传原始异常或堆栈

## 五、业务规则归属与反过度设计

### 1. 业务规则归属

| 规则或场景 | 归属位置 |
| --- | --- |
| 字段格式、范围、非空、枚举合法性 | 接入层声明式校验（Bean Validation / Pydantic / Zod）+ 值对象构造自校验 |
| 状态流转与跨操作不变量 | 强类型状态枚举、判别联合或实体行为方法（违规抛业务错误） |
| 主子集合强一致不变量 | 聚合根封装内部集合与业务动词方法 |
| 单事务增删改与幂等落库 | `service` / `application` 写事务入口 + 数据库唯一约束/条件更新 |
| 身份提取 vs 角色/归属防越权 | 身份解析放集中鉴权入口；角色与归属核验放用例事务内（操作者 ID 取自认证 `Actor`） |
| 参与者业务资格（如账号启用态） | 对应主体模块的公开门面或 Policy |
| 组合筛选、分页列表与统计看板 | 只读事务内直接走只读查询投影（同快照查总数与当前页） |

### 2. 反过度设计检查

1. **拒绝纯透传**：可预见周期内仅单一实现且单测无需替换时直接写具体类或函数；删掉某接口/包装层后调用方复杂度未增反降，直接移除。
2. **收拢贫血逻辑**：实体沦为纯数据容器、外层多层转发时，合并透传层并将状态判断收进实体或状态机。
3. **可机检优先**：优先落能写成静态 import / 编译期可见性断言的目录边界；无法机检的规则显式标注靠评审守住。
