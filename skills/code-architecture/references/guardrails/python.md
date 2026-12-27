# Python 机械架构护栏

在项目目录骨架与标杆垂直切片就位后，接入以下护栏并完成 `red-green` 探针验证。

## 一、安装与 `pyproject.toml` 配置

```bash
uv add --group dev import-linter pytest ruff ty   # 类型检查器备选 pyrefly
```

按项目形态（库项目改 `root_package = "<pkg>"` 与前缀；无 DB 删 Alembic 钩子与 `"alembic"` 条目；按实际 Web/ORM 框架替换外部包名）将对应段落合并进 `pyproject.toml`：

```toml
# 可选（含 DB 时）：挂接 alembic revision 自动格式化钩子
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

# 可选（启用 docstring 校验时，必须豁免 tests 与迁移脚本，避免自动生成迁移触发 lint 报错）
[tool.ruff.lint]
extend-select = ["D100", "D101", "D102", "D103", "D104"]

[tool.ruff.lint.pydocstyle]
convention = "google"

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["D"]
"alembic/**" = ["D"]

[tool.importlinter]
root_package = "app"
include_external_packages = true

# --- 务实分层合约（单域/中小服务默认） ---
[[tool.importlinter.contracts]]
name = "Layered architecture dependency"
type = "layers"
layers = ["app.api", "app.services", "app.repositories", "app.db"]

[[tool.importlinter.contracts]]
name = "Api must not bypass services to repositories, db, or alembic"
type = "forbidden"
source_modules = ["app.api"]
forbidden_modules = ["app.repositories", "app.db", "alembic"]
allow_indirect_imports = true
# 推荐在 main.py 集中装配并注入 service/事务工厂实现零豁免；若 api/deps.py 直连 db.session，可加 ignored_imports = ["app.api.deps -> app.db.**"]（旧版 import-linter 为 ignore_imports）

[[tool.importlinter.contracts]]
name = "Services must not depend on web framework, api, or alembic"
type = "forbidden"
source_modules = ["app.services"]
forbidden_modules = ["app.api", "app.exceptions.handlers", "fastapi", "starlette", "alembic"]

[[tool.importlinter.contracts]]
name = "Repositories and db must not depend on schemas or alembic"
type = "forbidden"
source_modules = ["app.repositories", "app.db"]
forbidden_modules = ["app.schemas", "alembic"]

[[tool.importlinter.contracts]]
name = "Pure types, utils, and base errors must stay independent"
type = "forbidden"
source_modules = ["app.types", "app.utils", "app.exceptions.errors"]
forbidden_modules = [
    "app.api",
    "app.services",
    "app.repositories",
    "app.db",
    "app.core",
    "app.schemas",
    "app.exceptions.handlers",
    "fastapi",
    "pydantic",
    "sqlalchemy",
    "alembic",
]
```

**L1 模块化 DDD 合约**（采用 `app/modules/<ctx>/` 时，替换上方 4 条务实分层合约，保留公共区合约并把 `forbidden_modules` 中的业务层换成 `"app.modules"`）：

```toml
[[tool.importlinter.contracts]]
name = "DDD module internal layers"
type = "layers"
containers = ["app.modules.orders", "app.modules.inventory"]
layers = ["(interfaces)", "application", "domain"]

[[tool.importlinter.contracts]]
name = "DDD domain must not depend on infrastructure, cross-cutting, or frameworks"
type = "forbidden"
source_modules = ["app.modules.*.domain"]
forbidden_modules = [
    "app.modules.*.infrastructure",
    "app.core",
    "app.db",
    "app.schemas",
    "app.exceptions.handlers",
    "fastapi",
    "starlette",
    "pydantic",
    "sqlalchemy",
    "alembic",
]

[[tool.importlinter.contracts]]
name = "DDD application must not depend on web frameworks"
type = "forbidden"
source_modules = ["app.modules.*.application"]
forbidden_modules = ["fastapi", "starlette", "app.exceptions.handlers"]

[[tool.importlinter.contracts]]
name = "DDD infrastructure must not depend on interfaces"
type = "forbidden"
source_modules = ["app.modules.*.infrastructure"]
forbidden_modules = ["app.modules.*.interfaces"]

[[tool.importlinter.contracts]]
name = "DDD interfaces must not bypass application to infrastructure"
type = "forbidden"
source_modules = ["app.modules.*.interfaces"]
forbidden_modules = ["app.modules.*.infrastructure"]
allow_indirect_imports = true

# 为每个业务模块声明一条 protected 合约（L1 下由 alembic/env.py 直接导入各模块 infrastructure 模型；若集中经 app/db/models 导出，则将 "app.db.models" 加入 allowed_importers）
[[tool.importlinter.contracts]]
name = "Inventory internals are private to inventory and main"
type = "protected"
protected_modules = [
    "app.modules.inventory.interfaces",
    "app.modules.inventory.domain",
    "app.modules.inventory.infrastructure",
]
allowed_importers = ["app.modules.inventory", "app.main"]

[[tool.importlinter.contracts]]
name = "Business modules must be acyclic"
type = "acyclic_siblings"
ancestors = ["app.modules"]
```

**防假绿、存量基线与关键陷阱**：
- `import-linter` 要求合约中声明的内部模块均真实存在于包图内（无 `app.utils` 等尚未建的目录时先从配置裁剪，建包后同步补回）；L1 新增 `app/modules/<ctx>/` 时同步加入 `containers` 与 `protected` 合约，或在 `tests/unit/` 加一条目录集合一致性单测防漏配。
- **存量基线冻结**：既有项目或未上线分批重整时，在对应 `import-linter` 合约中逐条登记 `ignored_imports`（按已安装版本兼容旧字段 `ignore_imports`），Ruff 用 `per-file-ignores` 豁免历史遗留文件，随迁移逐批移除。
- 不强制限制函数 `max-args`（FastAPI 依赖注入与关键字参数天然较多）。
- `alembic/versions/` 不在 `app` 包内，`import-linter` 不扫描该目录；如需机检迁移脚本不导入业务服务与 ORM 模型，在 `tests/unit/` 加一条 `ast.parse` 单测。

## 二、验证命令与 `red-green` 探针

选用 `pyrefly` 时将 `ty check` 换为 `pyrefly check`：

```bash
uv run lint-imports && uv run ruff check && uv run ruff format --check && uv run ty check && uv run pytest
```

含关系型数据库的项目，指向本地或测试库执行迁移分叉与漂移门禁（无可用测试库时跳过，并在 `docs/CODING_STANDARDS.md` 注明由 CI 补跑）：

```bash
uv run alembic upgrade head && uv run alembic check
```

**`red-green` 探针**：在 `app/services/`（或 `app/modules/<ctx>/domain/`）临时插入一条 `import fastapi` 或反向导入 `app.api` -> 运行 `uv run lint-imports` 确认报红退出 -> 撤销改动并复跑确认全绿。
