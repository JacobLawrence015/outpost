# tests/test_make_prompt.py
"""Tests for tools/make_prompt.py (CONTRACTS.md section "tools/make_prompt.py").

Every run uses --root with a small fake repo in tmp_path, so no test writes into the
real repo. tools/ is not a package, so the tool is loaded from its path.
"""

import ast
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "make_prompt.py"


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("make_prompt", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


make_prompt = load_tool()

# The fake CONTRACTS.md: an intro, then sections closed like the real ones (blank, ---, blank).
CONTRACTS = "\n\n---\n\n".join([
    "# Contracts\nIntro.",
    "## models.py: shared types\nMODELS-BODY\n### Time",
    "## tests/helpers.py: shared test builders\nHELPERS-BODY",
    "## content.py: loading data\nCONTENT-BODY\n----\n ---\nCONTENT-END",
    "## `__main__.py`: wiring\nMAIN-BODY",
    "## clock.py: dates\nCLOCK-BODY\n\n",
])
HEADINGS = ["models.py: shared types", "tests/helpers.py: shared test builders",
            "content.py: loading data", "`__main__.py`: wiring", "clock.py: dates"]


def write(root: Path, rel: str, text: str) -> None:
    """Write UTF-8 text with CRLF line endings, as a Windows checkout has them."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A fake repo in tmp_path/repo, with tmp_path/outside.py just outside it."""
    root = tmp_path / "repo"
    write(root, "docs/PROJECT_BRIEF.md", "# Brief\nBRIEF-BODY\n")
    write(root, "docs/ARCHITECTURE.md", "# Architecture\nARCH-BODY\n")
    write(root, "docs/CONTRACTS.md", CONTRACTS)
    write(root, "outpost/__init__.py", "")
    write(root, "outpost/content.py", 'print("content")\n')
    (root / "data").mkdir()
    (root / "data" / "legacy.txt").write_bytes(b"caf\xe9\n")  # cp1252, not UTF-8
    write(tmp_path, "outside.py", "x = 1\n")
    return root


def run_ok(root: Path, *args: str) -> str:
    """Run the tool on a fake repo, check it worked, and return prompt.md as written."""
    assert make_prompt.main(["--root", str(root), *args]) == 0
    return (root / "prompt.md").read_bytes().decode("utf-8")


def file_headings(text: str) -> list[str]:
    return re.findall(r"^### File: (.*)$", text, flags=re.MULTILINE)


def test_writes_every_part_in_order(repo: Path) -> None:
    text = run_ok(repo, "-s", "content.py", "-f", "outpost/content.py", "-n", "Build content.py.")
    assert text == "\n\n---\n\n".join([
        "# Brief\nBRIEF-BODY",
        "# Architecture\nARCH-BODY",
        "## models.py: shared types\nMODELS-BODY\n### Time",
        "## tests/helpers.py: shared test builders\nHELPERS-BODY",
        "## content.py: loading data\nCONTENT-BODY\n----\n ---\nCONTENT-END",
        '### File: outpost/content.py\n\n```\nprint("content")\n```',
        "Build content.py.",
    ]) + "\n"


def test_a_section_runs_to_its_dashes_or_to_the_end_of_the_file(repo: Path) -> None:
    text = run_ok(repo, "-s", "content.py", "-s", "clock.py")
    assert text.endswith("CONTENT-END\n\n---\n\n## clock.py: dates\nCLOCK-BODY\n")
    assert "MAIN-BODY" not in text


@pytest.mark.parametrize(
    ("name", "body"),
    [
        ("cont", "CONTENT-BODY"),  # a prefix
        ("CONTENT.PY", "CONTENT-BODY"),  # any case
        ("__main__.py", "MAIN-BODY"),  # backticks in the heading are ignored
    ],
)
def test_a_name_picks_the_one_heading_it_starts(repo: Path, name: str, body: str) -> None:
    assert run_ok(repo, "-s", name).count(body) == 1


@pytest.mark.parametrize(
    ("name", "listed"),
    [
        ("nope", HEADINGS),
        ("loading", HEADINGS),  # inside a heading, but not at its start
        ("c", ["content.py: loading data", "clock.py: dates"]),
    ],
)
def test_no_match_or_several_is_an_error_listing_headings(
    repo: Path, capsys: pytest.CaptureFixture[str], name: str, listed: list[str]
) -> None:
    assert make_prompt.main(["--root", str(repo), "-s", name]) == 1
    first, *rest = capsys.readouterr().err.splitlines()
    assert first.startswith("error: ") and f'"{name}"' in first
    assert [line.strip() for line in rest] == listed
    assert not (repo / "prompt.md").exists()


def test_fixed_parts_come_first_then_sections_as_given_each_once(repo: Path) -> None:
    names = ["clock", "__main__.py", "content", "CLOCK.PY", "models.py"]
    text = run_ok(repo, *[arg for name in names for arg in ("-s", name)])
    bodies = [f"{part}-BODY" for part in
              ("BRIEF", "ARCH", "MODELS", "HELPERS", "CLOCK", "MAIN", "CONTENT")]
    assert [text.count(body) for body in bodies] == [1] * len(bodies)
    positions = [text.index(body) for body in bodies]
    assert positions == sorted(positions)


def test_patterns_expand_to_sorted_files_in_the_order_given(repo: Path) -> None:
    for name in ("test_b.py", "test_C.py", "test_a.py", "sub/test_x.py"):
        write(repo, f"tests/{name}", f"# {name}\n")
    text = run_ok(repo, "-f", "tests/*", "-f", "outpost/content.py")
    # sorted() puts capitals first, unlike a case-blind folder listing (as on Windows),
    # and the folder tests/sub is skipped.
    assert file_headings(text) == [
        "tests/test_C.py", "tests/test_a.py", "tests/test_b.py", "outpost/content.py"
    ]
    assert "### File: tests/test_a.py\n\n```\n# test_a.py\n```\n" in text


def test_a_file_named_twice_is_included_once(repo: Path) -> None:
    text = run_ok(
        repo, "-f", ".\\outpost\\content.py", "-f", "outpost/*.py", "-f", "outpost/content.py"
    )
    assert file_headings(text) == ["outpost/content.py", "outpost/__init__.py"]


@pytest.mark.parametrize(
    ("content", "block"),
    [
        ("x = 1\n", "```\nx = 1\n```"),
        ("", "```\n```"),
        ("\n  indented\n\nno newline at the end", "```\n\n  indented\n\nno newline at the end\n```"),
        ("trailing blank lines\n\n\n", "```\ntrailing blank lines\n\n\n```"),
        ("Use `x` or ``y``.\n", "```\nUse `x` or ``y``.\n```"),
        ("```python\nx = 1\n```\n", "````\n```python\nx = 1\n```\n````"),
        ("a ````` b\n", "``````\na ````` b\n``````"),
    ],
)
def test_a_file_is_whole_in_a_fence_longer_than_its_backticks(
    repo: Path, content: str, block: str
) -> None:
    write(repo, "notes/sample.md", content)
    text = run_ok(repo, "-f", "notes/sample.md")
    assert text.endswith(f"\n\n---\n\n### File: notes/sample.md\n\n{block}\n")


@pytest.mark.parametrize(
    "args",
    [
        ["-f", "outpost/missing.py"],
        ["-f", "tests/nothing_*.py"],
        ["-f", "outpost"],  # a folder, not a file
        ["-f", "../outside.py"],  # exists, but outside the root
        ["-f", "{root}/outpost/content.py"],  # absolute
        ["-f", "data/legacy.txt"],  # not UTF-8
        ["--note-file", "missing.txt"],
    ],
)
def test_a_bad_path_is_an_error_that_names_it(
    repo: Path, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    args = [arg.replace("{root}", str(repo)) for arg in args]
    write(repo, "prompt.md", "OLD\n")
    assert make_prompt.main(["--root", str(repo), *args]) == 1
    assert args[1] in capsys.readouterr().err
    assert (repo / "prompt.md").read_bytes() == b"OLD\r\n"  # left as it was


@pytest.mark.parametrize(
    "doc", ["docs/PROJECT_BRIEF.md", "docs/ARCHITECTURE.md", "docs/CONTRACTS.md"]
)
def test_a_missing_doc_is_an_error(
    repo: Path, capsys: pytest.CaptureFixture[str], doc: str
) -> None:
    (repo / doc).unlink()
    assert make_prompt.main(["--root", str(repo)]) == 1
    assert doc in capsys.readouterr().err
    assert not (repo / "prompt.md").exists()


def test_the_note_is_optional_and_comes_last(repo: Path) -> None:
    write(repo, "note.txt", "\nBuild clock.py.\n\n")
    for blank in ([], ["-n", "   "]):
        text = run_ok(repo, "-f", "outpost/content.py", *blank)
        assert text.endswith('print("content")\n```\n')
    for note in (["-n", "  Build clock.py. "], ["--note-file", "note.txt"]):
        text = run_ok(repo, "-f", "outpost/content.py", *note)
        assert text.endswith('print("content")\n```\n\n---\n\nBuild clock.py.\n')
    with pytest.raises(SystemExit):
        make_prompt.main(["--root", str(repo), "-n", "Go.", "--note-file", "note.txt"])


def test_output_is_utf8_with_lf_endings_and_no_bom(repo: Path) -> None:
    write(repo, "docs/PROJECT_BRIEF.md", "\ufeff# Brief\nCaf\u00e9 \u2192 ok\n")
    write(repo, "notes/bom.md", "\ufeffline\n")
    run_ok(repo, "-f", "notes/bom.md", "-n", "one\r\ntwo\rthree")
    data = (repo / "prompt.md").read_bytes()
    assert b"\r" not in data
    assert data.startswith("# Brief\nCaf\u00e9 \u2192 ok\n".encode("utf-8"))
    assert data.endswith(b"```\nline\n```\n\n---\n\none\ntwo\nthree\n")


def test_overwrites_prompt_md_and_changes_nothing_else(repo: Path) -> None:
    write(repo, "prompt.md", "OLD PROMPT\n" * 200)

    def snapshot() -> dict[str, bytes | None]:
        return {path.relative_to(repo).as_posix(): path.read_bytes() if path.is_file() else None
                for path in repo.rglob("*")}

    before = snapshot()
    assert "OLD PROMPT" not in run_ok(repo, "-s", "clock", "-f", "outpost/content.py", "-n", "Go.")
    after = snapshot()
    del before["prompt.md"], after["prompt.md"]
    assert after == before


def test_prints_what_it_included_and_the_line_count(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run_ok(repo, "-s", "clock", "-f", "outpost/content.py", "-n", "Go.")
    assert capsys.readouterr().out == (
        "Included:\n"
        "  docs/PROJECT_BRIEF.md\n"
        "  docs/ARCHITECTURE.md\n"
        "  section: models.py: shared types\n"
        "  section: tests/helpers.py: shared test builders\n"
        "  section: clock.py: dates\n"
        "  file: outpost/content.py\n"
        "  note\n"
        f"Wrote {repo.resolve() / 'prompt.md'}: 35 lines\n"
    )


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
