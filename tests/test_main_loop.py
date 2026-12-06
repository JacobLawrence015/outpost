# tests/test_main_loop.py
"""Tests for outpost/__main__.py: the command loop.

Implements the command-loop tests of the "__main__.py" section of CONTRACTS.md,
including its "(session 17)" block: a failed save shows its message and the game
carries on. tests/test_main_start.py has starting and loading. Both play whole
games with tests/main_helpers.py, which explains how.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from outpost import engine, ui
from outpost.__main__ import GAME_OVER_TEXT, LOAD_PROMPT, SAVED_TEXT
from outpost.models import DayResult
from outpost.persistence import load_world, save_world
from tests.helpers import make_colonist, make_world
from tests.main_helpers import END_DAY, PROMPT, Game, make_game, shown


# --- Changes to a day's result, made before main sees it -------------------------


def add_test_line(result: DayResult) -> DayResult:
    """Add a log line naming the new day, so every day has a log line to show."""
    line = f"Test line: now day {result.world.date.day}."
    return replace(result, log=(*result.log, line))


def everyone_dies(result: DayResult) -> DayResult:
    """Kill every colonist at the end of the day."""
    dead = tuple(replace(c, health=0, alive=False) for c in result.world.colonists)
    return replace(result, world=replace(result.world, colonists=dead))


def break_a_rule(result: DayResult) -> DayResult:
    """Make the food negative, as a bug might; save_world raises ValueError for that."""
    return replace(result, world=replace(result.world, resources={"food": -1}))


@pytest.fixture
def game(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> Game:
    """A game whose data folder holds resources.json (food, 30). No save file yet."""
    return make_game(monkeypatch, capsys, tmp_path)


# --- Tests -----------------------------------------------------------------------


def test_end_day_then_quit_shows_day_2_with_that_days_log(game: Game) -> None:
    days = game.after_each_day(add_test_line)

    code, out = game.play("", "quit")  # Enter ends the day

    [day] = days
    assert code == 0
    assert day.world.date.day == 2
    assert out == (
        shown(game.screen(game.new_game())) + PROMPT
        + shown(game.screen(day.world, day.log)) + PROMPT
    )


def test_each_screen_shows_only_the_log_of_the_day_just_run(game: Game) -> None:
    days = game.after_each_day(add_test_line)

    code, out = game.play("", "", "quit")

    first, second = days
    assert code == 0
    assert (first.world.date.day, second.world.date.day) == (2, 3)
    assert out == (
        shown(game.screen(game.new_game())) + PROMPT
        + shown(game.screen(first.world, first.log)) + PROMPT
        + shown(game.screen(second.world, second.log)) + PROMPT
    )


def test_save_then_quit_writes_the_current_world(game: Game) -> None:
    code, out = game.play("", "save", "quit")

    day_2 = engine.run_day(game.new_game(), game.content, END_DAY)
    assert code == 0
    assert out == (
        shown(game.screen(game.new_game())) + PROMPT
        + shown(game.screen(day_2.world, day_2.log)) + PROMPT
        + shown(SAVED_TEXT) + PROMPT  # saving doesn't draw the screen again
    )
    assert load_world(game.save_path) == day_2.world
    assert load_world(game.save_path).seed == 1


def test_a_failed_save_shows_the_message_and_the_game_carries_on(game: Game) -> None:
    game = replace(game, save_path=game.save_path.parent / "missing" / "savegame.json")
    errors = game.record_save_errors()

    code, out = game.play("save", "", "q")

    [error] = errors  # the real save_world failed, once
    day_2 = engine.run_day(game.new_game(), game.content, END_DAY)
    assert code == 0
    assert out == (
        shown(game.screen(game.new_game())) + PROMPT
        + shown(str(error)) + PROMPT  # no SAVED_TEXT, and no screen drawn again
        + shown(game.screen(day_2.world, day_2.log)) + PROMPT  # the game went on
    )


def test_a_value_error_from_saving_is_not_caught(game: Game) -> None:
    days = game.after_each_day(break_a_rule)

    with pytest.raises(ValueError):
        game.play("", "save")

    [day] = days
    out = game.capsys.readouterr().out
    assert out == (  # it ended at the save, with no message of main's own
        shown(game.screen(game.new_game())) + PROMPT
        + shown(game.screen(day.world, day.log)) + PROMPT
    )


def test_unknown_command_shows_help_and_the_game_carries_on(game: Game) -> None:
    code, out = game.play("dance", "", "quit")

    day_2 = engine.run_day(game.new_game(), game.content, END_DAY)
    assert code == 0
    assert out == (
        shown(game.screen(game.new_game())) + PROMPT
        + shown(ui.HELP_TEXT) + PROMPT  # no screen in between
        + shown(game.screen(day_2.world, day_2.log)) + PROMPT
    )


def test_loaded_world_with_everyone_dead_ends_without_asking(game: Game) -> None:
    dead = make_world(day=9, colonists=[make_colonist(health=0, alive=False)])
    save_world(dead, game.save_path)

    code, out = game.play("y")

    assert code == 0
    assert out == LOAD_PROMPT + shown(game.screen(dead), GAME_OVER_TEXT)


def test_everyone_dying_in_a_day_shows_that_day_then_game_over(game: Game) -> None:
    days = game.after_each_day(everyone_dies)

    code, out = game.play("")

    [day] = days
    assert code == 0
    assert out == (
        shown(game.screen(game.new_game())) + PROMPT
        + shown(game.screen(day.world, day.log), GAME_OVER_TEXT)  # and no prompt after
    )
