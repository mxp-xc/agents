# Java + Spring Boot 机械架构护栏

在项目目录骨架与标杆垂直切片就位后，接入以下护栏并完成 `red-green` 探针验证。

## 一、ArchUnit 架构护栏（必选）

引入 `com.tngtech.archunit:archunit-junit5`，在 `src/test/java/<basePackage>/ArchitectureRulesTest.java` 落地以下规则（按项目实际根包、存在的横切包、业务模块清单及持久层/MQ 框架包名裁剪）：

```java
package com.example.app;

import com.tngtech.archunit.core.domain.JavaClass;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import com.tngtech.archunit.library.dependencies.SlicesRuleDefinition;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.web.bind.annotation.RestController;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example.app", importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureRulesTest {

    private static final String MODULES_PREFIX = "com.example.app.modules.";

    @ArchTest
    static final ArchRule domainMustNotDependOnOuterLayersOrFrameworkPackages =
        noClasses().that().resideInAPackage("..domain..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..interfaces..", "..application..", "..infrastructure..",
                "com.example.app.config..", "com.example.app.filters..", "com.example.app.aop..",
                "com.example.app.persistence..", "com.example.app.mq..", "com.example.app.scheduler..",
                "com.example.app.exceptions.handler..");

    @ArchTest
    static final ArchRule domainMustNotDependOnExternalFrameworks =
        noClasses().that().resideInAPackage("..domain..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "org.springframework.web..", "jakarta.servlet..", "java.sql..",
                "jakarta.persistence..", "org.hibernate..", "org.springframework.data..",
                "org.springframework.jdbc..", "com.baomidou..", "org.jooq..",
                "org.springframework.amqp..", "org.springframework.kafka..");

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
    static final ArchRule applicationMustNotDependOnInterfacesOrWeb =
        noClasses().that().resideInAPackage("..application..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..interfaces..", "org.springframework.web..", "jakarta.servlet..");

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

    @ArchTest
    static void modulesMustOnlyAccessOtherModulesViaApplicationFacade(JavaClasses classes) {
        Set<String> modules = classes.stream()
            .map(JavaClass::getPackageName)
            .filter(p -> p.startsWith(MODULES_PREFIX))
            .map(p -> p.substring(MODULES_PREFIX.length()).split("\\.")[0])
            .collect(Collectors.toSet());
        for (String from : modules) {
            for (String to : modules) {
                if (from.equals(to)) {
                    continue;
                }
                noClasses().that().resideInAPackage(MODULES_PREFIX + from + "..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                        MODULES_PREFIX + to + ".interfaces..",
                        MODULES_PREFIX + to + ".domain..",
                        MODULES_PREFIX + to + ".infrastructure..")
                    .check(classes);
            }
        }
    }

    @ArchTest
    static final ArchRule businessModulesMustBeFreeOfCycles =
        SlicesRuleDefinition.slices()
            .matching("com.example.app.modules.(*)..")
            .should().beFreeOfCycles();
}
```

**防假绿、裁剪与存量基线**：
- **空包报错**：ArchUnit 默认 `allowEmptyShould = false`，每条规则的 `that()` 必须至少匹配到真实类（因此先落垂直切片再启护栏；若单域尚未建 `utils/` 等空包，待实际建包后再并入规则）。
- **单域四层裁剪（无 `modules/`）**：删除最后两条多模块规则，并将 `pureCommonTypesAndUtilsMustStayIndependent` 中的 `com.example.app.modules..` 替换为 `com.example.app.interfaces..`、`com.example.app.application..`、`com.example.app.domain..`、`com.example.app.infrastructure..`。
- **存量基线冻结**：既有项目或未上线分批重整时，对含历史违规的规则用 `FreezingArchRule.freeze(rule)` 并在 `src/test/resources/archunit.properties` 设置 `freeze.store.default.allowStoreCreation=true` 锁定现状（Checkstyle 配合 suppressions 豁免遗留大文件），后续随改造收缩基线。

## 二、格式化、体积与空安全护栏（推荐）

- **Spotless（推荐默认）**：配 Google Java Format 或 Palantir Java Format，在 Maven `verify`（`spotless:check`）或 Gradle `check`（`spotlessCheck`）阶段执行。
- **Checkstyle**：配 `FileLength (max = 350)` 与 `ParameterNumber (max = 4)`（按需限定 `METHOD_DEF` 以放行 Spring 构造器注入），绑定至 Maven `verify` 或 Gradle `check`。
- **JSpecify + NullAway（Spring Boot 4 新项目推荐）**：配合 Error Prone 编译期插件启用 NullAway（`JSpecifyMode=true`），并**二选一**配置 `OnlyNullMarked=true` 或 `AnnotatedPackages=<basePackage>`（两者缺一或同时配置都会在编译期直接报错）；存量项目按包渐进开启，不直接全仓设 `ERROR`。

## 三、验证命令与 `red-green` 探针

```bash
./mvnw verify     # 仅跑单测与 ArchUnit 时用 ./mvnw test；Gradle 对应 ./gradlew check 或 ./gradlew test
```

**`red-green` 探针**：在任一 `domain` 类中声明 `private jakarta.persistence.EntityManager probe;` 字段或给类加 `@org.springframework.web.bind.annotation.RestController`（**必须实际使用该类型**，仅写未使用 `import` 会被 `javac` 擦除导致字节码检查假绿）-> 运行 `./mvnw test` 确认 `ArchitectureRulesTest` 报红失败 -> 撤销改动并复跑确认全绿。
