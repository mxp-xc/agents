# Python 机械架构护栏

所有配置统一收拢在 `pyproject.toml`，无需额外根配置文件。

## 一、安装与 `pyproject.toml` 配置

```bash
uv add --group dev tach pytest ruff ty
```

### 1. `[tool.tach]` 模块边界与接口隔离

通过 `pyproject.toml` 中的 `[tool.tach]` 锁死业务模块公开接口（`interface`）、路由挂载权限（`router` 仅 `app.main` 可导）、无环依赖与跨模块表模型隔离（库项目将 `source_roots` 换为 `["src"]`）：

```toml
[tool.tach]
source_roots = ["."]
forbid_circular_dependencies = true

# 启动装配与多入口：仅挂载 router 或调用 modules/*/interface（按需增删 worker / cli）
[[tool.tach.modules]]
path = "app.main"
depends_on = ["app.modules.orders", "app.modules.inventory", "app.config", "app.logging", "app.middlewares", "app.handlers", "app.db"]

[[tool.tach.modules]]
path = "app.worker"
depends_on = ["app.modules.orders", "app.modules.inventory", "app.config", "app.logging", "app.db"]

# 业务模块：跨模块仅可导入对方 interface（自动阻断跨模块直引 models / repository / router）
[[tool.tach.modules]]
path = "app.modules.orders"
depends_on = ["app.modules.inventory", "app.db", "app.logging", "app.middlewares", "app.config"]

[[tool.tach.modules]]
path = "app.modules.inventory"
depends_on = ["app.db", "app.logging", "app.middlewares", "app.config"]

# 根包带框架基础设施：严禁反向依赖 app.modules.*（按实际存在目录裁剪）
[[tool.tach.modules]]
path = "app.config"
depends_on = []
[[tool.tach.modules]]
path = "app.logging"
depends_on = ["app.config"]
[[tool.tach.modules]]
path = "app.middlewares"
depends_on = ["app.logging", "app.config"]
[[tool.tach.modules]]
path = "app.handlers"
depends_on = ["app.logging", "app.config"]
[[tool.tach.modules]]
path = "app.db"
depends_on = ["app.config"]

# 无框架公共目录：标记 utility = true，全仓可直接导入且自身零内部业务依赖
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

# 公开接口声明：interface 对所有依赖方开放；router 仅对 app.main 开放
[[tool.tach.interfaces]]
expose = ["interface(\\..*)?"]
from = ["app.modules.orders", "app.modules.inventory"]

[[tool.tach.interfaces]]
expose = ["router(\\..*)?"]
from = ["app.modules.orders", "app.modules.inventory"]
visibility = ["app.main"]
```

- **DDD 核心域适配**：保留 `app.modules.<ctx>` 承接 `interface.py`（依赖本域 `application`），追加 `app.modules.<ctx>.{interfaces,application,domain,infrastructure}` 四个 `[[tool.tach.modules]]`（`domain` `depends_on = []`，`application` 仅依赖本域 `domain` 与下游模块门面），并将 `visibility = ["app.main"]` 的接口扩展为 `expose = ["router(\\..*)?", "interfaces(\\..*)?"]`。

### 2. `tests/unit/test_architecture.py`（第三方框架禁令与模块内单向检查）

`tach check` 校验内部模块边界；用以下 AST 单测守住第三方 Web/ORM 框架禁令与模块内单向依赖（兼容相对导入、`import a.b`、包目录与单文件形态，库项目调整 `APP_ROOT` 指向 `src/<pkg>`）：

```python
import ast
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2] / "app"
WEB_PKGS = {"fastapi", "starlette"}
ORM_PKGS = {"sqlalchemy", "alembic"}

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
        if top in {"errors", "types", "utils"}:
            bad = imports & (WEB_PKGS | ORM_PKGS)
            assert not bad, f"{py_file} 禁止导入 Web/ORM 框架 {bad}，请保持无框架纯净。"
        if len(parts) >= 3 and parts[0] == "modules":
            role = parts[2].removesuffix(".py")
            if role in {"service", "domain", "application"}:
                banned = WEB_PKGS | (ORM_PKGS if role in {"domain", "application"} else set())
                bad = imports & banned
                assert not bad, f"{py_file} 禁止依赖框架 {bad}，请保持分层纯净。"
            if role in {"router", "interfaces"}:
                bad = {
                    m for m in imports
                    if m in ORM_PKGS
                    or (
                        m.startswith(prefix)
                        and any(s in m.split(".") for s in ("repository", "models", "infrastructure"))
                    )
                }
                assert not bad, f"{py_file} 禁止绕过 service/application 直调持久层 {bad}。"
```

### 3. Alembic 自动格式化与存量基线（同在 `pyproject.toml`）

```toml
# 含关系型 DB 时：挂接 alembic revision 自动格式化钩子
[[tool.alembic.post_write_hooks]]
name = "ruff_format"
type = "module"
module = "ruff"
options = "format REVISION_SCRIPT_FILENAME"

[[tool.alembic.post_write_hooks]]
name = "ruff_check"
type = "module"
module = "ruff"
options = "check --fix REVISION_SCRIPT_FILENAME"
```

- 不启用 Ruff `PLR0913`（避免误伤 FastAPI `Depends` 注入参数）。
- **存量基线冻结**：既有项目或未上线分批重整时，用 `uv run tach sync` 收敛初始依赖图并在 `docs/CODING_STANDARDS.md` 记录待清理豁免（Ruff 用 `per-file-ignores` 豁免历史文件）。

## 二、验证命令与 `red-green` 探针

```bash
uv run tach check && uv run ruff check && uv run ruff format --check && uv run ty check && uv run pytest
```

含关系型数据库的项目，指向本地或测试库执行迁移分叉与漂移门禁（无可用库时跳过并在规范中注明由 CI 补跑）：

```bash
uv run alembic upgrade head && uv run alembic check
```

**`red-green` 探针**：在 `app/modules/orders/service.py` 临时插入跨模块内部导入（如 `from app.modules.inventory.models import Stock`）-> 运行 `uv run tach check` 确认报红 -> 撤销并复跑全绿；再临时插入 `import fastapi` 运行 `uv run pytest tests/unit/test_architecture.py` 确认报红并打印修复提示 -> 撤销并复跑全绿。
