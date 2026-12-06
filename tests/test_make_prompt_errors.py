# tests/test_make_prompt_errors.py
"""Tests for tools/make_prompt.py (CONTRACTS.md section "tools/make_prompt.py"):
every error says what was wrong, exits with status 1 and writes nothing.
"""

from pathlib import Path

import pytest

from tests.make_prompt_helpers import make_prompt, repo, run_error, write  # repo: a fixture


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
    assert args[1] in run_error(repo, capsys, *args)


@pytest.mark.parametrize(
    "doc", ["docs/PROJECT_BRIEF.md", "docs/ARCHITECTURE.md", "docs/CONTRACTS.md"]
)
def test_a_missing_doc_is_an_error(
    repo: Path, capsys: pytest.CaptureFixture[str], doc: str
) -> None:
    (repo / doc).unlink()
    assert doc in run_error(repo, capsys)


@pytest.mark.parametrize(
    ("locked", "args"),
    [
        ("docs/ARCHITECTURE.md", []),
        ("docs/CONTRACTS.md", []),
        ("outpost/content.py", ["-f", "outpost/content.py"]),
        ("note.txt", ["--note-file", "note.txt"]),
    ],
)
def test_an_unreadable_file_is_an_error_not_a_traceback(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
    locked: str, args: list[str]
) -> None:
    write(repo, "note.txt", "Go.\n")
    real_read_text = Path.read_text

    def read_text(path: Path, *a: object, **kw: object) -> str:
        """Path.read_text, except that one file is locked, as another program can do."""
        if path == repo.resolve() / locked:
            raise PermissionError(13, "Permission denied", str(path))
        return real_read_text(path, *a, **kw)  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "read_text", read_text)
    err = run_error(repo, capsys, *args)
    assert locked in err and "Permission denied" in err


def test_n_with_note_file_is_a_usage_error(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(repo, "note.txt", "Go.\n")
    with pytest.raises(SystemExit) as stopped:
        make_prompt.main(["--root", str(repo), "-n", "Go.", "--note-file", "note.txt"])
    assert stopped.value.code == 2
    assert "not allowed with" in capsys.readouterr().err
    assert not (repo / "prompt.md").exists()
