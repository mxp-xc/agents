# Java + Spring Boot 机械架构护栏

## 一、双级验证命令与 `red-green` 探针

```bash
# 1. 秒级无容器内循环（每次改码必跑）
./gradlew spotlessCheck compileJava architectureTest unitTest

# 2. 全量外循环（改表、改契约与交付前必跑，含真库迁移与集成测试）
./gradlew check
```

**`red-green` 探针**：在任一 `@RestController` 添加带持久层类型入参的临时方法（Jimmer 用 `JSqlClient`，jOOQ 用 `DSLContext`）→ 运行 `./gradlew architectureTest`，确认测试数包含全部 `@ArchTest` 且报错输出修复提示 → 撤销并复跑全绿。

## 二、Spring Modulith + ArchUnit 核心边界

### 1. `modules/` 发现策略

- **启用 Modulith 运行时特性（默认，如 `spring-modulith-starter-jdbc` 异步事件）**：将 `ModulesDetectionStrategy` 放在主源码 `src/main/java/com/example/app/config/ModulesDetectionStrategy.java`，并在 `src/main/resources/application.yml` 声明 `spring.modulith.detection-strategy=com.example.app.config.ModulesDetectionStrategy`（避免生产 `bootJar` 找不到测试类崩溃）。
- **仅做测试期架构校验（生产仅引 `spring-modulith-api`）**：策略类与 `spring.modulith.detection-strategy` 配置一并放在 `src/test/`（如 `application-test.yml`）。

```java
package com.example.app.config; // 仅测试期使用时放 src/test/java/com/example/app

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

### 2. 核心架构规则（`src/test/java/com/example/app/ArchitectureRulesTest.java`）

**必防假绿**：ArchUnit JUnit5 引擎不认 Jupiter `@Tag`，混用 `@Test` 与 `@ArchTest` 时类头必须**同时标 `@Tag("architecture")` 与 `@ArchTag("architecture")`**，否则 `includeTags("architecture")` 会静默跳过全部 `@ArchTest` 且退出码 `0`：

```java
package com.example.app;

import com.tngtech.archunit.base.DescribedPredicate;
import com.tngtech.archunit.core.domain.JavaClass;
import com.tngtech.archunit.core.domain.properties.CanBeAnnotated;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTag;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.RestController;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@Tag("architecture")
@ArchTag("architecture")
@AnalyzeClasses(packages = "com.example.app", importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureRulesTest {

    private static final String[] ROOT_INFRA = {
        "com.example.app.config..", "com.example.app.security..", "com.example.app.web..",
        "com.example.app.persistence..", "com.example.app.observability..", "com.example.app.clients.."
    };
    private static final String[] PURE_COMMON = {
        "com.example.app.errors..", "com.example.app.types..", "com.example.app.utils.."
    };
    // 仅 Jimmer 项目保留；jOOQ 项目删此谓词与规则 5
    private static final DescribedPredicate<JavaClass> JIMMER_PARENT_AGGREGATORS =
        JavaClass.Predicates.resideInAnyPackage("com.example.app", "com.example.app.modules")
            .and(CanBeAnnotated.Predicates.annotatedWith("org.babyfish.jimmer.internal.GeneratedBy"));

    // 1. 跨模块黑盒门面、表所有权隔离与无环
    @Test
    void modularStructureShouldBeValid() {
        var ignored = JavaClass.Predicates.resideInAnyPackage(ROOT_INFRA)
            .or(JavaClass.Predicates.resideInAnyPackage(PURE_COMMON))
            .or(JIMMER_PARENT_AGGREGATORS);
        ApplicationModules.of(Application.class, ignored).verify();
    }

    // 2. 基础设施与公共区禁反向依赖业务模块；公共区禁依赖 Web/持久层框架
    @ArchTest
    static final ArchRule infraAndCommonMustNotDependOnModules =
        noClasses().that().resideInAnyPackage(ROOT_INFRA).or().resideInAnyPackage(PURE_COMMON)
            .should().dependOnClassesThat().resideInAPackage("com.example.app.modules..")
            .allowEmptyShould(true)
            .because("基础设施与公共区禁止反向依赖 modules/，请通过接口反转依赖。");

    @ArchTest
    static final ArchRule commonMustNotDependOnWebOrPersistence =
        noClasses().that().resideInAnyPackage(PURE_COMMON)
            .should().dependOnClassesThat().resideInAnyPackage(
                "org.springframework.web..", "jakarta.servlet..",
                "org.springframework.jdbc..", "org.babyfish.jimmer..", "org.jooq..")
            .allowEmptyShould(true)
            .because("errors/types/utils 禁止依赖 Web 或持久层框架。");

    // 3. Controller 禁直触持久层或暴露 @Entity
    @ArchTest
    static final ArchRule controllersMustNotAccessPersistence =
        noClasses().that().areAnnotatedWith(RestController.class)
            .or().areMetaAnnotatedWith(Controller.class)
            .or().resideInAPackage("com.example.app.modules..internal.controllers..")
            .should().dependOnClassesThat(
                CanBeAnnotated.Predicates.annotatedWith("org.babyfish.jimmer.sql.Entity")
                    .or(JavaClass.Predicates.resideInAnyPackage(
                        "..internal.repositories..", "..internal.models..",
                        "org.springframework.jdbc..", "org.babyfish.jimmer..", "org.jooq..")))
            .allowEmptyShould(true)
            .because("Controller 禁止直触持久层或暴露 @Entity，请经同模块 services 返回 DTO record。");

    // 4. 模块业务层与 clients 禁反向依赖 Web 接入层（放行 RestClient/@HttpExchange 所在的 web.client/web.service）
    @ArchTest
    static final ArchRule businessAndClientsMustNotDependOnWebEntry =
        noClasses().that(
                JavaClass.Predicates.resideInAPackage("com.example.app.modules..")
                    .and(JavaClass.Predicates.resideInAnyPackage(
                            "..internal.services..", "..internal.repositories..", "..internal.rules..")
                        .or(JavaClass.Predicates.simpleNameEndingWith("Service"))
                        .or(JavaClass.Predicates.simpleNameEndingWith("Repository")))
                    .or(JavaClass.Predicates.resideInAPackage("com.example.app.clients..")))
            .should().dependOnClassesThat().resideInAnyPackage(
                "com.example.app.modules..internal.controllers..",
                "com.example.app.web..",
                "org.springframework.web.bind..",
                "org.springframework.web.servlet..",
                "jakarta.servlet..")
            .allowEmptyShould(true)
            .because("业务层与 clients/ 禁止反向依赖 Controller、web/ 或 Servlet 接入层。");

    // 5. [仅 Jimmer] 禁止引用父包跨模块聚合器 Tables/Fetchers，强制用本模块 *Table.$
    @ArchTest
    static final ArchRule noJimmerParentAggregators =
        noClasses().that(DescribedPredicate.not(JIMMER_PARENT_AGGREGATORS))
            .should().dependOnClassesThat(JIMMER_PARENT_AGGREGATORS)
            .allowEmptyShould(true)
            .because("请直接使用本模块生成的 *Table.$ / *Fetcher.$，不要引用父包跨模块聚合器。");
}
```

## 三、Gradle 与空安全必防硬坑

- **NullAway 零样板配置**：对主源码根包配 `NullAway:AnnotatedPackages=com.example.app` + `NullAway:JSpecifyMode=true`（无需给全仓几十个子包手铺 `package-info.java`；`AnnotatedPackages` 与 `OnlyNullMarked` 互斥，勿同时设），排除生成目录 `.*/(generated-sources|generated/sources|generated-src)/.*`；**测试编译关 ErrorProne 必须写 `options.errorprone.enabled.set(false)`**（写 `isEnabled = false` 会绑定 Gradle `Task.isEnabled` 静默跳过 `compileTestJava`）。
- **测试分层与迁移校验**：用 JUnit `@Tag("architecture" | "unit" | "integration")` 拆出脱离容器秒跑的 `architectureTest` / `unitTest`（默认 `test` 可 `excludeTags("architecture", "unit")` 避免 `check` 重复执行）；Mockito 在现代 JDK 下需通过 `configurations.create("mockitoAgent")` 挂载 `-javaagent`；Jimmer 测试 profile 开 `jimmer.database-validation-mode=ERROR`；既有项目历史违规用 `FreezingArchRule.freeze(rule)` 冻结收缩。
