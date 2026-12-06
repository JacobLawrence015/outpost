# tests/test_make_prompt_files.py
"""Tests for tools/make_prompt.py (CONTRACTS.md section "tools/make_prompt.py"):
the -f files, their patterns, and the fences they are shown in.
"""

from pathlib import Path

import pytest

from tests.make_prompt_helpers import file_headings, repo, run_ok, write  # repo: a fixture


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


def test_a_backslash_path_is_shown_with_slashes(repo: Path) -> None:
    assert file_headings(run_ok(repo, "-f", "outpost\\content.py")) == ["outpost/content.py"]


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
        ("## not a section\n---\n", "```\n## not a section\n---\n```"),
    ],
)
def test_a_file_is_whole_in_a_fence_longer_than_its_backticks(
    repo: Path, content: str, block: str
) -> None:
    write(repo, "notes/sample.md", content)
    text = run_ok(repo, "-f", "notes/sample.md")
    assert text.endswith(f"\n\n---\n\n### File: notes/sample.md\n\n{block}\n")
