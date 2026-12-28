import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from cli import app


class InstructionsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "instructions" / "agents"
        self.config.mkdir(parents=True)
        (self.root / "out").mkdir()
        self.shared = self.root / "instructions" / "shared.md"
        self.shared.write_text("# 公共\n\n公共规则\n", encoding="utf-8")
        (self.config / "codex.toml").write_text(
            "[agentctl.target]\nvalue = \"out/codex.md\"\n\n[instructions]\nappend = '''\n\nCodex 专属\n\n'''\n",
            encoding="utf-8",
        )
        (self.config / "claude.toml").write_text(
            '[agentctl.target]\nvalue = "out/claude.md"\n', encoding="utf-8"
        )
        self.runner = CliRunner()

    def run_cli(self, *args):
        return self.runner.invoke(app, ["instructions", *args, "--root", str(self.root)])

    def write_magpie_defaults(self, library="magpie/library", state="state"):
        (self.root / "instructions" / "config.toml").write_text(
            f'[agentctl.magpie]\nvalue = "{library}"\ntest_value = "test-magpie"\n'
            f'[agentctl.state-dir]\nvalue = "{state}"\ntest_value = "test-state"\n',
            encoding="utf-8",
        )

    def test_append_after_shared_and_repeat(self):
        result = self.run_cli("sync", "codex")
        self.assertEqual(result.exit_code, 0, result.output)
        target = self.root / "out" / "codex.md"
        self.assertEqual(target.read_text(encoding="utf-8"), "# 公共\n\n公共规则\n\nCodex 专属\n")
        self.assertFalse((self.root / "out" / "claude.md").exists())
        before = target.stat().st_mtime_ns
        self.assertEqual(self.run_cli("sync", "codex").exit_code, 0)
        self.assertEqual(target.stat().st_mtime_ns, before)

    def test_target_without_append_gets_shared_only(self):
        self.assertEqual(self.run_cli("sync", "claude").exit_code, 0)
        self.assertEqual(
            (self.root / "out" / "claude.md").read_text(encoding="utf-8"), "# 公共\n\n公共规则\n"
        )

    def test_braces_are_plain_text(self):
        self.shared.write_text("{{ github.tools }}\n{% if x %}\n", encoding="utf-8")
        self.assertEqual(self.run_cli("sync", "claude").exit_code, 0)
        self.assertEqual(
            (self.root / "out" / "claude.md").read_text(encoding="utf-8"),
            "{{ github.tools }}\n{% if x %}\n",
        )

    def test_placeholder_tables_rejected(self):
        (self.config / "codex.toml").write_text(
            '[agentctl.target]\nvalue = "out/codex.md"\n[github.tools]\nvalue = "x"\n',
            encoding="utf-8",
        )
        result = self.run_cli("sync")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("只支持 [agentctl.*] 和 [instructions] 配置", result.output)
        self.assertEqual(list((self.root / "out").iterdir()), [])

    def test_legacy_markdown_files_rejected(self):
        (self.config / "codex.md").write_text("x", encoding="utf-8")
        result = self.run_cli("sync")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("codex.md", result.output)
        self.assertIn("[instructions].append", result.output)

    def test_instructions_section_validation_and_blank_append(self):
        (self.config / "claude.toml").write_text(
            'instructions = "x"\n[agentctl.target]\nvalue = "out/claude.md"\n',
            encoding="utf-8",
        )
        result = self.run_cli("sync", "claude")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("[instructions] 必须是表", result.output)

        (self.config / "claude.toml").write_text(
            '[agentctl.target]\nvalue = "out/claude.md"\n[instructions]\nunknown = "x"\n',
            encoding="utf-8",
        )
        result = self.run_cli("sync", "claude")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("包含未知配置: unknown", result.output)

        (self.config / "claude.toml").write_text(
            '[agentctl.target]\nvalue = "out/claude.md"\n[instructions]\nappend = 123\n',
            encoding="utf-8",
        )
        result = self.run_cli("sync", "claude")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("[instructions].append 必须是字符串", result.output)

        (self.root / "instructions" / "config.toml").write_text(
            '[instructions]\nappend = "x"\n',
            encoding="utf-8",
        )
        result = self.run_cli("sync", "codex")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("只支持 [agentctl.*] 配置", result.output)
        (self.root / "instructions" / "config.toml").unlink()

        (self.config / "claude.toml").write_text(
            '[agentctl.target]\nvalue = "out/claude.md"\n[instructions]\nappend = "  \\n  "\n',
            encoding="utf-8",
        )
        self.assertEqual(self.run_cli("sync", "claude").exit_code, 0)
        self.assertEqual(
            (self.root / "out" / "claude.md").read_text(encoding="utf-8"), "# 公共\n\n公共规则\n"
        )

    def test_generated_state_protects_manual_edits(self):
        self.assertEqual(self.run_cli("sync", "codex").exit_code, 0)
        target = self.root / "out" / "codex.md"
        target.write_text("人工修改", encoding="utf-8")
        result = self.run_cli("sync", "codex")
        self.assertEqual(result.exit_code, 2)
        self.assertEqual(target.read_text(), "人工修改")
        self.assertEqual(self.run_cli("sync", "codex", "--force").exit_code, 0)
        self.shared.write_text(self.shared.read_text() + "新规则\n", encoding="utf-8")
        self.assertEqual(self.run_cli("sync", "codex").exit_code, 0)
        self.assertIn("新规则", target.read_text())

    def test_dry_run_and_check(self):
        result = self.run_cli("sync", "--dry-run")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("+Codex 专属", result.output)
        self.assertEqual(list((self.root / "out").iterdir()), [])
        self.assertEqual(self.run_cli("check").exit_code, 1)
        self.assertEqual(self.run_cli("sync").exit_code, 0)
        self.assertEqual(self.run_cli("check").exit_code, 0)
        (self.config / "codex.toml").write_text(
            '[agentctl.target]\nvalue = "out/codex.md"\n\n[instructions]\nappend = "变更\\n"\n',
            encoding="utf-8",
        )
        self.assertEqual(self.run_cli("check").exit_code, 1)

    def test_missing_shared_and_unknown_target(self):
        self.shared.unlink()
        self.assertEqual(self.run_cli("sync").exit_code, 2)
        self.shared.write_text("x", encoding="utf-8")
        self.assertIn("未知 target", self.run_cli("sync", "unknown").output)

    def test_handwritten_file_preflight_and_force(self):
        target = self.root / "out" / "codex.md"
        target.write_text("手写", encoding="utf-8")
        result = self.run_cli("sync")
        self.assertEqual(result.exit_code, 2)
        self.assertFalse((self.root / "out" / "claude.md").exists())
        self.assertEqual(target.read_text(), "手写")
        self.assertEqual(self.run_cli("sync", "codex", "--force").exit_code, 0)
        self.assertIn("Codex 专属", target.read_text())

    def test_symlink_force_replaces_link_only(self):
        original = self.root / "source.md"
        original.write_text("原始内容", encoding="utf-8")
        target = self.root / "out" / "codex.md"
        try:
            target.symlink_to(original)
        except OSError as exc:
            self.skipTest(f"当前系统不支持创建软链接: {exc}")
        self.assertEqual(self.run_cli("sync", "codex").exit_code, 2)
        self.assertEqual(self.run_cli("sync", "codex", "--force").exit_code, 0)
        self.assertFalse(target.is_symlink())
        self.assertEqual(original.read_text(), "原始内容")

    def test_duplicate_paths_and_missing_directory(self):
        (self.config / "claude.toml").write_text(
            '[agentctl.target]\nvalue = "out/codex.md"\n', encoding="utf-8"
        )
        self.assertIn("冲突", self.run_cli("sync").output)
        (self.config / "claude.toml").write_text(
            '[agentctl.target]\nvalue = "missing/file.md"\n', encoding="utf-8"
        )
        self.assertIn("目录不存在", self.run_cli("sync").output)

    def test_write_failure_reports_partial_success(self):
        from commands import instructions

        actual = instructions.write

        def fail_second(item, force):
            if item.name == "codex":
                raise instructions.InstructionError("模拟写入失败")
            return actual(item, force)

        with patch.object(instructions, "write", side_effect=fail_second):
            result = self.run_cli("sync")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("已更新: claude", result.output)
        self.assertTrue((self.root / "out" / "claude.md").exists())
        self.assertFalse((self.root / "out" / "codex.md").exists())

    def test_existing_lock_prevents_write(self):
        lock = self.root / "out" / ".codex.md.agentctl.lock"
        lock.write_text("other process", encoding="utf-8")
        self.assertEqual(self.run_cli("sync", "codex").exit_code, 2)
        self.assertTrue(lock.exists())

    def test_test_value_uses_target_config_and_never_falls_back(self):
        test_dir = self.root / "test-output"
        test_dir.mkdir()
        config = self.config / "codex.toml"
        config.write_text(
            config.read_text().replace(
                'value = "out/codex.md"',
                'value = "out/codex.md"\ntest_value = "test-output/codex.md"',
            ),
            encoding="utf-8",
        )
        result = self.run_cli("sync", "codex", "--test")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertTrue((test_dir / "codex.md").exists())
        self.assertFalse((self.root / "out" / "codex.md").exists())
        self.assertEqual(self.run_cli("check", "codex", "--test").exit_code, 0)
        result = self.run_cli("sync", "--test")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("缺少测试路径", result.output)
        self.assertFalse((self.root / "out" / "claude.md").exists())

    def test_test_value_parent_created_only_when_writing(self):
        config = self.config / "codex.toml"
        config.write_text(
            config.read_text().replace(
                'value = "out/codex.md"',
                'value = "out/codex.md"\ntest_value = "new/nested/codex.md"',
            ),
            encoding="utf-8",
        )
        self.assertEqual(self.run_cli("sync", "codex", "--test", "--dry-run").exit_code, 0)
        self.assertFalse((self.root / "new").exists())
        result = self.run_cli("sync", "codex", "--test")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertTrue((self.root / "new" / "nested" / "codex.md").exists())

    def test_config_dir_sync_and_check(self):
        refs = self.root / "instructions" / "config" / "references"
        refs.mkdir(parents=True)
        (refs / "coding.md").write_text("# 编码规范\n", encoding="utf-8")
        (self.root / "instructions" / "config.toml").write_text(
            '[agentctl.config-dir]\nvalue = "shared/mxc"\ntest_value = "test-mxc"\n',
            encoding="utf-8",
        )
        config = self.config / "codex.toml"
        config.write_text(
            config.read_text().replace(
                'value = "out/codex.md"', 'value = "out/codex.md"\ntest_value = "test-out/codex.md"'
            ),
            encoding="utf-8",
        )
        self.assertEqual(self.run_cli("sync", "codex", "--dry-run").exit_code, 0)
        self.assertFalse((self.root / "shared").exists())
        result = self.run_cli("sync", "codex")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(
            (self.root / "shared" / "mxc" / "references" / "coding.md").read_text(encoding="utf-8"),
            "# 编码规范\n",
        )
        self.assertEqual(self.run_cli("check", "codex").exit_code, 0)
        result = self.run_cli("sync", "codex", "--test")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(
            (self.root / "test-mxc" / "references" / "coding.md").read_text(encoding="utf-8"),
            "# 编码规范\n",
        )
        self.assertEqual(self.run_cli("check", "codex", "--test").exit_code, 0)

    def test_config_dir_missing_config_or_test_value(self):
        refs = self.root / "instructions" / "config" / "references"
        refs.mkdir(parents=True)
        (refs / "coding.md").write_text("# 编码规范\n", encoding="utf-8")
        result = self.run_cli("sync", "codex")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("未配置 [agentctl.config-dir]", result.output)
        (self.root / "instructions" / "config.toml").write_text(
            '[agentctl.config-dir]\nvalue = "shared/mxc"\n', encoding="utf-8"
        )
        config = self.config / "codex.toml"
        config.write_text(
            config.read_text().replace(
                'value = "out/codex.md"', 'value = "out/codex.md"\ntest_value = "test-out/codex.md"'
            ),
            encoding="utf-8",
        )
        result = self.run_cli("sync", "codex", "--test")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("缺少测试路径", result.output)

    def test_unknown_control_key_rejected(self):
        (self.root / "instructions" / "config.toml").write_text(
            '[agentctl.unknown]\nvalue = "x"\n', encoding="utf-8"
        )
        result = self.run_cli("sync", "codex")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("未知配置: unknown", result.output)

    def test_magpie_writes_shared_and_appends_test_mode(self):
        self.write_magpie_defaults()
        result = self.run_cli("sync", "--test", "--magpie")
        self.assertEqual(result.exit_code, 0, result.output)
        library = self.root / "test-magpie"
        self.assertEqual(
            (library / "instructions.md").read_text(encoding="utf-8"), "# 公共\n\n公共规则\n"
        )
        self.assertEqual(
            (library / "instructions" / "codex.md").read_text(encoding="utf-8"), "Codex 专属\n"
        )
        self.assertFalse((library / "instructions" / "claude.md").exists())
        self.assertTrue((self.root / "test-state" / "magpie" / "instructions.md").is_file())
        self.assertFalse(any(p.name.startswith(".") for p in library.rglob("*")))
        self.assertEqual(list((self.root / "out").iterdir()), [])
        self.assertEqual(self.run_cli("check", "--test", "--magpie").exit_code, 0)

    def test_magpie_id_override_and_removed_append(self):
        self.write_magpie_defaults()
        (self.config / "codex.toml").write_text(
            '[agentctl.target]\nvalue = "out/codex.md"\n[agentctl.magpie]\nid = "codex-cli"\n\n'
            '[instructions]\nappend = "Codex 专属\\n"\n',
            encoding="utf-8",
        )
        self.assertEqual(self.run_cli("sync", "--test", "--magpie").exit_code, 0)
        append = self.root / "test-magpie" / "instructions" / "codex-cli.md"
        self.assertTrue(append.exists())
        (self.config / "codex.toml").write_text(
            '[agentctl.target]\nvalue = "out/codex.md"\n[agentctl.magpie]\nid = "codex-cli"\n',
            encoding="utf-8",
        )
        result = self.run_cli("sync", "--test", "--magpie")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("已删除", result.output)
        self.assertFalse(append.exists())

    def test_magpie_protects_edits_made_in_magpie(self):
        self.write_magpie_defaults()
        library = self.root / "test-magpie"
        (library / "instructions").mkdir(parents=True)
        (library / "instructions" / "claude.md").write_text("123\n", encoding="utf-8")
        result = self.run_cli("sync", "--test", "--magpie")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("claude.md", result.output)
        self.assertTrue((library / "instructions" / "claude.md").exists())
        result = self.run_cli("sync", "--test", "--magpie", "--force")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertFalse((library / "instructions" / "claude.md").exists())

    def test_magpie_requires_config(self):
        result = self.run_cli("sync", "--test", "--magpie")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("--magpie 需要配置 [agentctl.magpie]", result.output)

    def test_magpie_real_mode_runs_library_sync_and_warns(self):
        from commands import instructions

        library = self.root / "magpie" / "library"
        library.mkdir(parents=True)
        (library.parent / "library.json").write_text(
            json.dumps({"instructions": {"agents": ["claude"]}}), encoding="utf-8"
        )
        self.write_magpie_defaults()
        calls = []
        with (
            patch.object(instructions, "find_magpie", return_value=Path("/bin/magpie")),
            patch.object(
                instructions, "run_magpie_sync", side_effect=lambda binary: calls.append(binary)
            ),
        ):
            result = self.run_cli("sync", "--magpie")
            self.assertEqual(result.exit_code, 0, result.output)
            self.assertEqual(calls, [Path("/bin/magpie")])
            self.assertIn("未开启共享指令，不会写入: codex", result.output)
            self.assertTrue((self.root / "state" / "magpie" / "instructions.md").is_file())
            self.assertEqual(self.run_cli("sync", "--magpie").exit_code, 0)
            self.assertEqual(len(calls), 1)

    def test_magpie_real_mode_requires_library(self):
        self.write_magpie_defaults()
        result = self.run_cli("sync", "--magpie", "--dry-run")
        self.assertEqual(result.exit_code, 2)
        self.assertIn("未找到 magpie Library", result.output)


if __name__ == "__main__":
    unittest.main()
