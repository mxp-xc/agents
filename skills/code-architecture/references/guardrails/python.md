# Python 机械架构护栏

所有配置收拢在项目根 `pyproject.toml`，无额外根配置文件。

## 一、双级验证命令与 `red-green` 探针

```bash
# 1. 秒级无容器内循环（每次改码必跑）
uv run tach check && uv run ruff check && uv run ruff format --check && uv run ty check && uv run pytest tests/unit

# 2. 全量外循环（改表、改契约与交付前必跑；无可用 DB 时显式跳过并在汇报注明）
uv run alembic upgrade head && uv run alembic check && uv run pytest tests/integration
```

**`red-green` 探针**：在 `app/modules/orders/services/` 临时插入跨模块内部导入（如 `from app.modules.inventory.models import Stock`）→ 跑 `uv run tach check` 确认报红 → 撤销并复跑全绿。

## 二、`pyproject.toml` 最小核心配置

- **`[tool.tach]` 只声明实际存在的入口（`app.main` / `app.cli` / `app.workers`）与业务模块**：基础设施目录无需逐个枚举（未声明基建包默认放行，不反向依赖 `app.modules.*` 由下方 AST 单测统一守住）；既有项目历史违规用 `uv run tach sync` 收敛基线。
- **必防硬坑**：`[tool.pytest.ini_options]` 配 `pythonpath = ["."]`、`asyncio_mode = "auto"` 与 `asyncio_default_fixture_loop_scope = "function"`；Ruff 排除 `alembic/versions` 并开 `keep-runtime-typing = true`（防 `UP` 破坏 FastAPI/Pydantic 运行时注解），不启 `TC` 与 `PLR0913`。

```toml
[tool.fastapi]
entrypoint = "app.main:app"

[tool.pytest.ini_options]
pythonpath = ["."]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"

[tool.ruff]
line-length = 120
extend-exclude = ["alembic/versions"]

[tool.ruff.lint]
select = ["E", "W", "F", "I", "UP", "B", "ASYNC", "FAST"]

[tool.ruff.lint.pyupgrade]
keep-runtime-typing = true

[tool.tach]
source_roots = ["."]
forbid_circular_dependencies = true

[[tool.tach.modules]]
path = "app.main"
depends_on = ["app.modules.orders", "app.modules.inventory"]

[[tool.tach.modules]]
path = "app.modules.orders"
depends_on = ["app.modules.inventory"]

[[tool.tach.modules]]
path = "app.modules.inventory"
depends_on = []

[[tool.tach.interfaces]]
expose = ["interface(\\..*)?"]
from = ["app.modules.orders", "app.modules.inventory"]

[[tool.tach.interfaces]]
expose = ["api\\.router(\\..*)?"]
from = ["app.modules.orders", "app.modules.inventory"]
visibility = ["app.main"]
```

## 三、`tests/unit/test_architecture.py`（核心边界）

`tach check` 守跨模块门面与无环；以下单测守住基建与 `clients/` 方向、公共区零框架、业务层禁 Web 及接入层禁碰表（`api/` 经 `app.db.session` 注入会话，仅 `interface.py` 放行 `sqlalchemy` 的 `AsyncSession` 事务传参）：

```python
import ast
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2] / "app"
WEB_PKGS = {"fastapi", "starlette"}
ORM_PKGS = {"sqlalchemy", "alembic"}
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


def test_python_architecture_boundaries() -> None:
    py_files = list(APP_ROOT.rglob("*.py"))
    assert py_files, f"未找到源码文件: {APP_ROOT}"
    prefix = f"{APP_ROOT.name}."
    for py_file in py_files:
        parts = py_file.relative_to(APP_ROOT).parts
        top = parts[0].removesuffix(".py")
        imports = _collect_imports(py_file)

        if top not in {"main", "cli", "workers", "modules"}:
            bad = {
                m for m in imports if m == f"{prefix}modules" or m.startswith(f"{prefix}modules.")
            }
            assert not bad, f"{py_file} 基础设施/公共区禁止反向依赖 app.modules: {bad}"
        if top == "clients":
            bad = (imports & WEB_PKGS) | {
                m
                for m in imports
                if m in {f"{prefix}middlewares", f"{prefix}handlers"}
                or m.startswith((f"{prefix}middlewares.", f"{prefix}handlers."))
            }
            assert not bad, f"{py_file} clients/ 禁止依赖 Web 框架或 middlewares/handlers: {bad}"
        if top in {"errors", "types", "utils"}:
            bad = imports & (WEB_PKGS | ORM_PKGS)
            assert not bad, f"{py_file} 无框架公共区禁止导入 Web/ORM: {bad}"
        if len(parts) >= 3 and parts[0] == "modules":
            role = parts[2].removesuffix(".py")
            if role != "api":
                bad = imports & WEB_PKGS
                assert not bad, f"{py_file} 非接入层禁止依赖 Web 框架 {bad}，请留在 api/。"
            if role in {"api", "interface"}:
                banned_orm = ORM_PKGS if role == "api" else {"alembic"}
                bad = (imports & banned_orm) | {
                    m
                    for m in imports
                    if m.startswith(prefix) and any(s in PERSISTENCE_SEGMENTS for s in m.split("."))
                }
                assert not bad, f"{py_file} 禁止直触或导出持久层: {bad}"
```
