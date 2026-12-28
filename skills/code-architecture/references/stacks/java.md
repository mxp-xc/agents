# Java + Spring Boot 架构落地方案

面向最新 LTS JDK 与 Spring Boot 稳定版。护栏配置见 [guardrails/java.md](../guardrails/java.md)。

## 一、工程载体与包骨架

按项目规模与部署形态选择载体，业务模块内部结构在两种载体间保持同构：

- **单 Gradle 项目 + Spring Modulith**（中小到中大型单体默认起点）：由 Spring Modulith 与 ArchUnit 在单项目内强制模块门面与表所有权隔离。
- **Gradle 多模块（`settings.gradle.kts`）**（大型企业多独立部署进程、独立发 SDK 契约或需编译期物理隔离时）：通过 `api` / `implementation` 在编译期封死依赖边界。

### 1. 单 Gradle 项目（默认）

以 `com.example.app` 为例，模块内部默认在 `internal/` 下按职责分包（与 Python / TypeScript 槽位对称；Spring Modulith 对 `internal/**` 下任意深度的 `public` 类均自动封锁跨模块访问；极简单资源模块 ≤10 类可直接平铺在 `internal/` 内）：

```text
repo-root/
├── AGENTS.md                                         # [按需/已有时更新] 模块归属指针 + 内/外循环验证命令
├── docs/CODING_STANDARDS.md                          # 边界、表所有权、契约与豁免登记
├── gradle/libs.versions.toml                         # 唯一版本目录
├── build.gradle.kts                                  # Gradle Kotlin DSL（Spotless + NullAway + 分级测试任务）
└── src/
    ├── main/
    │   ├── resources/
    │   │   ├── application.yml
    │   │   └── db/migration/                         # 按模块分目录 + 时间戳版本号，消除多分支并行迁移撞车
    │   │       ├── inventory/V<YYYYMMDDHHmm>__init_inventory.sql
    │   │       └── orders/V<YYYYMMDDHHmm>__init_orders.sql
    │   └── java/com/example/app/
    │       ├── Application.java                      # @SpringBootApplication
    │       ├── workers/                              # [按需] 定时任务 / 消息消费入口（仅调 modules/* 公开 *Api）
    │       ├── cli/                                  # [按需] 命令行运维入口（仅调 modules/* 公开 *Api）
    │       ├── modules/                              # 业务容器：一级子包注册为 Spring Modulith 模块
    │       │   ├── orders/
    │       │   │   ├── package-info.java             # @ApplicationModule(allowedDependencies = {"modules.inventory", "modules.inventory::api"})
    │       │   │   ├── OrderApi.java                 # [public] 跨模块同步门面（无跨模块调用方时不建）
    │       │   │   ├── api/                          # [public, @NamedInterface] 跨模块公开只读 DTO 与过去式 Event record
    │       │   │   └── internal/                     # Modulith 自动对其他模块不可见
    │       │   │       ├── controllers/              # 多个 Controller（OrderController、OrderItemController、AdminOrderController）
    │       │   │       ├── dtos/                     # 请求 / 响应 / 查询 record（按资源拆文件，不接触 @Entity）
    │       │   │       ├── services/                 # @Transactional 编排（OrderCommandService、OrderQueryService 等）
    │       │   │       ├── rules/                    # [按需] 零 IO 纯状态机、策略与规则校验
    │       │   │       ├── repositories/             # [按需] 复杂查询复用或需独立替身时抽离（简单模块直调 JSqlClient/DSLContext）
    │       │   │       ├── models/                   # 本模块独占 @Entity（Order、OrderItem）或 jOOQ 生成包
    │       │   │       ├── listeners/                # [按需] @ApplicationModuleListener 跨模块事件监听
    │       │   │       └── errors/                   # [按需] 本模块私有 ErrorCode（实现 errors.ErrorCode）
    │       │   └── inventory/                        # 同构模块（极简模块可直接平铺在 internal/）
    │       ├── config/                               # 带框架设施：WebMvc、RestClient/@HttpExchange、OpenAPI、Flyway、ModulesDetectionStrategy（启用 Modulith 运行时）
    │       ├── security/                             # 带框架设施：Spring Security 配置、JWT Filter、401/403 处理器、ActorProvider
    │       ├── web/                                  # 带框架设施：HTTP 传输层设施（禁反向依赖 modules/）
    │       │   ├── filters/                          # Servlet Filter（TraceFilter 写 MDC 与 X-Trace-Id、请求日志/限流）
    │       │   ├── handlers/                         # 唯一 GlobalExceptionHandler（@RestControllerAdvice，统一异常转信封）
    │       │   └── interceptors/                     # [按需] Spring MVC HandlerInterceptor
    │       ├── persistence/                          # 带框架设施（按需）：Jimmer 全局 Filter、逻辑删基类、jOOQ 转换器、Redis 配置
    │       ├── observability/                        # 带框架设施（按需）：Micrometer 指标、Tracing 上下文与审计日志封装
    │       ├── clients/                              # 带框架设施（按需）：外部不稳定第三方 @HttpExchange / SDK 客户端封装（禁依赖 web/modules）
    │       ├── errors/                               # 无框架公共：ErrorCode 接口、单一 BusinessException
    │       ├── types/                                # 无框架公共：ApiResponse<T>、Actor、PageResult<T>、跨 ≥2 模块纯值对象 record
    │       └── utils/                                # 无框架公共（按需）：跨 ≥2 模块纯无状态工具
    └── test/java/com/example/app/
        ├── ModulesDetectionStrategy.java             # [仅测试期用 Modulith 时] 仅将 modules/* 注册为模块
        ├── ArchitectureRulesTest.java                # @Tag("architecture") + @ArchTag("architecture") 秒级零容器护栏测试
        ├── support/                                  # [按需] TestcontainersConfiguration、共享测试夹具
        └── modules/                                  # 按业务模块镜像组织单测与集成测试
```

### 2. Gradle 多模块拓扑（大型企业 / 多独立进程按需）

```text
repo-root/
├── settings.gradle.kts                               # 注册 apps/*、modules/*、libs/*
├── gradle/libs.versions.toml
├── apps/
│   ├── api/                                          # 独立 bootJar：Web 装配入口（装配 modules/* 与 config/security/web）
│   └── worker/                                       # [按需] 独立 bootJar：异步任务 / 定时任务 / 消息消费入口
├── modules/
│   ├── orders/                                       # 独立业务子模块（对外仅暴露 api 契约包，内部实现不导出）
│   └── inventory/
└── libs/
    ├── contracts/                                    # [按需] 对外发布或跨服务共享的契约与事件定义
    └── common/                                       # 零框架 errors/types/utils 与公共基础设施模块
```

## 二、起手选型、零样板纪律与关键陷阱

| 关注点                  | 默认起点（Default）与硬约束（Must）                                                                                                                                                                                                                     | 关键陷阱与适配                                                                                                                                                   |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 构建与依赖管理          | `[Default]` `Gradle`（Kotlin DSL `build.gradle.kts` + `gradle/libs.versions.toml`）                                                                                                                                                                     | 统一使用 Version Catalog 管理依赖版本                                                                                                                            |
| 静态质量与空安全        | `[Default]` `Spotless` + `JSpecify` + `ErrorProne` + `NullAway`                                                                                                                                                                                         | 根包 `AnnotatedPackages` + `JSpecifyMode=true`，细则见 [guardrails/java.md](../guardrails/java.md)                                                               |
| 零隐式魔法编码          | `[Must]` **禁用 Lombok** 与 `1:1 Service/ServiceImpl` 透传接口；DTO、Command、事件与 `@ConfigurationProperties` 全部使用 Java `record`，依赖用显式单一构造器注入                                                                                        | 源码字面即字节码，消除与 `jimmer-apt` / ErrorProne / NullAway 的注解处理器冲突                                                                                   |
| Web、并发与 HTTP 客户端 | `[Default]` `spring-boot-starter-webmvc` + `RestClient`（外部第三方 REST 推荐声明式 `@HttpExchange` + `HttpServiceProxyFactory`）+ 虚拟线程（`spring.threads.virtual.enabled=true`）                                                                    | Web starter 为 `spring-boot-starter-webmvc`；禁用 `RestTemplate`                                                                                                 |
| 持久层与迁移            | `[Default]` `Flyway`（分模块目录 `db/migration/<module>/` 配 `spring.flyway.locations`）+ 单项目二选一 `Jimmer`（默认）或 `jOOQ`<br>`[Must]` DDL 为唯一 Schema 真理源；读写全部走强类型持久层 DSL；禁 `JdbcClient`/`JdbcTemplate` 与手写原生 SQL 字符串 | **Flyway 静默跳过**：须显式引入 `spring-boot-starter-flyway` 与方言包（如 `flyway-database-postgresql`）；禁将 jOOQ 生成包标为 `@ApplicationModule(type = OPEN)` |
| 跨模块异步事件          | `[Default]` `spring-modulith-starter-jdbc` + `@ApplicationModuleListener`（配 `republish-outstanding-events-on-restart=true`）                                                                                                                          | 借助 `event_publication` 表在事务提交后可靠投递，免手写 Outbox 轮询表                                                                                            |
| 校验、追踪与鉴权        | `[Must]` Jakarta Bean Validation（`spring-boot-starter-validation`）+ 唯一 `web/handlers/GlobalExceptionHandler`；`security/`（Spring Security）+ `web/filters/TraceFilter` + `observability/`（Micrometer Tracing）                                    | 禁分模块重复声明 `@ControllerAdvice`；在 `security/` 配置统一 `AuthenticationEntryPoint` 与 `AccessDeniedHandler` 输出 `401`/`403` 同构 `ApiResponse` 错误体     |
| 响应与错误实现          | `[Must]` `record` 建模 DTO；`ErrorCode` 仅含 `code()` 与 `defaultMessage()`                                                                                                                                                                             | 请求/响应 `record` 按资源放 `internal/dtos/`；Service 返回纯 View `record`，由 Controller 与 `GlobalExceptionHandler` 统一封装 `types/ApiResponse<T>`            |

## 三、Jimmer / jOOQ 选型与边界约束

单项目默认只引一套持久层框架，收口在模块 `internal/`、`persistence/` 与 `config/`；跨模块 `*Api` 与 Controller 签名不暴露 Jimmer/jOOQ 类型。

- **选型分流**：常规 OLTP 与多租户业务默认 **Jimmer**（`@Entity` 放 `modules/<m>/internal/models/`，本地 APT 生成本模块 `*Table.$` 且天然被 Modulith 锁死表所有权）；以复杂批量 `ON CONFLICT`、`UPDATE ... FROM` / `LATERAL`、重度报表或偏好 Schema-First 零实体样板为主时改选 **jOOQ**。
- **Jimmer 边界约束**：
  - 禁用 `.dto` 语言（不建 `src/main/dto/`）；`@Entity` 接口标 `public` 并显式写 `@Table(name = "...")`，关联注解仅限单模块聚合内（跨模块存标量 ID）。
  - 始终使用本模块生成的 `*Table.$` / `*Fetcher.$`，禁用 `jimmer-apt` 在父包生成的聚合入口类（`Tables`/`Fetchers`/`Immutables`）。
  - 写构造用 `new *Draft.Builder()...build()`（含可空字段时与 NullAway 兼容）；加载 `@IdView` 外键列用 `allTableFields()`（`allScalarFields()` 不含外键）；排除传递混入的旧版 Jackson `databind`，确保与 Spring Boot 当前 Jackson 主版本一致。
- **jOOQ 边界约束**：
  - 代码生成二选一：**零 Docker 轻量模式**用 `DDLDatabase` 基于分模块 Flyway SQL 按模块拆 `<includes>` 生成至对应模块 `internal.models.jooq`（H2 不支持的 PG 专有 DDL 用 `-- [jooq ignore start/stop]` 包裹并由集成测试兜底）；**具备 Docker 环境**可选 `testcontainers-jooq-codegen` 直连真实 PG。
  - `<generate>` 开启 `nullableAnnotation=true`、`nonnullAnnotation=true` 并将 `*AnnotationType` 设为 `org.jspecify.annotations.Nullable`/`NonNull`。
