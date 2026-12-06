# tests/test_main.py
"""Tests for outpost/__main__.py: whole games played with scripted input.

Implements the "Tests (scripted input)" list in the "__main__.py" section of
CONTRACTS.md. Each test runs main() on a temporary folder holding a hand-written
resources.json (food, 30), replaces input() with monkeypatch, and compares all
the output (read with capsys) with the exact transcript expected. Screens come
from the real engine and ui.render, so these tests check the wiring only.
"""

import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from outpost import engine, ui
from outpost import setup
from outpost.__main__ import (  # importing it must not start a game
    COLONIST_NAMES, DATA_DIR, GAME_OVER_TEXT, LOAD_PROMPT, SAVE_PATH, SAVED_TEXT, main
)
from outpost.content import load_content
from outpost.models import Content, ContentError, DayResult, Order, SaveFileError, World
from outpost.persistence import load_world, save_world
from tests.helpers import make_colonist, make_content, make_world

RESOURCES_JSON = '[{"id": "food", "name": "Food", "start_amount": 30}]\n'
CONTENT = make_content()  # equal to what load_content reads from RESOURCES_JSON
END_DAY = (Order("end_day"),)
PROMPT = ui.PROMPT  # ui.ask prints it with no newline; typed answers aren't echoed


# --- What the game should print ------------------------------------------------


def shown(*texts: str) -> str:
    """What ui.show prints for each text in turn: the text, then a newline."""
    return "".join(f"{text}\n" for text in texts)


def screen(world: World, log: Sequence[str] = ()) -> str:
    """The screen for this world and log, as ui.render draws it."""
    return ui.render(world, CONTENT, log)


def new_game(seed: int = 1) -> World:
    """The first world of a new game, as main should build it."""
    return setup.new_world(CONTENT, seed, COLONIST_NAMES)


def saved_game() -> World:
    """A world easy to tell apart from a new game: day 5, seed 7, Ben dead."""
    ava = make_colonist(id="c1", name="Ava", health=80, hunger=40, mood=55)
    ben = make_colonist(id="c2", name="Ben", health=0, alive=False)
    return make_world(seed=7, day=5, resources={"food": 12}, colonists=[ava, ben])


# --- Changes to a day's result, made before main sees it -----------------------


def add_test_line(result: DayResult) -> DayResult:
    """Add a log line naming the new day, so every day has a log line to show."""
    line = f"Test line: now day {result.world.date.day}."
    return replace(result, log=(*result.log, line))


def everyone_dies(result: DayResult) -> DayResult:
    """Kill every colonist at the end of the day."""
    dead = tuple(replace(c, health=0, alive=False) for c in result.world.colonists)
    return replace(result, world=replace(result.world, colonists=dead))


# --- Playing a game --------------------------------------------------------------


@dataclass(frozen=True)
class Game:
    """Runs main() on a temporary folder, with scripted input and captured output."""

    monkeypatch: pytest.MonkeyPatch
    capsys: pytest.CaptureFixture[str]
    data_dir: Path
    save_path: Path

    def type_lines(self, *lines: str) -> None:
        """Make input() give these lines in turn, then raise EOFError (closed input).

        Like the real input() it prints its prompt and doesn't echo the answer, so
        a game that asks once too often shows an extra prompt in its output.
        """
        remaining = list(lines)

        def fake_input(prompt: object = "") -> str:
            sys.stdout.write(str(prompt))
            if not remaining:
                raise EOFError
            return remaining.pop(0)

        self.monkeypatch.setattr("builtins.input", fake_input)

    def play(self, *lines: str) -> tuple[int, str]:
        """Run main() with seed 1 and these lines typed. Return exit code and output."""
        self.type_lines(*lines)
        code = main(data_dir=self.data_dir, save_path=self.save_path, seed=1)
        return code, self.capsys.readouterr().out

    def after_each_day(self, edit: Callable[[DayResult], DayResult]) -> list[DayResult]:
        """Pass each real day's result through `edit`. Return the results main got."""
        real_run_day = engine.run_day
        days: list[DayResult] = []

        def run_day(
            world: World, content: Content, orders: Sequence[Order]
        ) -> DayResult:
            assert orders == END_DAY  # main passes the parsed order as a 1-tuple
            days.append(edit(real_run_day(world, content, orders)))
            return days[-1]

        self.monkeypatch.setattr(engine, "run_day", run_day)
        return days


@pytest.fixture
def game(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> Game:
    """A game whose data folder holds resources.json (food, 30). No save file yet."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "resources.json").write_text(RESOURCES_JSON, encoding="utf-8")
    return Game(monkeypatch, capsys, data_dir, tmp_path / "savegame.json")


# --- Tests -----------------------------------------------------------------------


def test_constants_match_the_contract() -> None:
    assert DATA_DIR == Path("data")
    assert SAVE_PATH == Path("savegame.json")
    assert COLONIST_NAMES == ("Ava", "Ben", "Cleo")
    assert LOAD_PROMPT == "Load saved game? (y/n) "
    assert SAVED_TEXT == "Game saved."
    assert GAME_OVER_TEXT == "Everyone has died. Game over."


def test_new_game_then_quit_shows_day_1_and_no_load_prompt(game: Game) -> None:
    code, out = game.play("quit")

    assert code == 0
    assert out == shown(screen(new_game())) + PROMPT
    assert not game.save_path.exists()  # quitting doesn't save


def test_end_day_then_quit_shows_day_2_with_that_days_log(game: Game) -> None:
    days = game.after_each_day(add_test_line)

    code, out = game.play("", "quit")  # Enter ends the day

    [day] = days
    assert code == 0
    assert day.world.date.day == 2
    assert out == (
        shown(screen(new_game())) + PROMPT + shown(screen(day.world, day.log)) + PROMPT
    )


def test_each_screen_shows_only_the_log_of_the_day_just_run(game: Game) -> None:
    days = game.after_each_day(add_test_line)

    code, out = game.play("", "", "quit")

    first, second = days
    assert code == 0
    assert (first.world.date.day, second.world.date.day) == (2, 3)
    assert out == (
        shown(screen(new_game())) + PROMPT
        + shown(screen(first.world, first.log)) + PROMPT
        + shown(screen(second.world, second.log)) + PROMPT
    )


def test_save_then_quit_writes_the_current_world(game: Game) -> None:
    code, out = game.play("", "save", "quit")

    day_2 = engine.run_day(new_game(), CONTENT, END_DAY)
    assert code == 0
    assert out == (
        shown(screen(new_game())) + PROMPT
        + shown(screen(day_2.world, day_2.log)) + PROMPT
        + shown(SAVED_TEXT) + PROMPT  # saving doesn't draw the screen again
    )
    assert load_world(game.save_path) == day_2.world
    assert load_world(game.save_path).seed == 1


@pytest.mark.parametrize("answer", ["y", "Y", "  y  ", " Y"])
def test_answering_y_resumes_the_save(game: Game, answer: str) -> None:
    save_world(saved_game(), game.save_path)

    code, out = game.play(answer, "quit")

    assert code == 0
    assert out == LOAD_PROMPT + shown(screen(saved_game())) + PROMPT


@pytest.mark.parametrize("answer", ["n", "", "yes", "x"])
def test_any_other_answer_starts_a_new_game(game: Game, answer: str) -> None:
    save_world(saved_game(), game.save_path)

    code, out = game.play(answer, "quit")

    assert code == 0
    assert out == LOAD_PROMPT + shown(screen(new_game())) + PROMPT
    assert load_world(game.save_path) == saved_game()  # the old save is untouched


def test_unknown_command_shows_help_and_the_game_carries_on(game: Game) -> None:
    code, out = game.play("dance", "", "quit")

    day_2 = engine.run_day(new_game(), CONTENT, END_DAY)
    assert code == 0
    assert out == (
        shown(screen(new_game())) + PROMPT
        + shown(ui.HELP_TEXT) + PROMPT  # no screen in between
        + shown(screen(day_2.world, day_2.log)) + PROMPT
    )


def test_loaded_world_with_everyone_dead_ends_without_asking(game: Game) -> None:
    dead = make_world(day=9, colonists=[make_colonist(health=0, alive=False)])
    save_world(dead, game.save_path)

    code, out = game.play("y")

    assert code == 0
    assert out == LOAD_PROMPT + shown(screen(dead), GAME_OVER_TEXT)


def test_everyone_dying_in_a_day_shows_that_day_then_game_over(game: Game) -> None:
    days = game.after_each_day(everyone_dies)

    code, out = game.play("")

    [day] = days
    assert code == 0
    assert out == (
        shown(screen(new_game())) + PROMPT
        + shown(screen(day.world, day.log), GAME_OVER_TEXT)  # and no prompt after
    )


def test_corrupt_save_answered_y_returns_1_and_shows_the_message(game: Game) -> None:
    game.save_path.write_text("{not json", encoding="utf-8")
    with pytest.raises(SaveFileError) as error:
        load_world(game.save_path)

    code, out = game.play("y")

    assert code == 1
    assert out == LOAD_PROMPT + shown(str(error.value))
    assert game.save_path.read_text(encoding="utf-8") == "{not json"  # left alone


def test_missing_data_folder_returns_1_and_shows_the_message(game: Game) -> None:
    game = replace(game, data_dir=game.data_dir.with_name("missing"))
    with pytest.raises(ContentError) as error:
        load_content(game.data_dir)
    save_world(saved_game(), game.save_path)  # content loads before the save is offered

    code, out = game.play()

    assert code == 1
    assert out == shown(str(error.value))


@pytest.mark.parametrize("has_save", [False, True], ids=["no save", "save present"])
def test_closed_input_exits_with_code_0(game: Game, has_save: bool) -> None:
    if has_save:
        save_world(saved_game(), game.save_path)

    code, out = game.play()  # nothing typed: input is closed from the start

    # ui.ask answers "quit": "not y" at the load prompt, then quit at the "> " prompt
    assert code == 0
    assert out == (LOAD_PROMPT if has_save else "") + shown(screen(new_game())) + PROMPT
    assert game.save_path.exists() == has_save


def test_no_arguments_mean_the_working_folder_and_a_random_seed(game: Game) -> None:
    game.monkeypatch.chdir(game.data_dir.parent)  # holds data/, as DATA_DIR expects
    game.type_lines("save", "quit")

    assert main() == 0

    saved = load_world(game.data_dir.parent / SAVE_PATH)
    assert 0 <= saved.seed < 2**31
    assert saved == new_game(saved.seed)