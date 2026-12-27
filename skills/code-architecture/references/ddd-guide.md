# 界限上下文拆包与 DDD 指南

## 一、界限上下文拆分与跨模块协作

### 1. 拆包 4 问

系统含 ≥2 个独立核心业务概念（如 Account、Order、Inventory）时，按以下 4 项评估：

1. **生命周期独立**：能否独立创建、流转与归档？
2. **核心主表独立**：每张主表是否仅归属一个模块写入？
3. **变更原因独立**：修改 A 规则时是否无需同步改动 B 的领域模型？
4. **门面边界清晰**：能否用 2–5 个公开门面方法概括对外能力？

全部满足则拆为独立模块 `modules/<a>/` 与 `modules/<b>/`；否则（如 Order 与 OrderItem）留在同一模块、同一聚合根内维护强一致不变量。

### 2. 跨模块黑盒协作

跨模块仅调用目标公开门面（Java 根包 Facade 或 `@NamedInterface` / TS `index.ts` / Python `interface.py`）或订阅过去式领域事件，不直接导入对方内部实现、Repository 或表模型：

| 协作场景 | 落地方案 |
| --- | --- |
| 同事务强一致写 | 上游用例开启并传播写事务（`@Transactional` 或显式传递 `UnitOfWork`/Session），调用下游公开门面共用事务，各模块只写自有表 |
| 跨模块资格/存在性校验 | 下游公开门面暴露只读方法（如 `requireActive` / `getSummaryView`），仅返不可变 View、布尔或 ID |
| 跨模块组合分页查询 | 通过受控只读 SQL 视图或下游批量查询门面，在单只读事务内同快照查总数与当前页 |
| 非强一致后置副作用 | 主事务提交后发布过去式不可变领域事件（如 `OrderConfirmedEvent`）或经异步队列消费 |

## 二、DDD（四层六边形）启用与落地

### 1. 启用判据

当单个核心模块或全复杂系统命中以下任一条件时，展开四层物理隔离（同仓支撑域可保持扁平结构）：

1. **多入站协议驱动**：同一核心状态机同时被 HTTP、MQ 消费者、gRPC 或定时任务驱动。
2. **领域与存储异构**：单聚合拼装自多张宽表/腐化表、重度 CQRS 读写异构，或必须将 ORM 持久化模型与纯内存领域模型物理隔离。
3. **高密度规则需零 IO 单测**：清结算、计费、交易风控等复杂策略引擎，需脱离 Web/ORM/DB 跑毫秒级纯内存仿真测试。

### 2. 模块内四层骨架与测试分工

以核心域 `modules/orders/` 为例（各语言具体落点见 `stacks/*.md`）：

```text
modules/orders/
├── <公开门面与事件>              # Java 根包 Facade（或给 application 标 @NamedInterface）+ Event / TS index.ts / Python interface.py
├── interfaces/                  # 入站适配层：多协议接入（rest/、mq/、rpc/ 按需建），声明式校验与契约 DTO
├── application/                 # 应用编排层：写事务边界、跨模块门面调用、归属核验、只读查询服务（Command/Query）
├── domain/                      # 纯领域核心层：零 Web/ORM/SQL/IO 依赖，毫秒级纯内存单测
│   ├── Order / OrderItem        # 聚合根与内部子实体（唯一状态变更入口）
│   ├── Money / OrderStatus      # 不可变值对象与强类型状态机（收拢状态流转与细分错误码）
│   ├── OrderErrorCode           # 本域错误码（实现根包 ErrorCode 契约）
│   └── OrderRepository          # 仅面向聚合根的仓储 Output Port 接口（出入参纯领域对象）
└── infrastructure/              # 基础设施适配层：实现 domain/application 端口（persistence/ 持久化实体与映射、gateway/ 外部防腐层）
```

- **测试分工**：DDD 模块用纯内存 Fake 仓储驱动领域与用例单测，配合真实库适配器集成测试；普通模块以状态机/规则单测配真实库或容器集成测试。

### 3. 聚合行为锚点与写/读调用树

将状态流转与细分错误码收拢在状态枚举的流转方法中，由聚合根调用并注入显式时钟（Java 示意，其他语言用等价惯用法）：

```java
// OrderStatus.java
public OrderStatus transitionToCancelled() {
    if (this == PAID) {
        throw new BusinessException(OrderErrorCode.ORDER_CANCEL_ALREADY_PAID);
    }
    if (this != PENDING) {
        throw new BusinessException(OrderErrorCode.ORDER_INVALID);
    }
    return CANCELLED;
}

// Order.java
public void cancel(String reason, Instant now) {
    this.status = this.status.transitionToCancelled();
    this.cancelReason = Objects.requireNonNull(reason, "cancel reason must not be null");
    this.updatedAt = Objects.requireNonNull(now, "now must not be null");
}
```

```text
写用例（事务与资格编排）：
OrderApplicationService.cancelOrder(actor, orderId, reason)  [写事务边界]
  ├── 1. accountFacade.requireActiveAccount(actor.id())      # 跨模块调公开门面核验实时资格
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
