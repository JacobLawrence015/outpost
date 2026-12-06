# tests/test_ui_yes_no.py
"""Tests for ui.parse_yes_no.

Covers the parse_yes_no part of the "(session 16)" block in the "ui.py"
section of CONTRACTS.md. The rest of ui is tested in tests/test_ui_commands.py
and tests/test_ui_render*.py.
"""

import io
import sys

import pytest

from outpost.ui import PROMPT, ask, parse_yes_no


@pytest.mark.parametrize("text", ["y", "yes"])
def test_parse_yes_no_accepts_y_and_yes(text: str) -> None:
    assert parse_yes_no(text) is True


@pytest.mark.parametrize("text", ["Y", "YES", "Yes", "yES", "yEs", "yeS"])
def test_parse_yes_no_ignores_case(text: str) -> None:
    assert parse_yes_no(text) is True


@pytest.mark.parametrize(
    "text", [" y", "y ", "  yes  ", "\tY", "yes\n", "Yes\r\n", " \t YES \n"]
)
def test_parse_yes_no_ignores_surrounding_whitespace(text: str) -> None:
    assert parse_yes_no(text) is True


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("   ", id="spaces"),
        pytest.param("\t\n", id="tab newline"),
        "n",
        "no",
        "N",
        "NO",
        # pieces of "yes", which a substring check would let through
        "e",
        "s",
        "ye",
        "es",
        # more than "y" or "yes"
        "yy",
        "yess",
        "yes!",
        "y.",
        "y es",
        "yes please",
        "yeah",
        "yep",
        # other ways of agreeing that aren't on the list
        "ok",
        "sure",
        "true",
        "1",
        # what ask() returns once input is closed
        "quit",
    ],
)
def test_parse_yes_no_gives_false_for_anything_else(text: str) -> None:
    assert parse_yes_no(text) is False


def test_parse_yes_no_prints_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    parse_yes_no("yes")
    parse_yes_no("no")

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_a_yes_typed_with_spaces_counts_as_yes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # ask() keeps the spaces; parse_yes_no is the one that ignores them.
    monkeypatch.setattr(sys, "stdin", io.StringIO(" Yes \n"))

    assert parse_yes_no(ask(PROMPT)) is True


def test_closed_input_counts_as_no(monkeypatch: pytest.MonkeyPatch) -> None:
    # Once input is closed, ask() returns "quit", and that isn't a yes.
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))

    assert parse_yes_no(ask(PROMPT)) is False
