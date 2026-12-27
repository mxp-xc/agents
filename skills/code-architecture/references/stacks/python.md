# Python（FastAPI / 业务服务 / CLI）架构落地方案

面向 `uv` + `pyproject.toml` 最新稳定版。DDD 细则见 [ddd-guide.md](../ddd-guide.md)，护栏配置见 [guardrails/python.md](../guardrails/python.md)。

## 一、目录骨架

服务项目用 `app/`（可分发库用 `src/<pkg>/`）；基础设施目录内容极简时可先用同名 `.py`，增长后转为包目录（`[tool.tach]` 与 AST 护栏均兼容）；每个模块独占自己的 `models`，跨模块仅经 `interface.py` 协作：

```text
project/
├── pyproject.toml                   # 依赖、Alembic、[tool.tach] 与 Ruff/ty 配置统一收拢于此
├── alembic/                         # [含关系型 DB] 版本化迁移（env.py 显式导入各模块 models）
├── app/
│   ├── main.py                      # HTTP 启动装配：FastAPI 实例、中间件、异常拦截器、路由挂载
│   ├── worker.py / cli.py           # [按需] 异步任务 Worker / CLI 入口，仅调 modules/*/interface.py
│   ├── modules/                     # 业务容器：一级目录即界限上下文
│   │   ├── orders/                  # 普通模块扁平内聚（单职责增长后转为同名子包；DDD 核心域下沉四层）
│   │   │   ├── interface.py         # 对外唯一公开门面与导出 DTO/事件（其他模块仅可导入此文件）
│   │   │   ├── router.py            # FastAPI 路由与鉴权依赖注入（仅 app.main 可挂载）
│   │   │   ├── schemas.py           # Pydantic v2 请求/响应契约（与 ORM 模型分离）
│   │   │   ├── service.py           # 用例编排、写事务边界与强类型状态流转（抛 BusinessException）
│   │   │   ├── repository.py        # 封装 SQLAlchemy 查询与写落库（不零散 commit）
│   │   │   └── models.py            # 本域独占 ORM 表模型（跨模块禁止直接导入）
│   │   └── inventory/
│   │       └── ...
│   ├── config/                      # 带框架设施：pydantic-settings 环境变量与装配（禁反向依赖 modules/）
│   ├── logging/                     # 带框架设施：结构化日志配置、contextvars 追踪上下文与 TRACE_HEADER
│   ├── middlewares/                 # 带框架设施：HTTP 追踪头绑定（写 X-Trace-Id）、集中鉴权与请求中间件
│   ├── handlers/                    # 带框架设施：全局异常拦截器（通用码映 4xx/5xx，领域业务码返 200 信封）
│   ├── db/                          # 带框架设施：base.py（DeclarativeBase + MetaData）、session.py
│   ├── gateways/                    # 带框架设施（按需）：LLM / 外部不稳定服务防腐网关（Pydantic Schema 收敛）
│   ├── errors/                      # 无框架公共：ErrorCode、BaseErrorCode、单一 BusinessException
│   ├── types/                       # 无 Web/DB：ApiResponse[T]、Actor、PageResult、跨 ≥2 模块不可变值对象（frozen Pydantic/dataclass）
│   └── utils/                       # 无框架公共（按需）：跨 ≥2 模块纯无状态工具
└── tests/{unit,integration}/        # unit 测纯规则/Fake 仓储与 AST 边界；integration 走真实迁移建表测端到端切片
```

## 二、默认选型与框架锚点

- **默认选型（Default）**：Web 用 `FastAPI`，校验与不可变值对象用 `Pydantic v2`（允许 `frozen=True` 模型进入业务层与 `app/types/`，禁业务层依赖 `fastapi`/`starlette`/`sqlalchemy`），ORM 与迁移用 `SQLAlchemy 2.0` + `Alembic`，日志用 `structlog`（或标准库结构化 JSON `logging`，独立收口在 `app/logging/`），HTTP 客户端用 `httpx2`，包管理用 `uv`，测试用 `pytest`。
- **FastAPI 与类型检查陷阱**：
  - `app.add_exception_handler(BusinessException, handler)` 回调签名声明 `exc: Exception` 并在函数体内用 `isinstance(exc, BusinessException)` 收窄，避免严格类型检查器报回调逆变错误；追踪中间件须同步将 `trace_id` 写入 `request.state.trace_id`，兜底 500 处理器回退读取并回写响应头（防止外层 `ServerErrorMiddleware` 执行时 `contextvars` 已被 `finally` 重置而丢失 `X-Trace-Id`）。
  - 统一信封 `ApiResponse[T]` 放 `app/types/`（`code` / `message` / `data`，`router` 与 `handlers` 封装返回，`service` 只返纯模型/View）；`ApiResponse.fail` 声明为 `@staticmethod` 返回 `ApiResponse[None]`（避免 `@classmethod` 的 `Self` 触发 `ty` 报错）。
- **双字段 `ErrorCode` 基类锚点**（通用码放 `app/errors/`，业务码放本模块 `errors.py` 或 `service.py`）：

```python
class ErrorCode(Enum):
    code: str
    default_message: str

    def __init__(self, code: str, default_message: str) -> None:
        self.code = code
        self.default_message = default_message
```

## 三、持久层与迁移（含关系型 DB 时）

- **SQLAlchemy 约束**：ORM 模型与 Pydantic 契约分文件；启动路径禁止 `Base.metadata.create_all()`；跨模块外键只存标量 ID，不跨模块建 ORM `relationship()`。
- **统一约束命名（`app/db/base.py` 锚点）**：绑定 `MetaData(naming_convention=...)` 避免匿名约束导致 `downgrade` 无法按名删除，并在 `alembic/env.py` 显式导入各模块 `models` 供迁移发现：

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
  1. 同步驱动执行 `uv run alembic init -t pyproject alembic`，异步驱动执行 `uv run alembic init -t pyproject_async alembic`；保留 `pyproject.toml` 的 `[tool.alembic]` 并删除 `alembic.ini`（随 wheel 分发迁移时迁入包内并设 `script_location = "<pkg>:alembic"`）。
  2. 最小增量修改 `alembic/env.py`：移除 `fileConfig(config.config_file_name)`（删 `alembic.ini` 后保留会抛 `FileNotFoundError`）；offline/online 直接从项目配置或 `config.attributes` 读取 DB URL（避免 `config.get_main_option("sqlalchemy.url")` 抛 `CommandError`；经 `config.set_main_option` 写入时 `%` 转义为 `%%`）；独立迁移进程用 `poolclass=pool.NullPool`；绑定 `target_metadata = Base.metadata` 并开启 `compare_server_default=True`（SQLite 加 `render_as_batch=True`）。
  3. 数据迁移用 `sa.table()` 快照或原生 SQL，不导入业务服务与 ORM 模型；破坏性变更按扩表->回填->切流->缩表执行。
