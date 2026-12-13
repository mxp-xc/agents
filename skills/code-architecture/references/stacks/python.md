# Python（FastAPI / 业务服务 / CLI）分层落地方案

Python 服务默认采用务实分层（按职责水平分层），配套 `uv`、`pyproject.toml` 与 `app/`（库项目用 `src/<pkg>/`）。通用初始化分支、响应与异常协议见 [architecture-principles.md](../architecture-principles.md)；满足 L1/L2 复杂度判据时，结合 [ddd-guide.md](../ddd-guide.md) 按域拆包。

## 一、目录结构与依赖边界

### 1. 目录结构示例

以下以应用服务（`app/`）及 `orders`、`risk` 业务资源为例；库项目将 `app/` 换为 `src/<pkg>/`，目录与文件按项目实际命名：

```text
project/
├── pyproject.toml               # 依赖、迁移与护栏配置（新建项目收拢于此）
├── alembic/                     # 数据库迁移（仅含关系型数据库的项目，与 app/ 同级）
│   ├── env.py                   # CLI 生成后改由项目配置注入 DB URL 与 ORM 元数据
│   ├── script.py.mako           # 迁移脚本模板
│   └── versions/                # 版本化迁移脚本（由 alembic revision 生成）
├── app/                         # 库项目用 src/<pkg>/，应用服务默认 app/
│   ├── main.py                  # 启动装配：创建应用实例、挂载中间件、异常拦截器与路由
│   │
│   ├── api/                     # 接入层：输入解析、鉴权依赖、调 services、返回响应
│   │   ├── router.py            # 聚合各业务子路由（由 main.py 注入 service 实例，api 零 db 导入）
│   │   ├── deps.py              # 集中鉴权、当前操作者依赖注入
│   │   └── routes/              # 按业务资源拆文件（orders.py, risk.py）
│   ├── schemas/                 # 契约层：声明式请求与响应 Schema（如 Pydantic BaseModel）
│   ├── services/                # 业务逻辑与用例层：按业务资源拆文件（orders.py, risk.py）
│   │                            # 负责事务边界、状态流转与业务校验（失败抛 BusinessException(XxxErrorCode)）
│   ├── repositories/            # 数据访问层：按业务资源拆文件，封装持久层查询（如 SQLAlchemy）
│   ├── db/                      # 数据库引擎与表模型
│   │   ├── base.py              # 公共 ORM 基类与统一 MetaData(naming_convention=...)
│   │   ├── session.py           # Engine / Session / UnitOfWork
│   │   └── models/              # ORM 表模型（按业务资源拆文件，不直接作为 API 响应返回）
│   │       └── __init__.py      # 显式导出全部 ORM 模型，作为迁移工具的 metadata 聚合入口
│   │
│   ├── core/                    # 带框架横切底座
│   │   ├── config.py            # 应用与环境变量配置入口（如 pydantic-settings）
│   │   ├── security.py          # 鉴权与凭证核验
│   │   └── middleware.py        # TraceId 中间件（写 X-Trace-Id 响应头与请求日志上下文）
│   ├── exceptions/              # 异常体系（纯语义异常与框架拦截器分离）
│   │   ├── errors.py            # [无框架] ErrorCode、BaseErrorCode 与唯一默认 BusinessException
│   │   └── handlers.py          # [带框架] 全局异常处理器（默认返回 HTTP 200 + ApiResponse 失败体，兜底异常回写 X-Trace-Id）
│   │
│   ├── types/                   # 无框架公共类型（零 Web/DB/IO 依赖）
│   │   ├── enums.py             # 跨 ≥2 模块共用的公共 StrEnum（单业务私有错误码留在各自业务模块）
│   │   ├── vo.py                # 不可变值对象（@dataclass(frozen=True)）
│   │   └── dto.py               # ApiResponse[T]、PageQuery、PageResult
│   └── utils/                   # 无框架纯工具：纯无状态辅助函数（跨处复用才建）
└── tests/
    ├── unit/                    # 内存 Fake 仓储测 services 核心业务规则（零 Web/DB 容器依赖）
    └── integration/             # 真实数据库测端到端切片
```

> 按需扩展：有异步队列、CLI 子命令或外部 HTTP 客户端时，在 `app/` 下同级增设 `worker/`、`commands/`、`clients/`；无需求时不预建空目录。若项目打包为可分发 wheel/CLI 且需随包执行迁移，可将 `alembic/` 迁入包内并设 `script_location = "<pkg>:alembic"`。

### 2. 层间依赖与运行时调用树示例

以下包路径以上述目录示例为准，落地时替换为项目实际包名：

```text
依赖方向：
  app.api ──▶ app.services ──▶ app.repositories ──▶ app.db
                   │
                   └──▶ 无框架公共区 (app.types / app.utils / app.exceptions.errors)
                        (禁止反向 import api / services / repositories / db / core 或 Web/ORM/迁移框架)

  迁移入口 (如 alembic/env.py) ──▶ 配置入口 + ORM 元数据聚合入口
  迁移脚本 (alembic/versions)  ──✕──▶ 业务服务 / ORM 模型（数据迁移用 sa.table() 快照或原生 SQL；靠 AST 单测或评审守住）
  app 业务与公共层             ──✕──▶ 迁移工具包（确需 CLI 封装迁移命令时，仅限顶层 commands/）
```

运行时请求链路示例（以订单创建为例）：

```text
HTTP Request
  └── core.middleware.TraceMiddleware
        ├── 生成或透传 trace_id -> 绑定请求上下文 / 项目日志上下文
        ├── 写入响应头: X-Trace-Id: <trace_id>
        └── api.deps.get_current_actor
              ├── 校验 Token/Header (失败抛 BusinessException(BaseErrorCode.AUTH_UNAUTHENTICATED))
              └── api.routes.orders.create_order(payload: CreateOrderRequest)
                    ├── Schema 自动校验入参 (失败由 handlers.py 转为 COMMON.PARAM.INVALID)
                    ├── 调用注入的 order_service.create_order(actor, payload)
                    │     ├── 开启写事务 (UnitOfWork / 事务工厂，边界收口在 services)
                    │     ├── 校验业务规则与状态流转 (失败抛 BusinessException(OrderErrorCode.XXX))
                    │     └── repositories.orders.save(uow, order_model) -> 提交事务
                    └── 返回 ApiResponse.ok(OrderResponse.model_validate(order))  # HTTP 200
```

## 二、统一响应与 `BusinessException` 代码示例

无外部契约特殊规定时，HTTP 服务端 API 默认返回 HTTP 200 + `ApiResponse[T]`（既有契约另有规定的从契约）。以下为代码形态示例，具体字段与业务错误码（以 `risk` 域为例）按项目实际契约调整。

示例 1：`app/types/dto.py`（零框架依赖）

```python
"""统一 API 响应与分页契约模型。"""

from typing import Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """统一 API 响应信封。"""

    code: str = "SUCCESS"
    message: str = "success"
    data: T | None = None

    @classmethod
    def ok(cls, data: T | None = None) -> "ApiResponse[T]":
        """构造成功响应。"""
        return cls(code="SUCCESS", message="success", data=data)

    @classmethod
    def fail(cls, code: str, message: str) -> "ApiResponse[None]":
        """构造失败响应。"""
        return cls(code=code, message=message, data=None)
```

示例 2：`app/exceptions/errors.py`（零框架依赖）

```python
"""错误码枚举基类、通用错误码与唯一默认业务异常。"""

from enum import Enum


class ErrorCode(Enum):
    """错误码枚举基类，通过 __init__ 绑定 code 与 default_message 字段。"""

    code: str
    default_message: str

    def __init__(self, code: str, default_message: str) -> None:
        self.code = code
        self.default_message = default_message


class BaseErrorCode(ErrorCode):
    """外层通用错误码（全大写点分层）。"""

    SUCCESS = ("SUCCESS", "success")
    COMMON_PARAM_INVALID = ("COMMON.PARAM.INVALID", "请求参数不合法")
    AUTH_UNAUTHENTICATED = ("AUTH.UNAUTHENTICATED", "未登录或身份凭证无效")
    AUTH_FORBIDDEN = ("AUTH.FORBIDDEN", "无权限执行该操作")
    COMMON_RESOURCE_NOT_FOUND = ("COMMON.RESOURCE.NOT_FOUND", "请求的资源不存在")
    COMMON_SYSTEM_ERROR = ("COMMON.SYSTEM.ERROR", "系统繁忙，请稍后重试")


class BusinessException(Exception):
    """全系统唯一默认业务异常，由全局异常处理器转换为统一响应。"""

    def __init__(self, error_code: ErrorCode, message: str | None = None) -> None:
        self.error_code = error_code
        self.message = message or error_code.default_message
        super().__init__(self.message)
```

示例 3：`app/services/risk.py`（业务特性错误码示例）

```python
"""风控服务与风控特性错误码。"""

from app.exceptions.errors import ErrorCode


class RiskErrorCode(ErrorCode):
    """风控特性错误码。"""

    RISK_INVALID = ("RISK.INVALID", "风控配置参数无效")
    RISK_CREATE_ERROR = ("RISK.CREATE.ERROR", "风控规则创建失败")
    RISK_UPDATE_ERROR = ("RISK.UPDATE.ERROR", "风控规则更新失败")
```

## 三、关键正反模式与选型细则

| 关注点 | 推荐做法 | 禁止做法 |
| --- | --- | --- |
| 服务层洁净度 | `services/` 只接收 Python 原生类型、Schema 或领域对象，抛 `BusinessException(XxxErrorCode)` | 在 `services/` 内 `import fastapi`、接 `Request` 或直接抛 `HTTPException(status_code=...)` |
| 事务边界 | 在 `services/` 用例入口统一提交/回滚（如通过 `UnitOfWork` 或事务工厂） | 在 `api/routes/` 或 `repositories/` 每个小查询里零散提交事务 |
| 契约与表模型 | 接入层声明式 Schema 与 ORM 表模型分文件；路由显式返回契约响应模型 | 路由直接裸返 ORM Model 实例 |
| 状态与公共目录 | 状态用 `StrEnum`；跨模块纯类型放 `types/`、工具放 `utils/` | 散落裸字符串状态比较；把单业务私有函数丢进全局公共目录 |
| Schema 演进与迁移 | 由迁移工具（默认 Alembic）托管全部 DDL；集成测试走迁移建表；数据迁移用 `sa.table()` 快照或原生 SQL | 在启动路径调 `Base.metadata.create_all()`；配置文件硬编码 DB 凭证；在迁移脚本里 import 业务 ORM 模型 |

### 默认选型与框架细则

- 全新项目默认选型（存量项目沿用既有技术栈，各依赖取最新稳定版）：Web 用 `FastAPI`，校验用 `Pydantic`（接入层契约使用声明式 `BaseModel` 与 `Field(description=...)`，与 ORM 模型分离），ORM 与迁移用 `SQLAlchemy` + `Alembic`，HTTP 客户端优先 `httpx2`（与依赖树中的 `httpx` 可共存；需 HTTP/2 时装 `httpx2[http2]`），包管理用 `uv`，测试用 `pytest`。
- SQLAlchemy 约定（使用 SQLAlchemy 时）：公共 ORM 基类继承 `DeclarativeBase`，列用 `Mapped[T]` 与 `mapped_column`；关系显式声明 `cascade`/`lazy`，用 `selectinload`/`joinedload` 避免循环查询触发默认 `lazy="select"` N+1。

### 数据库迁移（Alembic，仅含关系型数据库的项目）

1. 初始化与配置收拢：新建项目使用 Alembic 时运行 `uv add sqlalchemy alembic`；同步驱动执行 `uv run alembic init -t pyproject alembic`，异步驱动执行 `uv run alembic init -t pyproject_async alembic`。保留 `pyproject.toml` 中的 `[tool.alembic]` 并删除生成的 `alembic.ini`；存量项目若已使用 `alembic.ini`，沿用原配置不强行迁移。
2. 调整 CLI 生成的 `alembic/env.py`（在生成模板基础上做最小增量修改，不手写整文件，并满足项目既有 lint 规则）：
   - 移除模板中读取 `alembic.ini` 的 `fileConfig(config.config_file_name)` 调用（删除 `alembic.ini` 后保留该调用会抛 `FileNotFoundError`），接入项目既有日志初始化方案。
   - offline 与 online 模式统一从项目既有配置入口或环境变量注入数据库连接 URL（避免无 ini 时 `engine_from_config` 读到空配置），独立迁移进程禁用连接池（如传 `poolclass=pool.NullPool`）；若经 `config.set_main_option("sqlalchemy.url", url)` 写入，须先将 URL 中的 `%` 转义为 `%%`（ConfigParser 插值规则）。
   - 导入项目全部 ORM 模型的聚合入口并将公共 `MetaData` 赋给 `target_metadata`；在 `context.configure(...)` 开启 `compare_server_default=True`，使用 SQLite 时加 `render_as_batch=True`。
3. 约束命名与模型注册：为 ORM 公共 `MetaData` 绑定覆盖 `ix`/`uq`/`ck`/`fk`/`pk` 的统一 `naming_convention`（避免匿名约束导致 `downgrade` 无法按名删除），并通过单一模型聚合入口显式导入全部 ORM 模型供迁移工具发现。
4. 变更与存量库约定：
   - 日常变更顺序：`uv run alembic revision --autogenerate -m "<snake_case_desc>"` -> 人工核对 diff 并补齐 `downgrade()` -> `uv run alembic upgrade head`。
   - 标杆垂直切片（含数据库）交付首条基线迁移，集成测试通过 `alembic upgrade head` 建表，同步验证迁移脚本。
   - 已上线或存量库首次接入时，先核对基线并用 `uv run alembic stamp head` 对齐版本；破坏性变更（删表、删列、收窄类型）须经确认，必要时拆为“扩表 -> 回填 -> 切流 -> 缩表”分步执行。

示例：`app/db/base.py`（统一约束命名，可按团队命名习惯调整格式串）

```python
"""ORM 公共基类与统一约束命名约定。"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """ORM 基类，承载带命名约定的公共 MetaData。"""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
```

## 四、机械护栏：import-linter + 静态检查（含 DB 时加 alembic check）

存量项目沿用既有 linter 与类型检查器（如 `ruff`/`flake8`、`pyrefly`/`mypy`/`pyright`），补齐分层依赖护栏 `import-linter`；全新项目默认配套 `import-linter`、`ruff`、`pyrefly` 与 `pytest`（`uv add --group dev import-linter pyrefly pytest ruff`），不强制限制函数 `max-args`（FastAPI 依赖注入与关键字参数天然较多）。

参考以下示例将对应段落合并进 `pyproject.toml`（库项目改 `root_package` 与包前缀；无关系型数据库的项目省略 `post_write_hooks` 及 `forbidden_modules` 中的 `"alembic"`；按项目实际 Web/ORM 框架替换 `forbidden_modules` 中的第三方包名）：

```toml
# 可选（含 DB 时）：[tool.alembic] 基础项由 alembic init -t pyproject 自动写入，
# 按项目既有 linter/formatter 挂接自动格式化钩子（以下以 ruff 为例）
[[tool.alembic.post_write_hooks]]
name = "ruff_check"
type = "module"
module = "ruff"
options = "check --fix REVISION_SCRIPT_FILENAME"

[[tool.alembic.post_write_hooks]]
name = "ruff_format"
type = "module"
module = "ruff"
options = "format REVISION_SCRIPT_FILENAME"

# 可选（全新项目默认使用 ruff 且启用 docstring 校验时；Ruff 默认规则集无需重复写）
[tool.ruff.lint]
extend-select = ["D100", "D101", "D102", "D103", "D104"]

[tool.importlinter]
root_package = "app"
include_external_packages = true

# 注：若项目尚未创建 app.utils / app.db 等可选子包，按实际存在的模块裁剪 layers / source_modules / forbidden_modules
[[tool.importlinter.contracts]]
name = "Layered architecture dependency"
type = "layers"
layers = [
    "app.api",
    "app.services",
    "app.repositories",
    "app.db",
]

[[tool.importlinter.contracts]]
name = "Api must not bypass services to repositories, db, or alembic"
type = "forbidden"
source_modules = ["app.api"]
forbidden_modules = [
    "app.repositories",
    "app.db",
    "alembic",
]
allow_indirect_imports = true
# 推荐在 main.py 集中装配并注入 service/事务工厂，实现零豁免；若使用 api/deps.py 直连 db.session，可加 ignore_imports = ["app.api.deps -> app.db.**"]

[[tool.importlinter.contracts]]
name = "Services must not depend on web framework, api, or alembic"
type = "forbidden"
source_modules = ["app.services"]
forbidden_modules = [
    "app.api",
    "app.exceptions.handlers",
    "fastapi",
    "starlette",
    "alembic",
]

[[tool.importlinter.contracts]]
name = "Repositories and db must not depend on schemas or alembic"
type = "forbidden"
source_modules = ["app.repositories", "app.db"]
forbidden_modules = [
    "app.schemas",
    "alembic",
]

[[tool.importlinter.contracts]]
name = "Pure types, utils, and base errors must stay independent"
type = "forbidden"
source_modules = [
    "app.types",
    "app.utils",
    "app.exceptions.errors",
]
forbidden_modules = [
    "app.api",
    "app.services",
    "app.repositories",
    "app.db",
    "app.core",
    "app.schemas",
    "app.exceptions.handlers",
    "fastapi",
    "sqlalchemy",
    "alembic",
]
```

> 可选加严：`alembic/versions/` 不在 `app` 包内，`import-linter` 不扫描该目录；如需机检迁移脚本不 import 业务服务或 ORM 模型，在 `tests/unit/` 加一条轻量 `ast.parse` 单测即可。

## 五、验证命令与常见提示

以下为全新默认工具链命令示例（存量项目替换为既有 lint、类型检查与测试命令）：

```bash
uv run lint-imports && uv run ruff check && uv run ruff format --check && uv run pyrefly check && uv run pytest
```

含关系型数据库的项目，指向本地或测试库执行迁移护栏：

```bash
uv run alembic upgrade head && uv run alembic check
```

- Alembic 漂移与分叉检查：`alembic upgrade head` 在存在多头分叉时会直接报错退出；`alembic check` 在已 `upgrade head` 的库上比对 ORM `MetaData` 与数据库实际 schema，存在未生成迁移的模型变更时返回非零退出码。无可用测试库（如离线纯单测环境）时跳过迁移命令，并在 `docs/CODING_STANDARDS.md` 注明需在 CI 补跑。
- FastAPI + 静态类型检查器异常处理器签名：`app.add_exception_handler(BusinessException, handler)` 注册的处理函数签名应接收 `exc: Exception` 并在函数体内用 `isinstance(exc, BusinessException)` 收窄类型，避免严格类型检查器（如 `pyrefly`/`mypy`/`pyright`）报回调逆变类型错误。
