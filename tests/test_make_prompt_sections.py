# tests/test_make_prompt_sections.py
"""Tests for tools/make_prompt.py (CONTRACTS.md section "tools/make_prompt.py"):
cutting CONTRACTS.md into its introduction and sections, and picking sections by name.
"""

from pathlib import Path

import pytest

from tests.make_prompt_helpers import (  # repo is a fixture
    CLOCK, CONTENT, CONTRACTS, HEADINGS, INTRO, MAIN, MODELS, SEP, repo, run_error, run_ok,
    write,
)


@pytest.mark.parametrize(
    ("name", "section"),
    [
        ("content.py", CONTENT),  # ends at its ---, past ----, " ---", " ## " and "##x"
        ("__main__.py", MAIN),  # no ---, so it ends at the next heading
        ("clock.py", CLOCK),  # runs to the end of the file, trailing blank lines trimmed
    ],
)
def test_a_section_ends_at_its_dashes_the_next_heading_or_the_end(
    repo: Path, name: str, section: str
) -> None:
    assert run_ok(repo, "-s", name, "-n", "END").endswith(f"{SEP}{section}{SEP}END\n")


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
        ("indented", HEADINGS),  # " ## indented" and "##tight" are not headings
        ("c", ["content.py: loading data", "clock.py: dates"]),
    ],
)
def test_no_match_or_several_is_an_error_listing_headings(
    repo: Path, capsys: pytest.CaptureFixture[str], name: str, listed: list[str]
) -> None:
    first, *rest = run_error(repo, capsys, "-s", name).splitlines()
    assert f'"{name}"' in first
    assert [line.strip() for line in rest] == listed


def test_fixed_parts_come_first_then_sections_as_given_each_once(repo: Path) -> None:
    names = ["clock", "__main__.py", "content", "CLOCK.PY", "models.py"]
    text = run_ok(repo, *[arg for name in names for arg in ("-s", name)])
    bodies = ["BRIEF-BODY", "ARCH-BODY", "Labels.", "MODELS-BODY", "HELPERS-BODY",
              "CLOCK-BODY", "MAIN-BODY", "CONTENT-BODY"]
    assert [text.count(body) for body in bodies] == [1] * len(bodies)
    positions = [text.index(body) for body in bodies]
    assert positions == sorted(positions)


def test_the_introduction_comes_between_the_architecture_and_models(repo: Path) -> None:
    text = run_ok(repo)
    assert f"ARCH-BODY{SEP}{INTRO}{SEP}{MODELS}{SEP}" in text
    assert text.count("Intro.") == 1


@pytest.mark.parametrize("before", ["", "\n", "---\n\n", "\n\n---\n\n  \n"])
def test_no_introduction_is_left_out(repo: Path, before: str) -> None:
    write(repo, "docs/CONTRACTS.md", before + CONTRACTS[CONTRACTS.index(MODELS):])
    text = run_ok(repo)
    assert f"ARCH-BODY{SEP}{MODELS}{SEP}" in text
    assert "Intro." not in text and "Labels." not in text
