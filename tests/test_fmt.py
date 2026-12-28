"""agentctl fmt 命令及 Markdown 内嵌代码块格式化测试。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from commands.fmt import _resolve_python_tool, format_markdown_code_blocks, run_fmt


class FmtTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "pyproject.toml").write_text(
            "[project]\n"
            'name = "demo"\n'
            'version = "0.1.0"\n\n'
            "[tool.ruff]\n"
            "line-length = 80\n\n"
            "[tool.tombi.format.rules]\n"
            "line-width = 80\n"
            "indent-width = 2\n",
            encoding="utf-8",
        )
        self.ruff = _resolve_python_tool("ruff")
        self.tombi = _resolve_python_tool("tombi")

    def test_formats_embedded_python_and_toml_blocks_and_preserves_nested_and_pseudocode(
        self,
    ) -> None:
        md = (
            "# Demo\n\n"
            "```toml\n"
            "[[tool.tach.modules]]\n"
            'path = "app.main"\n'
            'depends_on = ["app.wiring", "app.modules.orders", "app.modules.inventory", "app.config", "app.web", "app.db"]\n'
            "```\n\n"
            "```python\n"
            "items=['alpha','beta','gamma','delta','epsilon','zeta','eta','theta','iota','kappa']\n"
            "```\n\n"
            "```python\n"
            "# 伪代码占位符应保留原样\n"
            "def f(<invalid>):\n"
            "    ...\n"
            "```\n\n"
            "````markdown\n"
            "```python\n"
            "x=1+2\n"
            "```\n"
            "````\n"
        )
        formatted = format_markdown_code_blocks(
            md,
            root=self.root,
            ruff_bin=self.ruff,
            tombi_bin=self.tombi,
        )
        self.assertIn('depends_on = [\n  "app.wiring",\n', formatted)
        self.assertIn('items = [\n    "alpha",\n', formatted)
        self.assertIn("def f(<invalid>):\n", formatted)
        self.assertIn("````markdown\n```python\nx=1+2\n```\n````\n", formatted)
        # 幂等性验证
        self.assertEqual(
            format_markdown_code_blocks(
                formatted,
                root=self.root,
                ruff_bin=self.ruff,
                tombi_bin=self.tombi,
            ),
            formatted,
        )

    def test_run_fmt_check_and_write_on_py_toml_md(self) -> None:
        py_file = self.root / "sample.py"
        py_file.write_text("x=1+2\n", encoding="utf-8")
        md_file = self.root / "doc.md"
        md_file.write_text("```python\ny=3+4\n```\n", encoding="utf-8")

        self.assertEqual(run_fmt(root=self.root, check=True, skip_oxfmt=True), 1)
        self.assertEqual(run_fmt(root=self.root, check=False, skip_oxfmt=True), 0)
        self.assertEqual(run_fmt(root=self.root, check=True, skip_oxfmt=True), 0)
        self.assertEqual(py_file.read_text(encoding="utf-8"), "x = 1 + 2\n")
        self.assertEqual(md_file.read_text(encoding="utf-8"), "```python\ny = 3 + 4\n```\n")


if __name__ == "__main__":
    unittest.main()
