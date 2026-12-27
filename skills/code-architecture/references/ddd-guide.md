# 务实 DDD 落地指南

仅当通过 [architecture-principles.md](architecture-principles.md) 选定 **L1 模块化 DDD** 或 **L2 六边形 DDD** 时读取本文。

## 一、界限上下文拆分与跨模块拓扑

系统含 ≥2 个独立核心业务概念时，在 `modules/` 下按界限上下文垂直拆包。

### 1. 拆包 4 问

```text
评估业务概念 A 与 B（如 Account vs Order vs Inventory）：
  ├── 1. 生命周期独立？（独立创建、流转、归档）
  ├── 2. 核心主表独立？（每张主表仅归属一个模块写改）
  ├── 3. 变更原因独立？（改 A 规则无需同步改 B 的领域模型）
  └── 4. 门面边界清晰？（可用 2~5 个 application 门面方法概括对外能力）
        ├── 全部满足 ──▶ 拆分为独立模块 modules/<a>/ 与 modules/<b>/
        └── 否则（如 Order 与 OrderItem）──▶ 留在同一模块、同一聚合根内维护强一致不变量
```

### 2. 模块内四层与跨模块门面拓扑

```text
模块内四层单向依赖：
  interfaces (协议适配) ──▶ application (用例与事务) ──▶ domain (规则与模型) ◀── infrastructure (持久化与外部IO)

跨模块黑盒协作（以 orders 调 inventory 为例）：
  modules/orders/application ──[允许]──▶ modules/inventory/application（或其 index.ts 公开门面 / 只读视图）
  modules/orders/**          ──[阻断]──▶ modules/inventory/(interfaces | domain | infrastructure)
```

## 二、模块内四层目录与建模规范

### 1. 四层目录骨架（唯一事实源）

子包收敛遵循 [architecture-principles.md](architecture-principles.md) 阈值，无需求目录按需再建；以下以 `modules/orders/` 为例（语言文件粒度见对应 `stacks/*.md`）：

```text
modules/orders/
├── interfaces/                  # 薄协议适配：声明式校验、调 application、返回契约响应
│   ├── rest/                    # HTTP 接入（多协议同级建 rpc/、mq/、cli/）
│   └── dto/{request,response}/  # 请求与响应契约模型（与存储实体分离）
├── application/                 # 用例编排：写事务边界、跨模块门面调用、权限归属核验
│   ├── OrderApplicationService  # 写用例入口与对外模块门面（TS 经模块根 index.ts 导出）
│   ├── command/                 # 入参 >4 个时封装不可变 Command
│   └── query/                   # OrderQueryService（只读列表/分页投影）
├── domain/                      # 核心业务层：零 Web/ORM/框架横切依赖，可纯内存单测
│   ├── model/                   # 聚合根 Order、内部子实体 OrderItem
│   ├── vo/                      # 本域不可变值对象（跨模块共用提入根包 types/vo/）
│   ├── enums/                   # 强类型状态枚举与本模块 ErrorCode
│   ├── repository/              # 仅面向聚合根定义仓储端口接口
│   ├── service/                 # [按需] 跨多实体纯内存规则或 Policy
│   └── event/                   # [按需] 过去式不可变领域事件（如 OrderConfirmedEvent）
└── infrastructure/              # 技术实现：仅向内依赖 domain 与 application
    ├── persistence/             # 仓储实现、ORM/SQL 适配及异构表/L2 下的持久化模型（po/）
    └── gateway/                 # [按需] 第三方外部 SDK 防腐层
```

### 2. `domain/` 聚合行为锚点与组件规则

将状态流转、不变量与显式时钟收拢在聚合根行为方法中（以 Java 形态示意，其他语言用等价惯用法）：

```java
public void cancel(String reason, Instant now) {
    Objects.requireNonNull(reason, "cancel reason must not be null");
    Objects.requireNonNull(now, "now must not be null");
    if (this.status == OrderStatus.PAID) {
        throw new BusinessException(OrderErrorCode.ORDER_CANCEL_ALREADY_PAID);
    }
    if (!this.status.canTransitionTo(OrderStatus.CANCELLED)) {
        throw new BusinessException(OrderErrorCode.ORDER_INVALID);
    }
    this.status = OrderStatus.CANCELLED;
    this.cancelReason = reason;
    this.updatedAt = now;
}
```

- **聚合根（`model/`）**：唯一外部修改入口；跨聚合仅持有对方强类型 ID 或必要快照值，由 `application` 编排协作。
- **值对象（`vo/`）**：无 ID、不可变、构造器完成自校验。
- **状态与错误码（`enums/`）**：状态枚举自带合法流转判断（如 `canTransitionTo`）；特性错误码实现根包 `ErrorCode` 契约。
- **仓储端口（`repository/`）**：只为聚合根建仓储；出入参限于领域实体、值对象与 ID。

### 3. `application/` 写用例与读查询调用树

```text
写用例（事务与资格编排）：
OrderApplicationService.cancelOrder(actor, orderId, reason)  [写事务边界]
  ├── 1. accountFacade.requireActiveAccount(actor.id())      # 跨模块调门面核验实时资格
  ├── 2. order = orderRepository.findById(orderId)           # 加载聚合根（缺失抛 ORDER.NOT_FOUND）
  ├── 3. order.assertOwnedBy(actor.id())                     # 归属核验（越权抛 AUTH.FORBIDDEN）
  ├── 4. order.cancel(reason, clock.instant())               # 注入时钟驱动状态流转
  ├── 5. orderRepository.save(order)                         # 持久化聚合状态
  └── 6. auditLog.record("order_cancelled", ...)             # 结构化审计日志（自动带上下文 traceId）

读查询（轻量 CQRS 投影，绕开写侧聚合根）：
OrderController.listOrders(queryDto)
  └── OrderQueryService.pageOrders(pageQuery)                [只读事务边界]
        └── OrderReadRepository -> 同快照查 total + items -> 返回 PageResult<OrderSummaryView>
```

## 三、跨模块协作与 L1 / L2 裁剪对照

### 1. 跨模块协作模式

| 场景 | 落地方案 |
| --- | --- |
| 同事务强一致写 | 上游 `application` 开启并传播写事务（声明式事务传播或显式传递 `UnitOfWork`/Session，公共包装放根包 `persistence/` 或 `db/`），调用下游 `application` 门面共用事务，各模块只写自有表 |
| 跨模块资格/存在性校验 | 下游 `application` 暴露只读门面（如 `requireActive` / `getSummaryView`），仅返不可变 View、布尔或 ID |
| 跨模块组合分页查询 | 通过受控只读 SQL 视图或专属读查询通道，在单只读事务内同时查总数与当前页 |
| 非强一致后置副作用 | 主事务提交后发布过去式领域事件或经根包 `mq/` 异步消费 |

### 2. L1 与 L2 裁剪对照表

| 维度 | L1 模块化 DDD（默认） | L2 六边形 DDD |
| --- | --- | --- |
| 持久映射 | 表与领域实体 1:1 对齐且无重度框架/ORM 耦合时，仓储实现读取轻量 Row 后经领域构造器重水化；出现拆表、大量技术列或框架耦合时独立 `po/` 显式映射 | `domain` 零框架与 ORM 依赖；领域模型与持久化模型物理分离，底层 DB 异常隔离在 `infrastructure/` 内 |
| 端口抽象 | 仅对聚合根仓储、外部网关与只读查询建接口；应用服务直接写具体实现 | 为用例定义显式入站/出站端口接口（`InputPort` / `OutputPort`） |
| 读路径 | `application` 定义只读查询服务/端口，`infrastructure` 直接投影视图 | 独立 CQRS 读模型管道，与写侧存储模型解耦 |
| 测试组合 | 真实数据库/容器集成测试 + 核心领域不变量单测 + 机械护栏 | 内存 Fake 仓储驱动的领域/用例单测 + 适配器契约测试 + 机械护栏 |
