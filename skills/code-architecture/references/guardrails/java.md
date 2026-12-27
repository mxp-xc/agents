# Java + Spring Boot 机械架构护栏

## 一、Spring Modulith + 带修复提示的 ArchUnit 护栏（必选）

### 1. `modules/` 发现策略配置（必配）

生产仅引轻量注解包 `org.springframework.modulith:spring-modulith-api`（供 `@ApplicationModule` 与 `@NamedInterface`），测试引 `org.springframework.modulith:spring-modulith-starter-test` 与 `com.tngtech.archunit:archunit-junit5`。

在 `src/main/resources/application.properties`（或 `application.yml`）声明发现策略（Spring Modulith 2.0 通过 Spring Boot `ConfigData` 读取 `application.properties`/`application.yml`，忽略 `spring.properties`；生产未引 `spring-modulith-core` 时不触发类加载）：

```properties
spring.modulith.detection-strategy=com.example.app.ModulesDetectionStrategy
```

在 `src/test/java/com/example/app/ModulesDetectionStrategy.java` 落地策略（放测试目录，避免生产 JAR 携带 `spring-modulith-core`/ArchUnit；仅将 `modules/*` 直接子包注册为业务模块，逻辑名为 `modules.<name>`，如 `@ApplicationModule(allowedDependencies = {"modules.inventory"})`）：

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

每条规则附带 `.because(...)` 修复提示（按实际根包裁剪；存量沿用既有 ORM/JDBC 时，按需冻结或移除 `noLowLevelJdbcSqlClients`）：

```java
package com.example.app;

import com.tngtech.archunit.base.DescribedPredicate;
import com.tngtech.archunit.core.domain.JavaClass;
import com.tngtech.archunit.core.domain.JavaModifier;
import com.tngtech.archunit.core.domain.properties.CanBeAnnotated;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.stereotype.Controller;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.RestController;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.methods;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example.app", importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureRulesTest {

    private static final String[] ROOT_INFRA = {
        "com.example.app.config..", "com.example.app.web..",
        "com.example.app.persistence..", "com.example.app.gateways.."
    };

    private static final String[] PURE_COMMON = {
        "com.example.app.errors..", "com.example.app.types..", "com.example.app.utils.."
    };

    private static final DescribedPredicate<JavaClass> JIMMER_PARENT_AGGREGATORS =
        JavaClass.Predicates.resideInAnyPackage("com.example.app", "com.example.app.modules")
            .and(CanBeAnnotated.Predicates.annotatedWith("org.babyfish.jimmer.internal.GeneratedBy"));

    // 1. 模块边界、无环与 Jimmer @Entity 表所有权隔离（排除根包设施、无框架公共区与 Jimmer 父包聚合器）
    @Test
    void modularStructureShouldBeValid() {
        var ignored = JavaClass.Predicates.resideInAnyPackage(ROOT_INFRA)
            .or(JavaClass.Predicates.resideInAnyPackage(PURE_COMMON))
            .or(JIMMER_PARENT_AGGREGATORS);
        ApplicationModules.of(Application.class, ignored).verify();
    }

    // 2. 禁止业务代码引用 Jimmer 父包聚合器（Tables/Fetchers/Immutables），强制使用本模块 *Table.$
    @ArchTest
    static final ArchRule businessCodeMustNotUseJimmerParentAggregators =
        noClasses().that().resideOutsideOfPackage("com.example.app")
            .and(DescribedPredicate.not(JIMMER_PARENT_AGGREGATORS))
            .should().dependOnClassesThat(JIMMER_PARENT_AGGREGATORS)
            .because("请直接使用本模块生成的 *Table.$ / *Fetcher.$，不要引用父包跨模块聚合器 Tables/Fetchers。");

    // 3. 根包设施禁止反向依赖业务模块
    @ArchTest
    static final ArchRule rootInfrastructureMustNotDependOnBusinessModules =
        noClasses().that().resideInAnyPackage(ROOT_INFRA)
            .should().dependOnClassesThat().resideInAPackage("com.example.app.modules..")
            .allowEmptyShould(true)
            .because("根包基础设施不得反向依赖 modules/ 业务模块，请通过参数或公共接口反转依赖。");

    // 4. 无框架公共目录白名单隔离（禁依赖 Spring、Jackson、ORM、Web 或业务模块）
    @ArchTest
    static final ArchRule pureCommonPackagesMustStayFrameworkAndModuleFree =
        classes().that().resideInAnyPackage(PURE_COMMON)
            .should().onlyDependOnClassesThat(
                JavaClass.Predicates.resideInAnyPackage("java..", "org.jspecify..")
                    .or(JavaClass.Predicates.resideInAnyPackage(PURE_COMMON)))
            .because("errors/types/utils 须保持零外部框架与零业务依赖；带 Web/Jackson 注解的类请放 web/。");

    // 5. HTTP Controller 不得绕过 Service 直调持久层或暴露 Jimmer @Entity
    @ArchTest
    static final ArchRule controllersMustNotAccessPersistenceOrExposeEntities =
        noClasses().that().areAnnotatedWith(RestController.class)
            .or().areMetaAnnotatedWith(Controller.class)
            .should().dependOnClassesThat(
                JavaClass.Predicates.simpleNameEndingWith("Repository")
                    .or(CanBeAnnotated.Predicates.annotatedWith("org.babyfish.jimmer.sql.Entity"))
                    .or(JavaClass.Predicates.resideInAnyPackage(
                        "..persistence..", "org.babyfish.jimmer..",
                        "org.jooq..", "org.springframework.jdbc..")))
            .allowEmptyShould(true)
            .because("Controller 禁止直调 Repository/持久层或暴露 @Entity；请调用同模块 Service 并返回不可变 View record。");

    // 6. Service 与 Repository 禁止反向依赖接入层或 Spring Web
    @ArchTest
    static final ArchRule serviceAndRepositoryMustNotDependOnWebLayer =
        noClasses().that().haveSimpleNameEndingWith("Service")
            .or().haveSimpleNameEndingWith("Repository")
            .should().dependOnClassesThat(
                CanBeAnnotated.Predicates.annotatedWith(RestController.class)
                    .or(CanBeAnnotated.Predicates.metaAnnotatedWith(Controller.class))
                    .or(JavaClass.Predicates.resideInAnyPackage(
                        "com.example.app.web..", "org.springframework.web..", "jakarta.servlet..")))
            .because("Service/Repository 禁止反向依赖 Controller 或 Web 框架，请将 HTTP DTO 边界留在接入层。");

    // 7. 禁止低层 JDBC 客户端（DSL 内部原生 SQL 字符串逃生口靠评审守住）
    @ArchTest
    static final ArchRule noLowLevelJdbcSqlClients =
        noClasses().should().dependOnClassesThat()
            .resideInAnyPackage("org.springframework.jdbc.core..", "org.springframework.jdbc.object..")
            .because("全部数据库读写须使用所选强类型持久层 DSL（Jimmer 或 jOOQ），禁止 JdbcClient/JdbcTemplate。");

    // 8. package-private + CGLIB 代理防坑：事务宿主类与方法禁 final，事务方法禁 private（含 @ApplicationModuleListener 元注解）
    @ArchTest
    static final ArchRule transactionalMethodsAndOwnersMustNotBeFinal =
        methods().that().areAnnotatedWith(Transactional.class)
            .or().areMetaAnnotatedWith(Transactional.class)
            .or().areDeclaredInClassesThat().areAnnotatedWith(Transactional.class)
            .or().areDeclaredInClassesThat().areMetaAnnotatedWith(Transactional.class)
            .and().areNotPrivate()
            .should().notHaveModifier(JavaModifier.FINAL)
            .andShould().beDeclaredInClassesThat().doNotHaveModifier(JavaModifier.FINAL)
            .allowEmptyShould(true)
            .because("Spring CGLIB 无法拦截 final 类或 final 方法上的 @Transactional，请移除 final 修饰符。");

    @ArchTest
    static final ArchRule privateMethodsMustNotBeAnnotatedTransactional =
        methods().that().areAnnotatedWith(Transactional.class)
            .or().areMetaAnnotatedWith(Transactional.class)
            .should().notHaveModifier(JavaModifier.PRIVATE)
            .allowEmptyShould(true)
            .because("Spring CGLIB 无法拦截 private 方法，请将 @Transactional 方法改为 package-private 或 public。");
}
```

**分层扩展与存量基线**：
- **DDD 核心域附加规则**：展开四层的模块追加两条带 `.because(...)` 的 ArchUnit 规则（ArchUnit 不支持 `{a,b}` 花括号展开，直接复用 `ROOT_INFRA` 数组）：① `..domain..` 禁止依赖 `ROOT_INFRA` 与 `"..interfaces.."`, `"..application.."`, `"..infrastructure.."`, `"org.springframework.."`, `"jakarta.servlet.."`, `"java.sql.."`, `"org.babyfish.jimmer.."`, `"org.jooq.."`；② `..application..` 禁止依赖 `"..interfaces.."`, `"..infrastructure.."`, `"org.babyfish.jimmer.."`, `"org.jooq.."`。
- **存量冻结**：ArchUnit 默认 `allowEmptyShould = false`（规则 4 的 `resideInAnyPackage` 为逻辑或，只要 `errors` 非空即生效）；存量项目历史违规用 `FreezingArchRule.freeze(rule)` + `src/test/resources/archunit.properties`（`freeze.store.default.allowStoreCreation=true`）冻结并随改造收缩。

## 二、格式化、软预警、空安全与迁移校验护栏

默认基于 **Gradle（Kotlin DSL + `gradle/libs.versions.toml`）** 配置（存量 Maven 项目在 `verify` 阶段执行对应插件：配 `<annotationProcessorPaths>` 时须并列 `jimmer-apt`，Checkstyle 须限定 `${project.build.sourceDirectory}`，Error Prone 在 `-Xplugin:ErrorProne` 参数内追加 `-XepExcludedPaths:<正则>`）：

- **Spotless**：配 Google Java Format 或 Palantir Java Format，在 `check`（`spotlessCheck`）执行，设 `target("src/*/java/**/*.java")` 排除生成代码。
- **Checkstyle**：配 `FileLength (max = 350, severity = warning)` 与 `ParameterNumber (max = 4, tokens = METHOD_DEF, severity = warning)`（预警不阻断构建，放行 Spring 构造器注入），排除生成源码包路径。
- **JSpecify + NullAway（Boot 4 新项目推荐）**：通过 `net.ltgt.errorprone` 插件启用 NullAway（`JSpecifyMode=true`；JDK 21 上 `javac` 需加 `-XDaddTypeAnnotationsToSymbol=true`，JDK 22+ 免配），与 `annotationProcessor(libs.jimmer.apt)` 共存：
  - **新项目默认** `AnnotatedPackages=<basePackage>`（覆盖全部子包，免逐包维护 `package-info.java`）；**存量渐进迁移**选 `OnlyNullMarked=true`（`@NullMarked` 不跨子包继承，须按子包落 `package-info.java`；二者严禁同配）。使用 jOOQ 时均须加 `AcknowledgeRestrictiveAnnotations=true`。
  - 排除生成源码在 `options.errorprone.excludedPaths` 配正则 `.*/(generated-sources|generated/sources|generated-src)/.*`。
- **数据库迁移一致性校验（含关系型 DB 必选）**：集成测试对真实目标库/Testcontainers 跑通 Flyway 迁移；Jimmer 在测试 profile 设 `jimmer.database-validation-mode=ERROR` 校验 `@Entity` 与库表一致；jOOQ 由 `DDLDatabase` 输出至构建生成目录（`build/generated-src/jooq`，不入库），编译期对齐表结构并由集成测试兜底校验被 `-- [jooq ignore start]` … `-- [jooq ignore stop]` 跳过的方言 DDL。

## 三、验证命令与 `red-green` 探针

```bash
./gradlew check     # 含 jimmer-apt / jOOQ codegen、单测、Modulith/ArchUnit、Spotless、Checkstyle（存量 Maven 用 ./mvnw verify）
```

**`red-green` 探针**：在任一 `@RestController` 添加带持久层类型入参的临时方法（Jimmer 用 `public void archProbe(org.babyfish.jimmer.sql.JSqlClient client) {}`，jOOQ 用 `public void archProbe(org.jooq.DSLContext ctx) {}`；方法参数不被 `javac` 擦除，也不被 NullAway 编译截胡或牵连 `@SpringBootTest`）-> 单独运行 `./gradlew test --tests '*ArchitectureRulesTest'`（Maven 用 `./mvnw test -Dtest=ArchitectureRulesTest`），确认报错含规则名与修复提示 -> 撤销并复跑全绿。
