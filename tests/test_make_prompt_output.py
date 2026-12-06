# tests/test_make_prompt_output.py
"""Tests for tools/make_prompt.py (CONTRACTS.md section "tools/make_prompt.py"):
the whole of prompt.md, the note, the encoding, and what the tool prints.
"""

from pathlib import Path

import pytest

from tests.make_prompt_helpers import (  # repo is a fixture
    CONTENT, HELPERS, INTRO, MODELS, SEP, repo, run_ok, write,
)


def test_writes_every_part_in_order(repo: Path) -> None:
    text = run_ok(repo, "-s", "content.py", "-f", "outpost/content.py", "-n", "Build content.py.")
    assert text == SEP.join([
        "# Brief\nBRIEF-BODY",
        "# Architecture\nARCH-BODY",
        INTRO,
        MODELS,
        HELPERS,
        CONTENT,
        '### File: outpost/content.py\n\n```\nprint("content")\n```',
        "Build content.py.",
    ]) + "\n"


def test_the_note_is_optional_and_comes_last(repo: Path) -> None:
    write(repo, "note.txt", "\nBuild clock.py.\n\n")
    for blank in ([], ["-n", "   "]):
        text = run_ok(repo, "-f", "outpost/content.py", *blank)
        assert text.endswith('print("content")\n```\n')
    for note in (["-n", "  Build clock.py. "], ["--note-file", "note.txt"]):
        text = run_ok(repo, "-f", "outpost/content.py", *note)
        assert text.endswith('print("content")\n```\n\n---\n\nBuild clock.py.\n')


def test_output_is_utf8_with_lf_endings_and_no_bom(repo: Path) -> None:
    write(repo, "docs/PROJECT_BRIEF.md", "﻿# Brief\nCafé → ok\n")
    write(repo, "notes/bom.md", "﻿line\n")
    run_ok(repo, "-f", "notes/bom.md", "-n", "one\r\ntwo\rthree")
    data = (repo / "prompt.md").read_bytes()
    assert b"\r" not in data
    assert data.startswith("# Brief\nCafé → ok\n".encode("utf-8"))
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
    text = run_ok(repo, "-s", "clock", "-f", "outpost/content.py", "-n", "Go.")
    assert text.count("\n") == 44
    assert capsys.readouterr().out == (
        "Included:\n"
        "  docs/PROJECT_BRIEF.md\n"
        "  docs/ARCHITECTURE.md\n"
        "  docs/CONTRACTS.md (introduction)\n"
        "  section: models.py: shared types\n"
        "  section: tests/helpers.py: shared test builders\n"
        "  section: clock.py: dates\n"
        "  file: outpost/content.py\n"
        "  note\n"
        f"Wrote {repo.resolve() / 'prompt.md'}: 44 lines\n"
    )
