# Java + Spring Boot 机械架构护栏

## 一、双级验证命令与 `red-green` 探针

```bash
# 1. 秒级无容器内循环（每次改码必跑）
./gradlew spotlessCheck compileJava architectureTest unitTest

# 2. 全量外循环（改表、改契约与交付前必跑，含 Testcontainers 真库迁移与集成测试）
./gradlew check
```

**`red-green` 探针**：在任一 `@RestController` 添加带持久层类型入参的临时方法（Jimmer 用 `public void archProbe(org.babyfish.jimmer.sql.JSqlClient client) {}`，jOOQ 用 `public void archProbe(org.jooq.DSLContext ctx) {}`）→ 运行 `./gradlew architectureTest`（或 `./gradlew test --tests '*ArchitectureRulesTest'`），确认报错含规则名与修复提示 → 撤销并复跑全绿。

## 二、Spring Modulith + 带修复提示的 ArchUnit 护栏（必选）

### 1. `modules/` 发现策略配置

生产仅引轻量注解包 `org.springframework.modulith:spring-modulith-api`，测试引 `org.springframework.modulith:spring-modulith-starter-test` 与 `com.tngtech.archunit:archunit-junit5`。

在 `src/main/resources/application.yml`（或 `application.properties`）声明发现策略（Spring Modulith 通过 Spring Boot `ConfigData` 读取，生产未引 `spring-modulith-core` 时不触发类加载）：

```properties
spring.modulith.detection-strategy=com.example.app.ModulesDetectionStrategy
```

在 `src/test/java/com/example/app/ModulesDetectionStrategy.java` 落地策略（放测试目录避免生产 JAR 携带 ArchUnit；仅将 `modules/*` 直接子包注册为业务模块，逻辑名为 `modules.<name>`）：

```java
package com.example.app;

import java.util.stream.Stream;
import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class ModulesDetectionStrategy implements ApplicationModuleDetectionStrategy {
    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
            .filter(pkg -> pkg.getLocalName().equals("modules"))
            .flatMap(pkg -> pkg.getDirectSubPackages().stream());
    }
}
```

### 2. 核心架构规则（`src/test/java/<basePackage>/ArchitectureRulesTest.java`）

标 `@Tag("architecture")` 归入秒级零容器内循环；每条规则附带 `.because(...)` 修复提示：

```java
package com.example.app;

import com.tngtech.archunit.base.DescribedPredicate;
import com.tngtech.archunit.core.domain.JavaClass;
import com.tngtech.archunit.core.domain.properties.CanBeAnnotated;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@Tag("architecture")
@AnalyzeClasses(packages = "com.example.app", importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureRulesTest {

    private static final String[] ROOT_INFRA = {
        "com.example.app.config..",
        "com.example.app.security..",
        "com.example.app.web..",
        "com.example.app.persistence..",
        "com.example.app.observability..",
        "com.example.app.clients.."
    };

    private static final String[] PURE_COMMON = {
        "com.example.app.errors..", "com.example.app.types..", "com.example.app.utils.."
    };

    private static final DescribedPredicate<JavaClass> JIMMER_PARENT_AGGREGATORS =
        JavaClass.Predicates.resideInAnyPackage("com.example.app", "com.example.app.modules")
            .and(CanBeAnnotated.Predicates.annotatedWith("org.babyfish.jimmer.internal.GeneratedBy"));

    // 1. 模块边界、无环与 Jimmer @Entity 表所有权隔离
    @Test
    void modularStructureShouldBeValid() {
        var ignored = JavaClass.Predicates.resideInAnyPackage(ROOT_INFRA)
            .or(JavaClass.Predicates.resideInAnyPackage(PURE_COMMON))
            .or(JIMMER_PARENT_AGGREGATORS);
        ApplicationModules.of(Application.class, ignored).verify();
    }

    // 2. 硬禁 Lombok 隐式字节码生成
    @ArchTest
    static final ArchRule noLombok =
        noClasses().should().dependOnClassesThat().resideInAPackage("lombok..")
            .because("项目禁用 Lombok 隐式生成，请使用 Java record 与显式构造器注入。");

    // 3. 禁止引用 Jimmer 父包聚合器（Tables/Fetchers/Immutables），强制用本模块 *Table.$
    @ArchTest
    static final ArchRule businessCodeMustNotUseJimmerParentAggregators =
        noClasses().that(DescribedPredicate.not(JIMMER_PARENT_AGGREGATORS))
            .should().dependOnClassesThat(JIMMER_PARENT_AGGREGATORS)
            .because("请直接使用本模块生成的 *Table.$ / *Fetcher.$，不要引用父包跨模块聚合器 Tables/Fetchers。");

    // 4. 模块根包仅放公开契约（*Api / *Event / record / enum / package-info），实现统一沉入 internal
    @ArchTest
    static final ArchRule moduleRootOnlyContainsPublicContracts =
        classes().that().resideInAPackage("com.example.app.modules.(*)")
            .and().haveSimpleNameNotEndingWith("package-info")
            .should().haveSimpleNameEndingWith("Api")
            .orShould().haveSimpleNameEndingWith("Event")
            .orShould().beRecords()
            .orShould().beEnums()
            .allowEmptyShould(true)
            .because("模块根包仅暴露 *Api、*Event、公开 record 或 enum（成组契约放 @NamedInterface api/）；实现类请移入 internal/。");

    // 5. 模块纯规则、DTO 与公开 api/ 契约保持零 IO、零框架依赖
    @ArchTest
    static final ArchRule moduleRulesDtosAndApiMustStayPure =
        noClasses().that().resideInAnyPackage(
                "com.example.app.modules..api..",
                "com.example.app.modules..internal.rules..",
                "com.example.app.modules..internal.dtos..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "com.example.app.modules..internal.controllers..",
                "com.example.app.modules..internal.services..",
                "com.example.app.modules..internal.repositories..",
                "com.example.app.modules..internal.models..",
                "com.example.app.web..",
                "com.example.app.persistence..",
                "org.springframework.web..",
                "jakarta.servlet..",
                "org.babyfish.jimmer..",
                "org.jooq..")
            .allowEmptyShould(true)
            .because("api/、internal/rules 与 internal/dtos 须保持零 IO 纯净，禁止依赖 Controller、Service、持久层或 Web 框架。");

    // 6. 根包设施禁止反向依赖业务模块
    @ArchTest
    static final ArchRule rootInfrastructureMustNotDependOnBusinessModules =
        noClasses().that().resideInAnyPackage(ROOT_INFRA)
            .should().dependOnClassesThat().resideInAPackage("com.example.app.modules..")
            .allowEmptyShould(true)
            .because("根包基础设施不得反向依赖 modules/ 业务模块，请通过参数或公共接口反转依赖。");

    // 7. 无框架公共区白名单隔离
    @ArchTest
    static final ArchRule pureCommonPackagesMustStayFrameworkAndModuleFree =
        classes().that().resideInAnyPackage(PURE_COMMON)
            .should().onlyDependOnClassesThat(
                JavaClass.Predicates.resideInAnyPackage("java..", "org.jspecify..")
                    .or(JavaClass.Predicates.resideInAnyPackage(PURE_COMMON)))
            .because("errors/types/utils 须零外部框架与零业务依赖；带 Spring/Web/Jackson 注解的类请放 config/、security/ 或 web/。");

    // 8. 唯一全局异常拦截器收口在 web/handlers/
    @ArchTest
    static final ArchRule singleGlobalExceptionHandler =
        classes().that().areAnnotatedWith(RestControllerAdvice.class)
            .or().areAnnotatedWith(ControllerAdvice.class)
            .should().resideInAPackage("com.example.app.web.handlers..")
            .allowEmptyShould(true)
            .because("全局异常拦截器须唯一收口在 web/handlers/，禁止在业务模块分散声明 @ControllerAdvice。");

    // 9. Controller 不得直调持久层或暴露 Jimmer @Entity
    @ArchTest
    static final ArchRule controllersMustNotAccessPersistenceOrExposeEntities =
        noClasses().that().areAnnotatedWith(RestController.class)
            .or().areMetaAnnotatedWith(Controller.class)
            .or().resideInAPackage("com.example.app.modules..internal.controllers..")
            .should().dependOnClassesThat(
                JavaClass.Predicates.simpleNameEndingWith("Repository")
                    .or(CanBeAnnotated.Predicates.annotatedWith("org.babyfish.jimmer.sql.Entity"))
                    .or(JavaClass.Predicates.resideInAnyPackage(
                        "..internal.repositories..", "..internal.models..",
                        "..persistence..", "org.babyfish.jimmer..",
                        "org.jooq..", "org.springframework.jdbc..")))
            .allowEmptyShould(true)
            .because("Controller 禁止直调持久层或暴露 @Entity；请调用同模块 services 并返回 internal/dtos record。");

    // 10. 模块内 Service/Repository 与 clients/ 禁止反向依赖接入层或 Web 框架
    @ArchTest
    static final ArchRule serviceRepositoryAndClientsMustNotDependOnWebLayer =
        noClasses().that(
                JavaClass.Predicates.resideInAPackage("com.example.app.modules..")
                    .and(JavaClass.Predicates.resideInAnyPackage(
                            "..internal.services..", "..internal.repositories..")
                        .or(JavaClass.Predicates.simpleNameEndingWith("Service"))
                        .or(JavaClass.Predicates.simpleNameEndingWith("Repository")))
                    .or(JavaClass.Predicates.resideInAPackage("com.example.app.clients..")))
            .should().dependOnClassesThat(
                CanBeAnnotated.Predicates.annotatedWith(RestController.class)
                    .or(CanBeAnnotated.Predicates.metaAnnotatedWith(Controller.class))
                    .or(JavaClass.Predicates.resideInAnyPackage(
                        "com.example.app.modules..internal.controllers..",
                        "com.example.app.web..",
                        "org.springframework.web..",
                        "jakarta.servlet..")))
            .allowEmptyShould(true)
            .because("模块 Service/Repository 与 clients/ 禁止反向依赖 Controller、web/ 或 Web 框架，请将 HTTP 边界留在接入层。");

    // 11. 禁止低层 JDBC 客户端
    @ArchTest
    static final ArchRule noLowLevelJdbcSqlClients =
        noClasses().should().dependOnClassesThat()
            .resideInAnyPackage("org.springframework.jdbc.core..", "org.springframework.jdbc.object..")
            .because("全部数据库读写须使用强类型持久层 DSL（Jimmer 或 jOOQ），禁止 JdbcClient/JdbcTemplate。");
}
```

- **存量基线冻结**：既有项目历史违规用 `FreezingArchRule.freeze(rule)` + `src/test/resources/archunit.properties`（`freeze.store.default.allowStoreCreation=true`）冻结并随改造收缩。

## 三、格式化、空安全、模块化测试与迁移校验

基于 **Gradle（Kotlin DSL + `gradle/libs.versions.toml`）**：

- **Spotless**：配置 Palantir Java Format 或 Google Java Format，开启 `removeUnusedImports()` 与 `shortenFullyQualifiedTypes()`，设 `target("src/*/java/**/*.java")` 排除生成代码。
- **JSpecify + NullAway（对齐 Spring 包级 `@NullMarked`）**：
  - 使用 `net.ltgt.errorprone` + `net.ltgt.nullaway` 插件，与 `annotationProcessor(libs.jimmer.apt)` 共存。
  - 主源码编译：`options.errorprone.disableAllChecks.set(true)`、`options.errorprone.error("RequireExplicitNullMarking")`（强制每个包声明 `package-info.java` `@NullMarked`）、`nullaway { onlyNullMarked.set(true); error() }`（使用 jOOQ 时同时设 `acknowledgeRestrictiveAnnotations = true`）。
  - 排除生成目录正则 `.*/(generated-sources|generated/sources|generated-src)/.*`；测试编译显式写 `options.errorprone.enabled.set(false)`（勿写 `isEnabled = false`，避免绑定 `Task.isEnabled` 跳过 `compileTestJava`）。
- **模块化测试与 Mockito Java Agent**：
  - 按需引入对应模块化测试 starter（如 `spring-boot-starter-webmvc-test`）；在 `configurations` 中解析 `mockitoAgent`（`org.mockito:mockito-core`，`isTransitive = false`），为所有 `Test` 任务追加 `jvmArgs("-javaagent:${mockitoAgent.asPath}")`。
  - 用 JUnit `@Tag("architecture" | "unit" | "integration" | "contract")` 拆分 Gradle 任务，使 `architectureTest` 与 `unitTest` 脱离 Docker 秒级运行。
- **数据库迁移一致性校验**：集成测试在真实目标库/Testcontainers 跑通 Flyway 迁移；Jimmer 测试 profile 设 `jimmer.database-validation-mode=ERROR`；jOOQ `DDLDatabase` 生成至构建目录 `build/generated-src/jooq`（不入库）并在集成测试兜底验证方言 DDL；有外部消费者时可在集成测试导出并校验 OpenAPI 契约零漂移。
