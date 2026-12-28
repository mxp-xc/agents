# Python（FastAPI / 异步服务 / CLI）架构落地方案

面向 `uv` + `pyproject.toml` 稳定版。护栏配置见 [guardrails/python.md](../guardrails/python.md)。

## 一、自包含项目根与目录骨架

Python 项目根保持平移不变性：**单端服务直接落在仓库根，全栈或多服务仓库原样平移至 `backend/`**（根配 `[tool.uv.workspace]`）。项目根内 `{pyproject.toml, alembic/, app/, tests/}` 同级对齐，导入根恒为 `app`；各槽位默认按包目录组织（极简场景可先用同名 `.py`，增长后原位转为包目录，`[tool.tach]` 与 AST 护栏均兼容）。

```text
<python-root>/                         # 单端为仓库根；全栈/多服务为 backend/
├── pyproject.toml                     # 唯一配置源：依赖、[tool.fastapi]、[tool.alembic]、[tool.tach]、[tool.ruff]、[tool.ty]
├── alembic/                           # [含关系型 DB] 与 app/ 同级（无 alembic.ini），env.py 显式导入各模块 models
├── scripts/                           # [按需] prestart 等独立运维/迁移入口脚本
├── app/
│   ├── main.py                        # [Web 服务] create_app() 装配入口（导入期零外部 IO，支持离线导出 app.openapi()）
│   ├── cli/                           # [按需] 项目级 Typer CLI 入口包（纯 CLI 项目无 main.py/middlewares/handlers）
│   │   ├── app.py                     # Typer 根应用：命令组注册与全局选项
│   │   └── commands/                  # 按命令域拆分的子命令（薄接入层：仅调 modules/*/interface.py）
│   ├── workers/                       # [按需] 异步任务 / 定时任务入口包
│   │   ├── app.py                     # Broker 与 NullPool 独立会话装配
│   │   └── tasks/                     # 按任务域拆分的任务处理器（仅调 modules/*/interface.py）
│   ├── modules/                       # 业务容器：一级目录即界限上下文，全仓统一固定槽位
│   │   ├── orders/
│   │   │   ├── interface.py           # 跨模块唯一公开门面（函数/Protocol + 不可变 DTO/事件；禁导出 ORM 类）
│   │   │   ├── api/                   # HTTP/SSE 路由接入（仅 app.main 挂载 api/router.py）
│   │   │   │   ├── router.py          # 模块路由总表：汇总并挂接 v1 下各子资源路由
│   │   │   │   └── v1/                # 版本化子资源路由（如 orders.py、items.py；子资源多时按子域再建目录）
│   │   │   ├── schemas/               # Pydantic 请求/响应契约（与 ORM 分离；禁 SQLModel 混装）
│   │   │   ├── services/              # 用例编排、写事务边界、调本模块 models/repositories 与下游 interface.py
│   │   │   ├── rules/                 # [按需] 零 IO 纯函数状态机、策略计算
│   │   │   ├── repositories/          # [按需] 复杂查询复用或需独立替身时抽离；只 flush() 禁内部 commit()
│   │   │   ├── models/                # 本模块独占 SQLAlchemy 表模型（跨模块只存标量逻辑外键 ID）
│   │   │   └── errors.py              # [按需] 本域私有 ErrorCode
│   │   └── inventory/                 # 同构业务模块
│   ├── config/                        # 带框架设施（禁反向依赖 modules/）：settings.py、lifespan.py（LifespanState 定义）
│   ├── security/                      # 带框架设施：actor.py（ActorProvider Protocol）、jwt.py、password.py、deps.py
│   ├── middlewares/                   # 带框架设施：trace.py（纯 ASGI 写 X-Trace-Id）、access.py、cors.py（按需）
│   ├── handlers/                      # 带框架设施：exceptions.py（BusinessException 返 200 信封；框架异常保原状态码转信封；422 剥离 input）
│   ├── db/                            # [含 DB/缓存按需] base.py（AsyncAttrs + DeclarativeBase + MetaData）、session.py、redis.py
│   ├── observability/                 # 带框架设施：logging.py（structlog JSON）、context.py（contextvars）、metrics.py
│   ├── clients/                       # [按需] 外部不稳定第三方 HTTP/支付/存储/SDK 客户端封装（禁依赖 middlewares/handlers/modules）
│   ├── errors/                        # 零框架公共：code.py（ErrorCode）、exceptions.py（单一 BusinessException）
│   ├── types/                         # 零框架公共：response.py（ApiResponse[T]）、actor.py、pagination.py、stream.py
│   └── utils/                         # 零框架公共（按需）：跨 ≥2 模块纯无状态工具（如 timezone.py、id.py）
└── tests/
    ├── conftest.py                    # 共享异步测试夹具（httpx2.AsyncClient + ASGITransport + dependency_overrides）
    ├── unit/                          # 纯内存规则、外部客户端测试替身编排 + test_architecture.py
    └── integration/                   # 真实迁移建表端到端切片测试
```

## 二、默认选型与 FastAPI 运行期纪律

- **默认选型（Default）**：Web 用 `FastAPI`，校验与不可变值对象用 `Pydantic`（`frozen=True` 模型可进入业务层与 `app/types/`），ORM 与迁移用异步 `SQLAlchemy` + `Alembic`，日志用 `structlog`（JSON 输出、收口在 `app/observability/`），HTTP 客户端用 `httpx2`，认证用 `PyJWT` + `pwdlib[argon2]`，包管理用 `uv`（`[dependency-groups]`），测试用 `pytest` + `httpx2.AsyncClient(transport=ASGITransport(app=app))` + `asgi-lifespan`。
- **禁用清单（Must）**：禁用 `SQLModel`（防表模型与 API Schema 混装）、`BaseHTTPMiddleware`（流式与 `contextvars` 陷阱）、`python-jose`、`passlib`、以及启动路径执行 `Base.metadata.create_all()`。
- **FastAPI 异步与类型检查关键陷阱**：
  1. **显式 `Annotated` 依赖与 `async def`**：统一用 `type CurrentActor = Annotated[Actor, Depends(require_actor)]`；纯内存或非阻塞依赖（Header 提取、JWT 验签、读 `LifespanState`）写 `async def`，避免落入 Starlette 默认 40 线程 AnyIO 线程池。
  2. **纯 ASGI 中间件 + `HTTPConnection`**：`middlewares/` 中自定义中间件面向 `starlette.requests.HTTPConnection` 编写，同步将 `trace_id` 写入 `request.state.trace_id`，兜底 500 处理器回退读取并回写 `X-Trace-Id`（防止外层 `ServerErrorMiddleware` 执行时 `contextvars` 已重置）。
  3. **强类型 `LifespanState(TypedDict)` 与导入期零 IO**：`config/lifespan.py` 定义 `LifespanState(TypedDict)`，由 `main.py` 通过 `AsyncExitStack` 组合连接池/客户端并 `yield` 状态，依赖从 `conn.state` 读取；测试用 `asgi-lifespan` `LifespanManager` 时须向 `ASGITransport` 传 `manager.app`；模块导入期不建立外部连接，保证离线可运行 `app.openapi()` 契约测试。
  4. **基础设施依赖反转**：`security/actor.py` 定义 `ActorProvider(Protocol)` 与 `register_actor_provider(...)`，由 `main.py` 注入对应业务模块 `interface.py` 的实现，守住基础设施不反向依赖 `modules/`。
  5. **`ty` 兼容签名与 422 脱敏**：`handlers/exceptions.py` 注册异常处理器时回调签名声明 `exc: Exception` 后用 `isinstance` 收窄；`ApiResponse.fail` 声明为 `@staticmethod` 返回 `ApiResponse[None]`（避免 `@classmethod` 的 `Self` 触发 `ty` 报错）；`RequestValidationError` 日志与响应只取白名单字段（`loc`/`type`/`msg`），剥离 `input`。

## 三、持久层、短事务与 Alembic

- **读写分离 Session 与短事务纪律**：
  - `db/session.py` 提供读写分离的依赖别名：`type CurrentSession = Annotated[AsyncSession, Depends(get_db)]`（只读查询）与 `type CurrentSessionTransaction = Annotated[AsyncSession, Depends(get_db_transaction, scope="function")]`（写端点 `async with session_maker.begin()`，`scope="function"` 确保响应发出前提交或回滚）；复杂多步流程改用显式短事务 `UnitOfWork`。
  - `repositories/` 仅调用 `await session.flush()`，禁止内部 `commit()`；写事务内禁止 `await` 外部 HTTP/IO，缓存失效与事件投递在提交后执行。
  - Worker / CLI 每次事件循环独立使用 `poolclass=NullPool` 工厂并在 `finally` 中 `await engine.dispose()`，避免跨事件循环复用连接池。
- **SQLAlchemy 基类（`app/db/base.py`）**：`create_async_engine(..., hide_parameters=True, pool_pre_ping=True)` 防异常堆栈泄露绑定参数；`DeclarativeBase` 混入 `AsyncAttrs`（防异步访问未加载关系触发 `MissingGreenlet`）并绑定标准 `MetaData(naming_convention=...)`。
- **Alembic 关键约定**：
  1. 异步驱动执行 `uv run alembic init -t pyproject_async alembic`（同步用 `pyproject`）；保留 `pyproject.toml` 的 `[tool.alembic]`，配置 `file_template = "%(year)d%(month).2d%(day).2d_%(hour).2d%(minute).2d-%(rev)s_%(slug)s"`（按时间有序且防多分支冲突），并删除 `alembic.ini`。
  2. 修改 `alembic/env.py`：移除 `fileConfig(config.config_file_name)` 与 `config.get_main_option("sqlalchemy.url")`（删 `alembic.ini` 后调用会报错）；直接从项目配置或 `config.attributes` 读 DB URL 并使用 `pool.NullPool`；显式导入各模块 `models` 绑定 `target_metadata = Base.metadata`；开启 `compare_type=True`、`compare_server_default=True`、`transaction_per_migration=True`（SQLite 加 `render_as_batch=True`）。
  3. 数据迁移用 `sa.table()` 快照或原生 SQL，不导入业务服务与 ORM 模型。
