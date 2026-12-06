# tests/test_make_prompt_script.py
"""Tests for tools/make_prompt.py (CONTRACTS.md section "tools/make_prompt.py"):
the tool as a script (default root, running it) and checks on its source.
"""

import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.make_prompt_helpers import TOOL, make_prompt, repo  # repo is a fixture


def test_root_defaults_to_the_folder_above_tools(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)  # so a default of "the current folder" would fail
    root = make_prompt.build_parser().parse_args([]).root
    assert (root / "tools" / "make_prompt.py").samefile(TOOL)


def imported(path: Path) -> set[str]:
    """The top-level names of the modules a source file imports."""
    tree = ast.parse(path.read_bytes())
    names = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
             for alias in node.names}
    names |= {node.module for node in ast.walk(tree)
              if isinstance(node, ast.ImportFrom) and node.module}
    return {name.split(".")[0] for name in names}


def test_imports_only_the_standard_library_and_the_game_does_not_import_it() -> None:
    assert imported(TOOL) <= sys.stdlib_module_names
    for path in (TOOL.parents[1] / "outpost").rglob("*.py"):
        assert not imported(path) & {"tools", "make_prompt"}, path


def is_dataclass_decorator(node: ast.expr) -> bool:
    """@dataclass, @dataclass(...), @dataclasses.dataclass or @dataclasses.dataclass(...)."""
    if isinstance(node, ast.Call):
        node = node.func
    return (isinstance(node, ast.Name) and node.id == "dataclass") or (
        isinstance(node, ast.Attribute) and node.attr == "dataclass"
    )


def test_no_dataclass_is_built_by_position() -> None:
    tree = ast.parse(TOOL.read_bytes())
    dataclasses = {node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)
                   and any(is_dataclass_decorator(d) for d in node.decorator_list)}
    assert "Part" in dataclasses
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name) and node.func.id in dataclasses]
    assert calls, "expected the tool to build its dataclasses somewhere"
    by_position = [f"line {call.lineno}" for call in calls if call.args]
    assert by_position == []


def test_runs_as_a_script(repo: Path) -> None:
    def run(*args: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run(
            [sys.executable, str(TOOL), "--root", str(repo), *args],
            cwd=repo, capture_output=True, encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )

    done = run("-n", "Go.")
    assert done.returncode == 0, done.stderr
    assert (repo / "prompt.md").read_bytes().endswith(b"\n\n---\n\nGo.\n")
    failed = run("-s", "nope")
    assert failed.returncode == 1 and "error: " in failed.stderr
