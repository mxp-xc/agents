# Java + Spring Boot 架构落地方案

以下选型与工具链均为全新项目默认（最新 LTS JDK + Spring Boot 4 稳定版）；存量项目（[architecture-principles.md](../architecture-principles.md) 分支 A/B，如 Spring Boot 3）沿用既有主版本、starter 命名与工具链，仅补齐缺失的架构边界与护栏。

默认档位为 **L1 模块化 DDD**（模块内四层细则见 [ddd-guide.md](../ddd-guide.md)）；单聚合微型服务或 Maven/Gradle 物理多模块子仓可采用单域务实分层。护栏配置与验证命令见 [guardrails/java.md](../guardrails/java.md)。

## 一、包骨架与单域映射

业务域收拢在 `modules/` 下按界限上下文拆包，带框架横切与无框架公共区展平在根包，纯语义异常与 Spring Web 全局拦截器分包隔离。以下以 `com.example.app` 为例：

```text
com.example.app/
├── Application.java                          # 启动入口（留根包，自动扫描全包）
├── modules/                                  # 【1. 业务区】每模块对外仅暴露 application 门面
│   └── orders/                               # 四层目录细则见 ddd-guide.md
│       ├── interfaces/{rest,dto}             # Controller、Request/Response DTO（一类一文件）
│       ├── application/{command,query}       # 写用例 @Transactional、读投影 readOnly = true
│       ├── domain/{model,enums,repository}   # 聚合根、状态枚举、OrderErrorCode、仓储端口
│       └── infrastructure/persistence/       # 仓储实现、Mapper/JPA、L2 或异构表时的 po/
├── config/                                   # 【2. 带框架横切区】OpenAPI、Clock、Web、ORM 配置
├── filters/                                  # Trace 入口（写追踪头与 MDC）、认证拦截/参数解析器
├── aop/                                      # 审计、幂等切面（按需）
├── persistence/                              # BaseEntity、公共事务/锁辅助（按需；mq/、scheduler/ 同级展开）
├── exceptions/                               # 【3. 异常体系（纯语义层与框架拦截分包）】
│   ├── ErrorCode.java                        # [无框架] 错误码接口 (code() + defaultMessage())
│   ├── BaseErrorCode.java                    # [无框架] 通用错误码枚举
│   ├── BusinessException.java                # [无框架] 全系统唯一默认业务异常
│   └── handler/GlobalExceptionHandler.java   # [带框架] @RestControllerAdvice（domain 严禁依赖）
├── types/{enums,vo,dto}/                     # 【4. 无框架公共类型】跨 ≥2 模块共享枚举、VO、ApiResponse/PageResult
└── utils/                                    # 【5. 无框架纯工具】跨 ≥2 模块纯静态方法
```

**单域裁剪映射**（全库仅 1 张核心主表或已通过 Maven/Gradle 物理拆包时，省略 `modules/<ctx>/` 但沿用四层包名）：

| 区域 | L1 模块化 DDD 路径 | 单域四层路径 |
| --- | --- | --- |
| 接入层 | `modules/<ctx>/interfaces/` | `interfaces/` |
| 用例与领域层 | `modules/<ctx>/application/` + `domain/` | `application/` + `domain/` |
| 持久实现 | `modules/<ctx>/infrastructure/persistence/` | `infrastructure/persistence/` |
| 护栏适配 | 保留全部规则（含动态模块遍历与防环） | 删两条多模块规则，公共区禁令中的 `modules..` 换为四层根包（见 [guardrails/java.md](../guardrails/java.md)） |

## 二、起手选型与运行期陷阱

| 关注点 | 默认起点（Default）与硬约束（Must） | 关键陷阱与适配 |
| --- | --- | --- |
| Web 与 HTTP 客户端 | `[Default]` `spring-boot-starter-webmvc` + `RestClient` | Spring Boot 4 模块化拆包后 Web MVC starter 已更名为 `spring-boot-starter-webmvc`；`RestTemplate` 自 Spring Framework 7.1 起标记 `@Deprecated(forRemoval = true)` |
| 持久层与迁移 | `[Default]` 任选单一成熟方案（MyBatis-Plus / Spring Data JPA / jOOQ / Spring Data JDBC）+ `Flyway`（`src/main/resources/db/migration/V1__*.sql`）<br>`[Must]` 封装在 `infrastructure/persistence` 内，使用参数化查询与版本化迁移 | **ORM 实体落点**：选 JPA / MyBatis-Plus 等注解式 ORM 时，ORM 实体固定放 `infrastructure/persistence/po/` 并显式映射（`domain` 零 ORM 注解）；jOOQ / JDBC 可走 Row 重水化。**Boot 4 静默跳过陷阱**：仅放 `flyway-core` 不会自动触发迁移，须显式引入 `spring-boot-starter-flyway` 与方言包（如 `flyway-database-postgresql`）；备选 `Liquibase` 注意 5+ 社区版为 FSL 许可，商业分发前核对合规 |
| 声明式校验 | `[Must]` Jakarta Bean Validation（`spring-boot-starter-validation`） | 接入层入口加 `@Valid`/`@Validated`，校验失败由 `GlobalExceptionHandler` 转为 `COMMON.PARAM.INVALID` |
| 追踪与集中鉴权 | `[Must]` 单一前置入口完成追踪绑定与身份解析 | 追踪可用 Micrometer Tracing 或 `TraceFilter`（响应头写追踪 ID、不混入业务载荷）；认证可用 Spring Security（`@AuthenticationPrincipal`）或自定义拦截器/参数解析器，确保认证失败与业务异常均经统一错误格式输出 |
| 响应与错误体系 | `[Must]` 唯一 `BusinessException` + 分散 `ErrorCode`（Java `record` 建模 DTO 与 `ApiResponse<T>`，一类一文件）<br>`[Default]` 按 [architecture-principles.md](../architecture-principles.md) 选用默认 `ApiResponse` 或语义化 REST 状态码 | 单文件 DTO 与 `Command`/`Query` 均使用不可变 `record`；通过注入 `Clock` 获取当前时间以便纯内存单测 |
| 架构与代码护栏 | `[Must]` `ArchUnit`；`[Default]` `Spotless` + `Checkstyle` + `JSpecify`/`NullAway` | 完整配置与陷阱见 [guardrails/java.md](../guardrails/java.md) |
