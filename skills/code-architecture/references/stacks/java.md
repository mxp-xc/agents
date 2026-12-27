# Java + Spring Boot 架构落地方案

面向最新 LTS JDK + Spring Boot 4 稳定版。DDD 细则见 [ddd-guide.md](../ddd-guide.md)，护栏配置见 [guardrails/java.md](../guardrails/java.md)。

## 一、包骨架：普通模块 vs DDD 核心域

以 `com.example.app` 为例，同树展示普通模块（`inventory/`）与 DDD 核心域（`orders/`）；全复杂系统可全量采用 `orders/` 形态，多入口项目在根包同级增设 `worker/` 或 `cli/`（仅调业务模块公开门面）：

```text
com.example.app/
├── Application.java                              # @SpringBootApplication
├── modules/                                      # 业务容器：一级子包即界限上下文
│   ├── inventory/                                # ── 普通模块（≤15–20 文件保持扁平黑盒，超限按用例拆子目录）
│   │   ├── package-info.java                     # Javadoc 职责 + @ApplicationModule(allowedDependencies = {})
│   │   ├── InventoryFacade.java                  # [public] 对外唯一同步门面（出入参用独立 public record）
│   │   ├── StockDeductedEvent.java               # [public record] 跨模块过去式事件
│   │   └── internal/                             # 模块黑盒：Controller/Service/Repo 默认 package-private
│   │       ├── InventoryController.java          # HTTP 入口；单端点请求 record 静态嵌套于此，不接触 @Entity
│   │       ├── InventoryService.java             # @Transactional 编排与只读查询（返回不可变 View record，非 final）
│   │       ├── StockView.java                    # 模块内只读/响应 record（解耦 Controller 与 @Entity）
│   │       ├── Stock.java                        # 领域实体/状态方法（Jimmer @Entity 接口须标 public 与 @Table）
│   │       ├── StockStatus.java                  # 强类型状态枚举 + 本域私有 ErrorCode
│   │       └── InventoryRepository.java          # 封装 JSqlClient（用 StockTable.$）或 DSLContext，不拆单实现接口
│   └── orders/                                   # ── DDD 核心域（多协议 / 异构双模型 / 纯内存领域单测）
│       ├── package-info.java                     # Javadoc 职责 + @ApplicationModule(allowedDependencies = {"modules.inventory"})
│       ├── OrderConfirmedEvent.java              # [public record] 跨模块过去式领域事件
│       ├── interfaces/                           # 入站适配：rest/、mq/、rpc/（<3 文件平铺）
│       ├── application/                          # 用例编排：OrderApplicationService（标 @NamedInterface 或配薄 Facade）、Command、OrderQueryService
│       ├── domain/                               # 纯领域核心：零 Spring Web/TX、零 Jimmer/jOOQ、零 SQL 依赖
│       │   ├── Order.java / OrderItem.java       # 聚合根与子实体（封装状态流转与不变量）
│       │   ├── Money.java / OrderStatus.java     # 不可变 record 值对象与强类型状态机
│       │   ├── OrderErrorCode.java               # 实现 errors.ErrorCode
│       │   └── OrderRepository.java              # 仅面向聚合根的 Output Port 接口
│       └── infrastructure/                       # 基础设施适配：persistence/（仓储实现、Jimmer @Entity PO 与映射）、gateway/
├── config/                                       # 带框架设施：Clock、Web、OpenAPI、持久层配置（禁反向依赖 modules/）
├── web/                                          # 带框架设施：TraceFilter、鉴权、GlobalExceptionHandler、ApiResponse 信封
├── persistence/                                  # 带框架设施（按需）：Jimmer 全局 Filter、逻辑删基类、CDC Binlog；选 jOOQ 时生成至 persistence.jooq
├── gateways/                                     # 带框架设施（按需）：LLM / 外部不稳定服务防腐网关（Schema 校验收敛）
├── errors/                                       # 无框架公共：ErrorCode、BaseErrorCode、BusinessException
├── types/                                        # 无框架公共（按需）：Actor、PageResult、跨 ≥2 模块纯 VO/枚举（零 Jackson/OpenAPI 注解）
└── utils/                                        # 无框架公共（按需）：跨 ≥2 模块纯无状态工具
```

## 二、起手选型与运行期陷阱

| 关注点 | 默认起点（Default）与硬约束（Must） | 关键陷阱与适配 |
| --- | --- | --- |
| 构建与依赖管理 | `[Default]` `Gradle`（Kotlin DSL `build.gradle.kts` + `gradle/libs.versions.toml`） | 固定使用 Kotlin DSL 与 Version Catalog，禁用 Groovy 混写 |
| Web、并发与 HTTP 客户端 | `[Default]` `spring-boot-starter-webmvc` + `RestClient` + 虚拟线程（`spring.threads.virtual.enabled=true`） | Boot 4 Web MVC starter 为 `spring-boot-starter-webmvc`；禁用已弃用的 `RestTemplate`；JDK 21 下避免在 `synchronized` 块内执行阻塞 I/O（JDK 24+ 已消除 pinning） |
| 持久层与迁移 | `[Default]` `Flyway`（`src/main/resources/db/migration/V1__*.sql`）+ 单项目二选一 `Jimmer`（默认）或 `jOOQ`<br>`[Must]` DDL 为唯一 Schema 真理源；全部读写走所选强类型持久层 DSL 并收口在 `Repository`/持久层；禁止 `JdbcClient`/`JdbcTemplate`（ArchUnit 机检）与手写原生 SQL 字符串（评审守住，方言函数优先用类型安全 DSL） | **Boot 4 Flyway 静默跳过**：仅放 `flyway-core` 不会自动触发迁移，须显式引入 `spring-boot-starter-flyway` 与方言包（如 `flyway-database-postgresql`） |
| 声明式校验 | `[Must]` Jakarta Bean Validation（`spring-boot-starter-validation`） | 接入层入口加 `@Valid`/`@Validated`，失败由 `GlobalExceptionHandler` 映射为 `400` + `COMMON.PARAM.INVALID` |
| 追踪与集中鉴权 | `[Default]` `Spring Security`（`spring-boot-starter-security`，`@AuthenticationPrincipal`）+ `Micrometer Tracing` / `TraceFilter`<br>`[Must]` 单一前置入口完成追踪绑定与身份解析 | 配置统一 `AuthenticationEntryPoint` 与 `AccessDeniedHandler` 输出 `401`（`AUTH.UNAUTHENTICATED`）/ `403`（`AUTH.FORBIDDEN`）同构 `ApiResponse` 错误体 |
| 缓存（按需） | `[Default]` 本地 `Caffeine` + 分布式 `Redis`（`spring-boot-starter-data-redis`，按需单级或两级组合） | 缓存键带业务模块前缀与版本号并显式设 TTL；Jimmer 实体缓存仅在接入 CDC `BINLOG_ONLY` 时启用 |
| 响应与错误实现 | `[Must]` Java `record` 建模 DTO；`ErrorCode` 仅含 `code()` 与 `defaultMessage()` | 单端点请求 DTO 静态嵌套在 Controller 内；Service 返回纯 View `record` 解耦 `@Entity`，由 Controller 与 `GlobalExceptionHandler` 统一封装 `web/ApiResponse<T>`；注入 `Clock` 获取时间便于纯内存单测 |

## 三、Jimmer / jOOQ 选型与核心约束

单项目默认只引一套持久层框架，收口在各模块 `Repository`/持久层、`persistence/` 与 `config/`；Java 用 `@Transactional` 传播事务，跨模块门面与 Controller 签名不暴露 Jimmer/jOOQ 类型。

- **选型分流**：常规 OLTP 与多租户业务默认 **Jimmer**；以复杂批量条件 `ON CONFLICT`、`UPDATE ... FROM` / `LATERAL`、重度分析报表或偏好 Schema-First 零实体样板为主时改选 **jOOQ**。仅重度 CQRS 才共用 `DataSource` 并用两者（jOOQ 写入不触发 Jimmer 事务内缓存失效，启用缓存须走 CDC `BINLOG_ONLY`）。
- **Jimmer 约定**：
  - 禁用 `.dto` 语言（不建 `src/main/dto/`）；`@Entity` 接口因 `jimmer-apt` 约束须声明为 `public` 并显式写 `@Table(name = "...")`，置于本模块 `internal/`（或 DDD `infrastructure/persistence/`），关联注解仅在单模块聚合内声明（跨模块存标量 ID）。
  - 业务代码始终用本模块生成的 `*Table.$` / `*Fetcher.$`，禁用 `jimmer-apt` 在父包 `modules` 生成的聚合入口类（`Tables`/`Fetchers`/`Immutables`）。
  - 读用 `Fetcher`/Tuple 映射为领域模型或 `record`（加载 `@IdView` 外键列用 `allTableFields()`，`allScalarFields()` 不含外键），过滤用 `*If`；写用 `new *Draft.Builder()...build()`（含可空字段时与 NullAway 兼容；无空字段也可用 `*Draft.$.produce`）+ `sqlClient.save`；局部更新用 `sqlClient.saveCommand(entity).setMode(SaveMode.UPDATE_ONLY).execute()`（子集合增量用 `AssociatedSaveMode.MERGE`/`APPEND`），`@OnDissociate(DissociateAction.DELETE)` 仅限聚合内部子实体。
  - `@LogicalDeleted` 同时拦截 `createDelete` 与 `createUpdate`：物理删配 `.setMode(DeleteMode.PHYSICAL)`，恢复软删设 `LogicalDeletedBehavior.IGNORED`。
  - 高阶查询与锁控制（`asCteBaseTable`、`unionAllRecursively`、`forEach` 流式、`LockWait.SKIP_LOCKED`/`NO_WAIT`）优先调原生 DSL；Boot 4 下排除传递混入的 Jackson 2 `databind`，确保 Jimmer 走 Jackson 3。
- **jOOQ 约定**：
  - 默认用 `DDLDatabase` 基于 Flyway SQL 输出至构建生成目录的 `<basePackage>.persistence.jooq`（配 `scripts`、`sort=flyway`；PG 设 `defaultNameCase=lower` 并配 `<forcedType>` 映射 `JSONB`；H2 无法解析的 PG 专有 DDL 用 `-- [jooq ignore start]` … `-- [jooq ignore stop]` 包裹）。多模块按表归属仅在本模块 Repository 读写自有表（需强机检表所有权时，按模块拆 codegen `<includes>` 与目标子包，或加 ArchUnit 表名白名单）。
  - `<generate>` 同时开启 `nullableAnnotation=true`、`nonnullAnnotation=true` 并将 `*AnnotationType` 设为 `org.jspecify.annotations.Nullable`/`NonNull`（避免默认 JSR-305）；`batch()` 模板内算术常量用 `inline(...)`（如 `plus(inline(1))`）。
  - 开源版仅覆盖开源库且不含 AST Policies；多租户下配 PG RLS（`ENABLE` + `FORCE ROW LEVEL SECURITY` + 事务级 `set_config('app.tenant_id', ?, true)`）或显式过滤 `tenant_id`/软删列，并以跨租户集成测试兜底。
