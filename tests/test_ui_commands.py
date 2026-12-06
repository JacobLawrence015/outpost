# tests/test_ui_commands.py
"""Tests for the ui prompt, help text, parse_command, show and ask.

Covers those parts of the "ui.py" section of CONTRACTS.md, including the
points decided before the ui session. render is tested in
tests/test_ui_render.py.
"""

import io
import re
import sys

import pytest

from outpost.models import Order
from outpost.ui import HELP_TEXT, PROMPT, ask, parse_command, render, show
from tests.helpers import make_content, make_world


def _type_in(monkeypatch: pytest.MonkeyPatch, typed: str) -> None:
    """Make stdin hold `typed`, as if the player typed it. "" means closed."""
    monkeypatch.setattr(sys, "stdin", io.StringIO(typed))


class _BrokenStdin:
    """A stdin that raises `error` when read, standing in for Ctrl+C and such."""

    def __init__(self, error: BaseException) -> None:
        self._error = error

    def readline(self, *args: object) -> str:
        raise self._error


ACCEPTED = [
    pytest.param("", "end_day", id="empty"),
    ("e", "end_day"),
    ("end", "end_day"),
    ("end_day", "end_day"),
    ("s", "save"),
    ("save", "save"),
    ("q", "quit"),
    ("quit", "quit"),
]


# --- PROMPT and HELP_TEXT -----------------------------------------------------


def test_prompt_is_as_agreed() -> None:
    assert PROMPT == "> "


def test_help_text_is_as_agreed() -> None:
    assert HELP_TEXT == "Commands: Enter or e = end the day, s = save, q = quit"


@pytest.mark.parametrize(
    ("short", "kind"), [("e", "end_day"), ("s", "save"), ("q", "quit")]
)
def test_help_text_mentions_each_short_command(short: str, kind: str) -> None:
    # Checked as a word on its own: a plain `short in HELP_TEXT` would pass on
    # the letters inside "Commands" and prove nothing.
    assert re.search(rf"\b{short}\b", HELP_TEXT)
    assert parse_command(short) == Order(kind=kind)


# --- parse_command ------------------------------------------------------------


@pytest.mark.parametrize(("text", "kind"), ACCEPTED)
def test_parse_command_accepts_each_listed_word(text: str, kind: str) -> None:
    assert parse_command(text) == Order(kind=kind)


@pytest.mark.parametrize(("text", "kind"), ACCEPTED)
def test_parse_command_orders_have_empty_target_and_args(text: str, kind: str) -> None:
    order = parse_command(text)

    assert order is not None
    assert order.kind == kind
    assert order.target == ""
    assert order.args == ()


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("E", "end_day"),
        ("END", "end_day"),
        ("End", "end_day"),
        ("END_DAY", "end_day"),
        ("End_Day", "end_day"),
        ("S", "save"),
        ("SAVE", "save"),
        ("sAvE", "save"),
        ("Q", "quit"),
        ("QUIT", "quit"),
        ("Quit", "quit"),
    ],
)
def test_parse_command_ignores_case(text: str, kind: str) -> None:
    assert parse_command(text) == Order(kind=kind)


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        (" e", "end_day"),
        ("end_day   ", "end_day"),
        ("  Save  ", "save"),
        ("\tq\n", "quit"),
        ("quit\r\n", "quit"),
    ],
)
def test_parse_command_ignores_surrounding_whitespace(text: str, kind: str) -> None:
    assert parse_command(text) == Order(kind=kind)


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(" ", id="one space"),
        pytest.param("     ", id="spaces"),
        pytest.param("\t \n", id="tab space newline"),
    ],
)
def test_parse_command_treats_a_blank_line_as_end_day(text: str) -> None:
    assert parse_command(text) == Order(kind="end_day")


@pytest.mark.parametrize(
    "text",
    [
        "end day",
        "endday",
        "end-day",
        "ends",
        "ee",
        "e e",
        "sav",
        "saves",
        "save game",
        "qu",
        "quit now",
        "q!",
        "x",
        "help",
        "?",
        "exit",
        "1",
    ],
)
def test_parse_command_gives_none_for_anything_else(text: str) -> None:
    assert parse_command(text) is None


# --- show ---------------------------------------------------------------------


def test_show_prints_the_text_and_a_newline(
    capsys: pytest.CaptureFixture[str],
) -> None:
    show("Day 1 (spring)")

    captured = capsys.readouterr()
    assert captured.out == "Day 1 (spring)\n"
    assert captured.err == ""


def test_show_prints_empty_text_as_a_blank_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    show("")

    assert capsys.readouterr().out == "\n"


def test_show_prints_a_whole_screen_with_one_newline_at_the_end(
    capsys: pytest.CaptureFixture[str],
) -> None:
    screen = render(make_world(), make_content(), ["Hello."])

    show(screen)

    assert capsys.readouterr().out == screen + "\n"


# --- ask ----------------------------------------------------------------------


def test_ask_prints_the_prompt_and_returns_the_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _type_in(monkeypatch, "save\n")

    assert ask("Orders? ") == "save"
    assert capsys.readouterr().out == "Orders? "


def test_ask_reads_one_line_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    _type_in(monkeypatch, "first\nsecond\n")

    assert ask(PROMPT) == "first"
    assert ask(PROMPT) == "second"


def test_ask_returns_the_line_as_typed(monkeypatch: pytest.MonkeyPatch) -> None:
    # Only the newline goes: spaces and case are parse_command's job.
    _type_in(monkeypatch, "  Save  \n")

    assert ask(PROMPT) == "  Save  "


def test_ask_returns_an_empty_line_as_empty_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _type_in(monkeypatch, "\n")

    assert ask(PROMPT) == ""


def test_ask_returns_a_last_line_that_has_no_newline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _type_in(monkeypatch, "save")

    assert ask(PROMPT) == "save"


def test_ask_returns_quit_when_input_is_closed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _type_in(monkeypatch, "")

    assert ask(PROMPT) == "quit"
    assert capsys.readouterr().out == "> "


def test_ask_returns_quit_once_the_typed_lines_run_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _type_in(monkeypatch, "e\n")

    assert ask(PROMPT) == "e"
    assert ask(PROMPT) == "quit"


def test_closed_input_becomes_a_quit_order(monkeypatch: pytest.MonkeyPatch) -> None:
    _type_in(monkeypatch, "")

    assert parse_command(ask(PROMPT)) == Order(kind="quit")


def test_ask_does_not_catch_ctrl_c(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdin", _BrokenStdin(KeyboardInterrupt()))

    with pytest.raises(KeyboardInterrupt):
        ask(PROMPT)


def test_ask_does_not_catch_other_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdin", _BrokenStdin(OSError("stdin broke")))

    with pytest.raises(OSError, match="stdin broke"):
        ask(PROMPT)