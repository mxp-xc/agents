"""仓库统一格式化命令。

编排 ruff（Python）、tombi（TOML）、oxfmt（Markdown / YAML / JSON 及内嵌 TS/JS/JSON/YAML）
以及 Markdown 内嵌 python/toml 代码块格式化，提供 `agentctl fmt [--check]` 统一入口。
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Annotated

import typer

IGNORED_DIRS = frozenset({".git", ".venv", "__pycache__", "generated", "node_modules", "temp"})
FENCE_OPEN_RE = re.compile(r"^(?P<indent>[ \t]*)(?P<fence>`{3,}|~{3,})(?P<info>.*)$")


class FormatError(Exception):
    """格式化工具缺失或执行异常。"""


def _resolve_python_tool(name: str) -> str:
    sibling = Path(sys.executable).resolve().parent / name
    if sibling.is_file():
        return str(sibling)
    found = shutil.which(name)
    if found:
        return found
    raise FormatError(f"未找到 {name}，请先执行 `uv sync` 安装开发依赖。")


def _resolve_oxfmt_cmd() -> list[str]:
    if found := shutil.which("oxfmt"):
        return [found]
    if bunx := shutil.which("bunx"):
        return [bunx, "oxfmt"]
    raise FormatError("未找到 oxfmt 或 bunx，请先安装 bun 或 oxfmt。")


def _iter_repo_files(root: Path, suffix: str) -> list[Path]:
    matched: list[Path] = []
    for path in root.rglob(f"*{suffix}"):
        rel_parts = path.relative_to(root).parts
        if any(part in IGNORED_DIRS for part in rel_parts[:-1]):
            continue
        if path.is_file():
            matched.append(path)
    return sorted(matched)


def _run_stdin_formatter(cmd: list[str], source: str, cwd: Path) -> str | None:
    """将代码片段经 stdin 交给外部格式化器；语法不完整（伪代码）时返回 None 保留原文。"""
    proc = subprocess.run(cmd, input=source, cwd=cwd, text=True, capture_output=True)
    if proc.returncode != 0:
        return None
    return proc.stdout


def format_markdown_code_blocks(
    text: str,
    *,
    root: Path,
    ruff_bin: str,
    tombi_bin: str,
) -> str:
    """格式化 Markdown 中顶层 python/py 与 toml 围栏代码块，保留嵌套围栏与伪代码原样。"""
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    idx = 0
    total = len(lines)

    while idx < total:
        line = lines[idx]
        match = FENCE_OPEN_RE.match(line.rstrip("\r\n"))
        if not match:
            out.append(line)
            idx += 1
            continue

        indent = match.group("indent")
        fence = match.group("fence")
        info = match.group("info").strip()
        lang = info.split()[0].lower() if info else ""
        close_re = re.compile(rf"^[ \t]*{re.escape(fence[0])}{{{len(fence)},}}[ \t]*$")

        block_lines: list[str] = []
        close_line: str | None = None
        scan = idx + 1
        while scan < total:
            candidate = lines[scan]
            if close_re.match(candidate.rstrip("\r\n")):
                close_line = candidate
                break
            block_lines.append(candidate)
            scan += 1

        if close_line is None:
            out.extend(lines[idx:])
            break

        out.append(line)
        if lang in {"python", "py", "toml"} and block_lines:
            stripped = [
                bl[len(indent) :] if indent and bl.startswith(indent) else bl for bl in block_lines
            ]
            raw_code = "".join(stripped)
            cmd = (
                [ruff_bin, "format", "--stdin-filename", "snippet.py", "-"]
                if lang in {"python", "py"}
                else [tombi_bin, "format", "--stdin-filename", "pyproject.toml", "-"]
            )
            formatted = _run_stdin_formatter(cmd, raw_code, cwd=root)
            if formatted is not None:
                if formatted and not formatted.endswith("\n"):
                    formatted += "\n"
                formatted_lines = [
                    f"{indent}{fl}" if indent and fl.strip() else fl
                    for fl in formatted.splitlines(keepends=True)
                ]
                out.extend(formatted_lines)
            else:
                out.extend(block_lines)
        else:
            out.extend(block_lines)

        out.append(close_line)
        idx = scan + 1

    return "".join(out)


def _format_markdown_blocks_in_repo(
    root: Path,
    *,
    check: bool,
    ruff_bin: str,
    tombi_bin: str,
) -> list[Path]:
    changed: list[Path] = []
    for md_path in _iter_repo_files(root, ".md"):
        original = md_path.read_text(encoding="utf-8")
        updated = format_markdown_code_blocks(
            original,
            root=root,
            ruff_bin=ruff_bin,
            tombi_bin=tombi_bin,
        )
        if updated != original:
            changed.append(md_path)
            if not check:
                md_path.write_text(updated, encoding="utf-8")
    return changed


def _run_tool(cmd: list[str], *, cwd: Path, label: str) -> int:
    proc = subprocess.run(cmd, cwd=cwd)
    if proc.returncode != 0:
        typer.echo(f"{label} 发现格式问题或执行失败（exit={proc.returncode}）。", err=True)
    return proc.returncode


def run_fmt(
    *,
    root: Path,
    check: bool = False,
    skip_oxfmt: bool = False,
) -> int:
    """按固定顺序执行全仓格式化或格式校验，返回退出码（0 为通过，1 为存在未格式化项）。"""
    ruff_bin = _resolve_python_tool("ruff")
    tombi_bin = _resolve_python_tool("tombi")
    oxfmt_cmd = None if skip_oxfmt else _resolve_oxfmt_cmd()

    failed = False

    py_files = _iter_repo_files(root, ".py")
    if py_files:
        ruff_args = [ruff_bin, "format"]
        if check:
            ruff_args.append("--check")
        ruff_args.extend(str(p.relative_to(root)) for p in py_files)
        if _run_tool(ruff_args, cwd=root, label="ruff format") != 0:
            failed = True

    toml_files = _iter_repo_files(root, ".toml")
    if toml_files:
        tombi_args = [tombi_bin, "format"]
        if check:
            tombi_args.append("--check")
        tombi_args.extend(str(p.relative_to(root)) for p in toml_files)
        if _run_tool(tombi_args, cwd=root, label="tombi format") != 0:
            failed = True

    changed_md = _format_markdown_blocks_in_repo(
        root,
        check=check,
        ruff_bin=ruff_bin,
        tombi_bin=tombi_bin,
    )
    if changed_md:
        rel_list = ", ".join(str(p.relative_to(root)) for p in changed_md)
        if check:
            typer.echo(f"Markdown 内嵌 python/toml 代码块未格式化: {rel_list}", err=True)
            failed = True
        else:
            typer.echo(f"已格式化 Markdown 内嵌 python/toml 代码块（{len(changed_md)} 个文件）")

    if oxfmt_cmd is not None:
        oxfmt_args = [*oxfmt_cmd, "--check" if check else "--write", "."]
        if _run_tool(oxfmt_args, cwd=root, label="oxfmt") != 0:
            failed = True

    return 1 if failed else 0


def fmt_command(
    check: Annotated[bool, typer.Option("--check", help="仅检查格式，不写入文件。")] = False,
    root: Annotated[
        Path | None,
        typer.Option("--root", help="指定待格式化仓库根目录，默认为当前工作目录。"),
    ] = None,
) -> None:
    """格式化仓库内的 Python、TOML、Markdown、YAML、JSON 及文档内嵌代码块。"""
    target_root = (root or Path.cwd()).resolve()
    try:
        code = run_fmt(root=target_root, check=check)
    except FormatError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=2) from exc
    if code != 0:
        raise typer.Exit(code=code)
