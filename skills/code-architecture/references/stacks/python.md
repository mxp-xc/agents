# Python（FastAPI / 业务服务 / CLI）架构落地方案

以下选型与工具链均为全新项目默认（各依赖取最新稳定版）；存量项目（[architecture-principles.md](../architecture-principles.md) 分支 A/B）沿用既有框架、主版本与工具链，仅补齐缺失的架构边界与护栏。

默认档位为 **务实分层**，配套 `uv`、`pyproject.toml` 与 `app/`（库项目用 `src/<pkg>/`）；满足 L1/L2 复杂度判据时结合 [ddd-guide.md](../ddd-guide.md) 按域拆包。护栏配置与验证命令见 [guardrails/python.md](../guardrails/python.md)。

## 一、目录骨架与 L1 DDD 映射

应用服务默认布局（库项目将 `app/` 换为 `src/<pkg>/`；有队列/CLI/外部客户端时按需在 `app/` 下增设 `worker/`、`commands/`、`clients/`）：

```text
project/
├── pyproject.toml               # 依赖、Alembic 与护栏配置统一收拢于此
├── alembic/                     # [含关系型 DB] 版本化迁移（env.py + versions/）
├── app/
│   ├── main.py                  # 启动装配：应用实例、中间件、异常拦截器、路由与 service 注入
│   ├── api/                     # 接入层：router.py、deps.py（集中鉴权/操作者注入）、routes/<resource>.py
│   ├── schemas/                 # 契约层：Pydantic 请求/响应 Schema 与 HTTP 信封 ApiResponse[T]
│   ├── services/                # 业务逻辑与写事务边界（UnitOfWork/事务工厂），抛 BusinessException
│   ├── repositories/            # 数据访问层：封装持久层查询，不零散提交事务
│   ├── db/                      # base.py（DeclarativeBase + MetaData）、session.py、models/__init__.py（全模型聚合导出）
│   ├── core/                    # 【带框架横切】config.py（pydantic-settings）、security.py、middleware.py（追踪头与 contextvars）
│   ├── exceptions/              # errors.py（[无框架] ErrorCode / BusinessException）与 handlers.py（[带框架] 全局异常拦截）
│   ├── types/                   # 【无框架纯类型】零 Web/Pydantic/ORM 依赖（StrEnum、frozen dataclass VO、PageQuery/PageResult）
│   └── utils/                   # 【无框架纯工具】跨处复用时再建
└── tests/{unit,integration}/    # unit 用内存 Fake 仓储测 services；integration 走真实迁移建表测端到端切片
```

**L1 模块化 DDD 映射**（含 ≥2 个独立核心业务域时）：

| 区域 | 务实分层路径 | L1 模块化 DDD 路径 |
| --- | --- | --- |
| 业务模块 | `app/api/`, `app/schemas/`, `app/services/`, `app/repositories/`, `app/db/models/` | `app/modules/<ctx>/{interfaces,application,domain,infrastructure}/`（HTTP 公共信封留 `app/schemas/`，公共 ORM 基类与 Session 留 `app/db/`；ORM 模型由 `alembic/env.py` 直接导入各模块 `infrastructure`，避免跨包撞上 `protected` 合约） |
| 跨模块协作 | 各 `services` 模块调用 | 仅经 `app.modules.<ctx>.application` 门面，护栏详见 [guardrails/python.md](../guardrails/python.md) |

## 二、默认选型与错误/框架锚点

- **默认选型（Default）**：Web 用 `FastAPI`，校验用 `Pydantic`（接入层 `BaseModel` 与 `Field(description=...)`），ORM 与迁移用 `SQLAlchemy` + `Alembic`，HTTP 客户端用 `httpx2`（与依赖树中 `httpx` 共存；需 HTTP/2 装 `httpx2[http2]`），包管理用 `uv`，测试用 `pytest`，静态与架构护栏用 `import-linter` + `ruff` + `ty`（或 `pyrefly`）。
- **契约与纯类型分离（Must）**：`ApiResponse[T]` 继承 `pydantic.BaseModel`，放在 `app/schemas/` 保持 `app/types/` 零第三方框架依赖；`ApiResponse.fail` 声明为 `@staticmethod` 返回 `ApiResponse[None](code=code, message=message, data=None)`，避免 `@classmethod` 的 `Self` 返回类型触发 `ty` / `pyright` 报错。
- **FastAPI 异常处理器签名陷阱**：`app.add_exception_handler(BusinessException, handler)` 注册的函数参数签名声明 `exc: Exception` 并在函数体内用 `isinstance(exc, BusinessException)` 收窄，避免严格类型检查器报回调逆变错误；兜底异常处理器须确保回写追踪响应头。
- **双字段 `ErrorCode` 基类锚点**（避免默认写成单值 `StrEnum` 丢失 `default_message`；通用码放 `app/exceptions/errors.py`，业务码在务实分层放 `app/services/<domain>_errors.py`、L1 DDD 放 `app/modules/<ctx>/domain/enums.py`，常量键名将 `.` 换为 `_`）：

```python
class ErrorCode(Enum):
    code: str
    default_message: str

    def __init__(self, code: str, default_message: str) -> None:
        self.code = code
        self.default_message = default_message
```

## 三、持久层与迁移（含关系型 DB 时）

- **SQLAlchemy 约定**：公共基类继承 `DeclarativeBase`，列用 `Mapped[T]` + `mapped_column`；关系显式声明 `cascade`/`lazy` 并用 `selectinload`/`joinedload` 防 N+1；ORM 模型与 Pydantic 契约严格分文件，避免静态检查器在 `Mapped[]` 描述符上误报。启动路径禁止调用 `Base.metadata.create_all()`。
- **统一约束命名（`app/db/base.py` 锚点）**：绑定 `MetaData(naming_convention=...)` 避免匿名约束导致 `downgrade` 无法按名删除，并通过 `app/db/models/__init__.py` 显式导出全部 ORM 模型供迁移发现：

```python
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}
```

- **Alembic 初始化与关键陷阱**：
  1. 同步驱动执行 `uv run alembic init -t pyproject alembic`，异步驱动执行 `uv run alembic init -t pyproject_async alembic`；保留 `pyproject.toml` 中的 `[tool.alembic]` 并删除 `alembic.ini`（存量项目已有 `alembic.ini` 时沿用原配置；可分发 wheel/CLI 随包迁移时迁入包内并设 `script_location = "<pkg>:alembic"`）。
  2. 最小增量修改生成的 `alembic/env.py`：移除 `fileConfig(config.config_file_name)`（删 `alembic.ini` 后保留会抛 `FileNotFoundError`）；offline/online 统一从项目配置或 `config.attributes` 直接读取 DB URL（删除 `alembic.ini` 后调用 `config.get_main_option("sqlalchemy.url")` 可能抛 `CommandError`），独立迁移进程用 `poolclass=pool.NullPool`（若经 `config.set_main_option("sqlalchemy.url", url)` 写入，先将 URL 中 `%` 转义为 `%%`）；绑定 `target_metadata = Base.metadata`，在 `context.configure(...)` 开启 `compare_server_default=True`（SQLite 加 `render_as_batch=True`）。
  3. 变更与存量库流程：日常走 `alembic revision --autogenerate -m "<desc>"` -> 核对 diff 补 `downgrade()` -> `alembic upgrade head`；数据迁移用 `sa.table()` 快照或原生 SQL，不导入业务服务与 ORM 模型；存量库首次接入先核对基线并用 `alembic stamp head` 对齐，破坏性变更须经确认并按扩表->回填->切流->缩表执行。
