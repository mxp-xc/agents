# Python 机械架构护栏

所有配置收拢在项目根的 `pyproject.toml`，无额外根配置文件。

## 一、安装、双级验证命令与 `red-green` 探针

```bash
uv add --group dev tach pytest ruff ty
```

```bash
# 1. 秒级无容器内循环（每次改码必跑；含导入期零 IO 的 app.openapi() 契约测试）
uv run tach check && uv run ruff check && uv run ruff format --check && uv run ty check && uv run pytest tests/unit

# 2. 全量外循环（改表、改契约与交付前必跑；无可用 DB 时显式跳过并在汇报注明）
uv run alembic upgrade head && uv run alembic check && uv run pytest tests/integration
```

**`red-green` 探针**：

1. 在 `app/modules/orders/services/` 临时插入跨模块内部导入（如 `from app.modules.inventory.models import Stock`）→ 跑 `uv run tach check` 确认报红 → 撤销并复跑全绿。
2. 在同一文件临时插入 `import fastapi` → 跑 `uv run pytest tests/unit/test_architecture.py` 确认报红并输出修复指令 → 撤销并复跑全绿。

## 二、`pyproject.toml` 配置

### 1. `[tool.tach]` 模块边界与接口隔离

锁定业务模块公开门面（`interface`）、路由挂载权限（`api.router` 仅 `app.main` 可导）、无环依赖与跨模块表模型隔离：

```toml
[tool.fastapi]
entrypoint = "app.main:app"

[tool.tach]
source_roots = ["."]
forbid_circular_dependencies = true

# 启动装配与多入口：仅挂载 api.router 或调用 modules/*/interface（按需增删 cli / workers）
[[tool.tach.modules]]
path = "app.main"
depends_on = [
  "app.modules.orders",
  "app.modules.inventory",
  "app.config",
  "app.security",
  "app.middlewares",
  "app.handlers",
  "app.db",
  "app.clients",
  "app.observability",
]

[[tool.tach.modules]]
path = "app.cli"
depends_on = [
  "app.modules.orders",
  "app.modules.inventory",
  "app.config",
  "app.db",
  "app.clients",
  "app.observability",
]

[[tool.tach.modules]]
path = "app.workers"
depends_on = [
  "app.modules.orders",
  "app.modules.inventory",
  "app.config",
  "app.db",
  "app.clients",
  "app.observability",
]

# 业务模块：跨模块仅可导入对方 interface（自动阻断跨模块直引 models / repositories / api）
[[tool.tach.modules]]
path = "app.modules.orders"
depends_on = [
  "app.modules.inventory",
  "app.db",
  "app.clients",
  "app.observability",
  "app.security",
  "app.config",
]

[[tool.tach.modules]]
path = "app.modules.inventory"
depends_on = ["app.db", "app.observability", "app.security", "app.config"]

# 带框架基础设施：严禁反向依赖 app.modules.*（按实际存在目录裁剪）
[[tool.tach.modules]]
path = "app.config"
depends_on = []

[[tool.tach.modules]]
path = "app.observability"
depends_on = ["app.config"]

[[tool.tach.modules]]
path = "app.db"
depends_on = ["app.config", "app.observability"]

[[tool.tach.modules]]
path = "app.clients"
depends_on = ["app.config", "app.observability"]

[[tool.tach.modules]]
path = "app.security"
depends_on = ["app.config", "app.observability"]

[[tool.tach.modules]]
path = "app.middlewares"
depends_on = ["app.config", "app.observability", "app.security"]

[[tool.tach.modules]]
path = "app.handlers"
depends_on = ["app.config", "app.observability"]

# 无框架公共区：utility = true，全仓可直接导入且零内部业务依赖
[[tool.tach.modules]]
path = "app.errors"
depends_on = []
utility = true

[[tool.tach.modules]]
path = "app.types"
depends_on = ["app.errors"]
utility = true

[[tool.tach.modules]]
path = "app.utils"
depends_on = []
utility = true

# 公开接口声明：interface 对依赖方开放；api.router 仅对 app.main 开放
[[tool.tach.interfaces]]
expose = ["interface(\\..*)?"]
from = ["app.modules.orders", "app.modules.inventory"]

[[tool.tach.interfaces]]
expose = ["api\\.router(\\..*)?"]
from = ["app.modules.orders", "app.modules.inventory"]
visibility = ["app.main"]
```

### 2. Ruff 与 `ty`（同在 `pyproject.toml`）

```toml
[tool.ruff]
line-length = 120

[tool.ruff.lint]
select = [
  "E",
  "W",
  "F",
  "I",
  "UP",
  "B",
  "C4",
  "SIM",
  "ASYNC",
  "FAST",
  "DTZ",
  "TC",
  "TID252",
  "T201",
  "RUF",
]

[tool.ruff.lint.pyupgrade]
keep-runtime-typing = true

[tool.ruff.lint.flake8-type-checking]
runtime-evaluated-base-classes = [
  "pydantic.BaseModel",
  "pydantic_settings.BaseSettings",
  "sqlalchemy.orm.DeclarativeBase",
]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "parents"

[tool.ruff.lint.per-file-ignores]
"app/cli/**" = ["T201"]

[tool.ty.terminal]
error-on-warning = true
```

- 不启用 Ruff `PLR0913`（避免误伤 FastAPI `Depends` 注入参数）；`runtime-evaluated-base-classes` 与 `keep-runtime-typing = true` 防止 `TC`/`UP` 规则破坏 FastAPI/Pydantic/SQLAlchemy 运行时注解。
- **存量基线冻结**：既有项目或未上线分批重整时，用 `uv run tach sync` 收敛初始依赖图并在 `docs/CODING_STANDARDS.md` 登记待清理豁免（Ruff 用 `per-file-ignores` 豁免存量文件）。

## 三、`tests/unit/test_architecture.py`（第三方框架与模块内单向边界）

`tach check` 校验内部模块边界；以下 AST 单测同时兼容包目录（如 `services/`、`models/`）与单文件形态，每条断言附带具体修复指令：

```python
import ast
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2] / "app"
WEB_PKGS = {"fastapi", "starlette"}
ORM_PKGS = {"sqlalchemy", "alembic"}
BANNED_LEGACY_PKGS = {"sqlmodel", "jose", "passlib"}

BUSINESS_ROLES = {"service", "services", "rule", "rules", "schema", "schemas", "errors"}
PURE_ROLES = {"rule", "rules", "schema", "schemas", "errors"}
ENTRY_ROLES = {"api"}
PERSISTENCE_SEGMENTS = {"repo", "repos", "repository", "repositories", "model", "models"}


def _collect_imports(py_file: Path) -> set[str]:
    pkg = (APP_ROOT.name, *py_file.relative_to(APP_ROOT).parent.parts)
    tree = ast.parse(py_file.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                found.update((a.name, a.name.split(".")[0]))
        elif isinstance(node, ast.ImportFrom):
            base = ".".join(pkg[: max(0, len(pkg) - node.level + 1)]) if node.level else ""
            mod = f"{base}.{node.module}".strip(".") if node.module else base
            if mod:
                found.update((mod, mod.split(".")[0]))
            for a in node.names:
                full = f"{mod}.{a.name}".strip(".")
                found.update((full, full.split(".")[0]))
    return found


def test_python_layer_and_framework_boundaries() -> None:
    py_files = list(APP_ROOT.rglob("*.py"))
    assert py_files, f"未找到源码目录或无 Python 文件: {APP_ROOT}"
    prefix = f"{APP_ROOT.name}."
    for py_file in py_files:
        parts = py_file.relative_to(APP_ROOT).parts
        top = parts[0].removesuffix(".py")
        imports = _collect_imports(py_file)

        legacy = imports & BANNED_LEGACY_PKGS
        assert not legacy, (
            f"{py_file} 禁止使用已禁用库 {legacy}；请改用 SQLAlchemy + Pydantic、PyJWT 与 pwdlib。"
        )
        if top in {"errors", "types", "utils"}:
            bad = imports & (WEB_PKGS | ORM_PKGS)
            assert not bad, (
                f"{py_file} 禁止导入 Web/ORM 框架 {bad}；"
                "请保持无框架纯净，带框架代码移入 app/middlewares、app/handlers 或 app/db。"
            )
        if len(parts) >= 3 and parts[0] == "modules":
            role = parts[2].removesuffix(".py")
            if role in BUSINESS_ROLES | PERSISTENCE_SEGMENTS:
                banned = WEB_PKGS | (ORM_PKGS if role in PURE_ROLES else set())
                bad = imports & banned
                assert not bad, (
                    f"{py_file} 禁止依赖框架 {bad}；"
                    "请将 HTTP 解析留在 api/，将 DB 访问留在 services/、repositories/ 或 models/。"
                )
            if role == "interface":
                bad = {
                    m
                    for m in imports
                    if m in (WEB_PKGS | ORM_PKGS)
                    or (
                        m.startswith(prefix)
                        and any(s in PERSISTENCE_SEGMENTS for s in m.split("."))
                    )
                }
                assert not bad, (
                    f"{py_file} 公开门面禁止依赖 Web/ORM 或导出持久层模型 {bad}；"
                    "请仅暴露不可变 DTO、事件与 services/ 门面函数。"
                )
            if role in ENTRY_ROLES:
                bad = {
                    m
                    for m in imports
                    if m in ORM_PKGS
                    or (
                        m.startswith(prefix)
                        and any(s in PERSISTENCE_SEGMENTS for s in m.split("."))
                    )
                }
                assert not bad, (
                    f"{py_file} 禁止绕过 services/ 直触持久层 {bad}；"
                    "请调用同模块 services/ 或目标模块 interface.py。"
                )
```
