# Java + Spring Boot 务实 DDD 落地方案

适用于现代 JDK + Spring Boot 服务（默认选用最新 LTS / 稳定版）。默认采用模块化单体（`modules/` 收拢业务域 + 根包展平横切）与模块内四层的 L1 模块化 DDD（四层细则见 [ddd-guide.md](../ddd-guide.md)，通用底线见 [architecture-principles.md](../architecture-principles.md)）。

## 一、包骨架与依赖边界

包含 ≥2 个核心业务主表或独立生命周期概念（如 `account`、`inventory`、`orders`）时，全部收拢在 `modules/` 下拆为独立子包；非业务横切与无框架公共类型直接展平在根包，避免根包业务与技术目录混排或顶层 `infrastructure/` 重名。

### 1. 目录结构示例

以下以 `com.example.app` 及 `account`/`inventory`/`orders` 业务域为例，落地时替换为项目实际根包与界限上下文：

```text
com.example.app/
├── Application.java                          # 启动入口（留根包，自动扫描全包）
│
├── modules/                                  # 【1. 业务区】唯一业务入口，按界限上下文拆包
│   ├── account/                              # 账号域（对外仅暴露 application 门面）
│   │   ├── interfaces/
│   │   ├── application/AccountApplicationService.java
│   │   ├── domain/
│   │   └── infrastructure/
│   ├── inventory/                            # 库存域（对外仅暴露 application 门面）
│   │   ├── interfaces/
│   │   ├── application/InventoryApplicationService.java
│   │   ├── domain/
│   │   └── infrastructure/
│   └── orders/                               # 订单域（按业务域组织四层）
│       ├── interfaces/
│       │   ├── rest/OrderController.java     # 协议适配、@Valid 校验、调 application、返回 ApiResponse<T>
│       │   └── dto/
│       │       ├── request/                  # CreateOrderRequest.java（一类一文件）
│       │       └── response/                 # OrderResponse.java（纯业务载荷）
│       ├── application/
│       │   ├── OrderApplicationService.java  # @Transactional 边界、跨模块门面编排、归属核验
│       │   ├── command/                      # 入参 >4 个时封装不可变 record Command
│       │   └── query/OrderQueryService.java  # 只读列表/分页投影 (@Transactional(readOnly = true))
│       ├── domain/
│       │   ├── model/Order.java              # 聚合根与子实体（封装状态流转与不变量）
│       │   ├── enums/
│       │   │   ├── OrderStatus.java          # 强类型状态枚举（含 canTransitionTo）
│       │   │   └── OrderErrorCode.java       # 本模块全大写点分层错误码（实现 ErrorCode）
│       │   └── repository/OrderRepository.java # 面向聚合根的仓储端口
│       └── infrastructure/
│           └── persistence/
│               ├── OrderRepositoryImpl.java  # 实现 OrderRepository，内部调 Mapper/JPA
│               ├── mapper/ (或 jpa/)          # 持久层框架访问接口（按所选持久层框架命名）
│               └── po/                       # L2 或异构表时独立 PO；L1 表一致时可轻量重水化
│
├── config/                                   # 【2. 带框架横切区】OpenAPI、Clock、Web、ORM 配置
├── filters/                                  # TraceFilter (写 X-Trace-Id 与 MDC)、AuthInterceptor / 身份参数解析器
├── aop/                                      # 审计、幂等切面（按需创建）
├── persistence/                              # BaseEntity、公共写锁/事务包装（按需；mq/、scheduler/ 同理）
│
├── exceptions/                               # 【3. 异常体系（纯语义层与 Spring Web 拦截层分包）】
│   ├── ErrorCode.java                        # [无框架] 错误码接口 (code() + defaultMessage())
│   ├── BaseErrorCode.java                    # [无框架] 外层通用错误码 (SUCCESS / COMMON.* / AUTH.*)
│   ├── BusinessException.java                # [无框架] 全系统唯一默认业务异常
│   └── handler/
│       └── GlobalExceptionHandler.java       # [带框架] @RestControllerAdvice（domain 严禁依赖此子包）
│
├── types/                                    # 【4. 无框架公共类型】按需建子包
│   ├── enums/                                # 跨 ≥2 模块共用的纯枚举
│   ├── vo/                                   # 跨 ≥2 模块共用的不可变值对象（Money, TimeWindow）
│   └── dto/                                  # ApiResponse.java, PageQuery.java, PageResult.java
└── utils/                                    # 【5. 无框架纯工具】跨 ≥2 模块复用的纯静态方法
```

> 单域简化条件：仅当用户明确要求单聚合微型服务（全库仅 1 张核心主表）或采用 Maven/Gradle 多模块物理分包时，才可省去 `modules/<context>` 层级。

### 2. 请求、事务与异常运行时调用树示例

以下以订单域与自定义过滤/拦截链为例，落地时按项目既有安全与链路追踪方案替换（如 Spring Security、Micrometer Tracing）：

```text
HTTP Request
  └── Trace 入口（如 Micrometer Tracing 或 TraceFilter）
        ├── 生成或透传 traceId -> 写入项目既定链路/日志上下文（如 Micrometer Tracing 或日志 MDC）
        ├── 写入响应头: X-Trace-Id: <traceId>
        └── 集中认证入口（如 Spring Security 或 AuthInterceptor / 参数解析器）
              ├── 提取并校验身份凭证 (失败抛 BusinessException(BaseErrorCode.AUTH_UNAUTHENTICATED))
              └── modules.orders.interfaces.rest.OrderController
                    ├── @Valid 触发入参校验 (失败由 GlobalExceptionHandler 转为 COMMON.PARAM.INVALID)
                    ├── 调用 OrderApplicationService.createOrder(actor, req.toCommand())  [@Transactional]
                    │     ├── accountService.requireActive(actor.id())    # 自动共享同一 Spring 事务 (REQUIRED)
                    │     ├── inventoryService.reserveStock(...)          # 跨模块仅调对方 application 门面
                    │     ├── order = Order.create(...)                   # 领域不变量校验 (失败抛 ORDER.*)
                    │     └── orderRepository.save(order)
                    └── 返回 ApiResponse.ok(OrderResponse.from(order))    # HTTP 200
```

## 二、起手选型

存量项目沿用既有技术栈；全新项目在写第一行业务代码前一次性敲定并记入 `docs/CODING_STANDARDS.md`：

| 选型项 | 落地规范 |
| --- | --- |
| 1. 持久层框架 | 统一选用一种成熟持久层方案（如 MyBatis-Plus、Spring Data JPA、jOOQ、Spring Data JDBC 等），封装在 `infrastructure/persistence` 内，禁止字符串拼接裸 SQL |
| 2. 声明式校验 | 采用 Jakarta Bean Validation（如 `spring-boot-starter-validation`），接入层入口加 `@Valid`/`@Validated`，在请求 DTO 声明字段约束 |
| 3. 追踪与集中鉴权 | 统一前置生成或透传追踪标识（回写 `X-Trace-Id` 响应头并绑定项目链路/日志上下文）；身份解析收口在单一认证入口（如 Spring Security 或参数解析器/拦截器），并确保认证与业务异常均能被全局异常处理统一格式化 |
| 4. 响应与异常体系 | 默认全量 HTTP 200 + `ApiResponse<T>`（既有契约另有规定的从契约）；全系统唯一 `BusinessException` + 分散全大写点分层 `ErrorCode` |
| 5. 契约文档 | 按需接入项目既定 API 文档/契约方案（如 OpenAPI / Springdoc，仅对外或前后端联调接口补充必要文档注解） |

### 统一响应与异常代码示例

以下为代码形态示例，具体包名、通用文案与业务错误码（以 `orders` 域为例）按项目实际契约调整：

```java
// 1. types/dto/ApiResponse.java（零框架依赖）
public record ApiResponse<T>(String code, String message, T data) {
    public static <T> ApiResponse<T> ok(T data) { return new ApiResponse<>("SUCCESS", "success", data); }
    public static ApiResponse<Void> ok() { return new ApiResponse<>("SUCCESS", "success", null); }
    public static ApiResponse<Void> fail(String code, String message) { return new ApiResponse<>(code, message, null); }
}

// 2. exceptions/ErrorCode.java & BaseErrorCode.java（零框架依赖）
public interface ErrorCode {
    String code();
    String defaultMessage();
}

public enum BaseErrorCode implements ErrorCode {
    SUCCESS("SUCCESS", "success"),
    COMMON_PARAM_INVALID("COMMON.PARAM.INVALID", "请求参数不合法"),
    AUTH_UNAUTHENTICATED("AUTH.UNAUTHENTICATED", "未登录或身份凭证无效"),
    AUTH_FORBIDDEN("AUTH.FORBIDDEN", "无权限执行该操作"),
    COMMON_RESOURCE_NOT_FOUND("COMMON.RESOURCE.NOT_FOUND", "请求的资源不存在"),
    COMMON_SYSTEM_ERROR("COMMON.SYSTEM.ERROR", "系统繁忙，请稍后重试");
    // 构造器与 code() / defaultMessage() 实现...
}

// 3. modules/orders/domain/enums/OrderErrorCode.java（各模块独立维护两层或三层全大写点分层码）
public enum OrderErrorCode implements ErrorCode {
    ORDER_INVALID("ORDER.INVALID", "订单参数或状态无效"),
    ORDER_NOT_FOUND("ORDER.NOT_FOUND", "订单不存在"),
    ORDER_CREATE_INSUFFICIENT_STOCK("ORDER.CREATE.INSUFFICIENT_STOCK", "库存不足，无法创建订单"),
    ORDER_CANCEL_ALREADY_PAID("ORDER.CANCEL.ALREADY_PAID", "已支付订单不可取消");
    // 构造器与 code() / defaultMessage() 实现...
}

// 4. exceptions/BusinessException.java（全系统默认只抛这一个业务异常类）
public class BusinessException extends RuntimeException {
    private final ErrorCode errorCode;
    public BusinessException(ErrorCode errorCode) { super(errorCode.defaultMessage()); this.errorCode = errorCode; }
    public BusinessException(ErrorCode errorCode, String message) { super(message); this.errorCode = errorCode; }
    public ErrorCode errorCode() { return errorCode; }
}
```

## 三、关键正反模式代码对比

### 1. 身份解析与响应包装示例

以下注解、类型与路由路径以订单域为例，按项目既有安全（如 `@AuthenticationPrincipal`）与接口约定替换：

```diff
 @RestController
 @RequestMapping("/api/orders")
 public class OrderController {
-    // 反例：每个方法手工解析 Header、裸返 Map 或把 traceId 塞进 data
-    @PostMapping
-    public Map<String, Object> create(@RequestHeader("X-User-Id") String rawUserId,
-                                      @RequestBody CreateOrderRequest req) { ... }

+    // 正例：前置解析强类型 Actor、@Valid 声明校验、显式返回 ApiResponse<T>
+    @PostMapping
+    public ApiResponse<OrderResponse> create(@CurrentActor Actor actor,
+                                             @Valid @RequestBody CreateOrderRequest req) {
+        OrderView view = orderApplicationService.createOrder(actor, req.toCommand());
+        return ApiResponse.ok(OrderResponse.from(view));
+    }
 }
```

### 2. 正反模式速查表

| 关注点 | 推荐做法 | 禁止做法 |
| --- | --- | --- |
| DTO 与响应 | `CreateOrderRequest`、`OrderResponse` 一类一文件；显式返回 `ApiResponse<OrderResponse>`；`traceId` 走 `X-Trace-Id` 响应头 | 把十几个嵌套 `record` 塞进单一 `*Contract.java` |
| 异常与错误码 | 全系统抛 `new BusinessException(OrderErrorCode.XXX)`；各模块独立维护 `XxxErrorCode` | 每个模块建一堆空壳异常类；或把所有模块错误码塞进同一个全局大枚举 |
| 状态流转 | `OrderStatus.canTransitionTo(target)` + 实体方法 `order.cancel(reason, now)` | 散落 `"CONFIRMED".equals(row.getStatus())` 魔法字符串 |
| 仓储边界 | `OrderRepository` 出入参仅限领域实体、值对象与强类型 ID | `Repository` 直接 `import` Controller DTO 或处理 HTTP 分页参数 |
| 长参数收敛 | 参数 >4 个时封装不可变 `Command` / `Query` record | 方法签名连续传 5 个以上零散基础类型 |
| 公共包纪律 | 跨模块枚举/VO/DTO 放 `types/{enums,vo,dto}/`，纯工具放 `utils/` | 根包业务与技术目录混排或建顶层 `infrastructure/` |

## 四、机械护栏：ArchUnit（必选）+ Checkstyle（推荐）

### 1. ArchUnit 护栏测试示例（`src/test/java/<basePackage>/ArchitectureRulesTest.java`）

引入 `com.tngtech.archunit:archunit-junit5` 随默认测试自动校验以下 4 条硬边界。下方代码以 `com.example.app` 及 `orders`/`inventory` 模块为例，落地时替换为项目实际根包、存在的横切包、业务模块清单以及项目实际使用的 Web/持久层框架包名（如 WebFlux/R2DBC、JPA、MyBatis 等）：

```text
[规则 1] ..domain..               ──✕──▶ ..interfaces.. / ..application.. / ..infrastructure.. / 带框架横切包 / Spring Web & SQL
[规则 2] types / utils / 纯异常    ──✕──▶ modules.. / 带框架横切包 / Spring & Servlet & SQL
[规则 3] ..infrastructure..       ──✕──▶ ..interfaces..  且  ..interfaces.. ──✕──▶ ..persistence..
[规则 4] modules.<A>..            ──✕──▶ modules.<B>.(interfaces|domain|infrastructure)..  且  modules.(*).. 无循环依赖
```

```java
package com.example.app;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import com.tngtech.archunit.library.dependencies.SlicesRuleDefinition;
import org.springframework.web.bind.annotation.RestController;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example.app", importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnOuterLayersOrFrameworkPackages =
        noClasses().that().resideInAPackage("..domain..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..interfaces..", "..application..", "..infrastructure..",
                "com.example.app.config..", "com.example.app.filters..", "com.example.app.aop..",
                "com.example.app.persistence..", "com.example.app.mq..", "com.example.app.scheduler..",
                "com.example.app.exceptions.handler..");

    @ArchTest
    static final ArchRule domainMustNotDependOnWebOrSqlDrivers =
        noClasses().that().resideInAPackage("..domain..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "org.springframework.web..", "jakarta.servlet..", "java.sql..");

    @ArchTest
    static final ArchRule pureCommonTypesAndUtilsMustStayIndependent =
        noClasses().that().resideInAnyPackage("com.example.app.types..", "com.example.app.utils..")
            .or().resideInAPackage("com.example.app.exceptions")
            .should().dependOnClassesThat().resideInAnyPackage(
                "com.example.app.modules..", "com.example.app.config..", "com.example.app.filters..",
                "com.example.app.aop..", "com.example.app.persistence..", "com.example.app.mq..",
                "com.example.app.scheduler..", "com.example.app.exceptions.handler..",
                "org.springframework..", "jakarta.servlet..", "java.sql..");

    @ArchTest
    static final ArchRule infrastructureMustNotDependOnInterfaces =
        noClasses().that().resideInAPackage("..infrastructure..")
            .should().dependOnClassesThat().resideInAPackage("..interfaces..");

    @ArchTest
    static final ArchRule interfacesMustNotBypassApplicationToPersistence =
        noClasses().that().resideInAPackage("..interfaces..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..domain.repository..", "..infrastructure.persistence..", "com.example.app.persistence..");

    @ArchTest
    static final ArchRule controllersMustResideInInterfaces =
        classes().that().areAnnotatedWith(RestController.class)
            .should().resideInAPackage("..interfaces..");

    // 按实际业务模块清单扩展：禁止跨模块穿透 interfaces / domain / infrastructure
    @ArchTest
    static final ArchRule ordersMustNotBypassInventoryApplicationFacade =
        noClasses().that().resideInAPackage("com.example.app.modules.orders..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "com.example.app.modules.inventory.interfaces..",
                "com.example.app.modules.inventory.domain..",
                "com.example.app.modules.inventory.infrastructure..");

    @ArchTest
    static final ArchRule businessModulesMustBeFreeOfCycles =
        SlicesRuleDefinition.slices()
            .matching("com.example.app.modules.(*)..")
            .should().beFreeOfCycles();
}
```

### 2. Checkstyle 体积与参数护栏（可选推荐）

若项目已有代码规范检查工具（如 Checkstyle、PMD、Spotless）则合并规则；使用 Checkstyle（Maven 用 `maven-checkstyle-plugin` 绑定至 `verify`，Gradle 用 `checkstyle` 插件绑定至 `check`）时配置 `ParameterNumber (max = 4)` 与 `FileLength (max = 350)`（`ParameterNumber` 按需限定 `METHOD_DEF` 以放行 Spring 构造器注入）。

## 五、验证命令

```bash
./mvnw test       # 或 mvn test；启用 Checkstyle 时执行 verify；Gradle 项目对应 ./gradlew test 或 ./gradlew check
```

确认 `ArchitectureRulesTest` 与标杆垂直切片集成测试全部通过。
