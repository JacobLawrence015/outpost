# tests/test_main_start.py
"""Tests for outpost/__main__.py: starting a new game and loading a save.

Implements the starting and loading tests of the "__main__.py" section of
CONTRACTS.md, including its "(session 17)" block: yes/no at the load prompt,
and fitting a loaded save to the data. tests/test_main_loop.py has the command
loop. Both play whole games with tests/main_helpers.py, which explains how.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from outpost import setup
from outpost.__main__ import (  # importing it must not start a game
    COLONIST_NAMES, DATA_DIR, GAME_OVER_TEXT, LOAD_PROMPT, SAVE_PATH, SAVED_TEXT, main
)
from outpost.content import load_content
from outpost.models import ContentError, ResourceDef, SaveFileError, World
from outpost.persistence import load_world, save_world
from tests.helpers import make_colonist, make_world
from tests.main_helpers import PROMPT, Game, make_game, shown

# Not in the game fixture's data. Its start amount isn't 0, so a 0 on screen can
# only come from fitting a loaded save to the data.
WATER = ResourceDef(id="water", name="Water", start_amount=20)


def saved_game() -> World:
    """A world easy to tell apart from a new game: day 5, seed 7, Ben dead."""
    ava = make_colonist(id="c1", name="Ava", health=80, hunger=40, mood=55)
    ben = make_colonist(id="c2", name="Ben", health=0, alive=False)
    return make_world(seed=7, day=5, resources={"food": 12}, colonists=[ava, ben])


@pytest.fixture
def game(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> Game:
    """A game whose data folder holds resources.json (food, 30). No save file yet."""
    return make_game(monkeypatch, capsys, tmp_path)


# --- Tests -----------------------------------------------------------------------


def test_constants_match_the_contract() -> None:
    assert DATA_DIR == Path("data")
    assert SAVE_PATH == Path("savegame.json")
    assert COLONIST_NAMES == ("Ava", "Ben", "Cleo")
    assert LOAD_PROMPT == "Load saved game? (y/n) "
    assert SAVED_TEXT == "Game saved."
    assert GAME_OVER_TEXT == "Everyone has died. Game over."


def test_the_data_the_tests_write_loads_as_the_content_they_draw_with(
    game: Game,
) -> None:
    assert load_content(game.data_dir) == game.content
    game = game.with_resource(WATER)
    assert load_content(game.data_dir) == game.content


def test_new_game_then_quit_shows_day_1_and_no_load_prompt(game: Game) -> None:
    code, out = game.play("quit")

    assert code == 0
    assert out == shown(game.screen(game.new_game())) + PROMPT
    assert not game.save_path.exists()  # quitting doesn't save


@pytest.mark.parametrize("answer", ["y", "Y", "  y  ", "yes", "YES", " Yes "])
def test_answering_y_or_yes_resumes_the_save(game: Game, answer: str) -> None:
    save_world(saved_game(), game.save_path)

    code, out = game.play(answer, "quit")

    assert code == 0
    assert out == LOAD_PROMPT + shown(game.screen(saved_game())) + PROMPT


@pytest.mark.parametrize("answer", ["n", "no", "", "x", "yes please"])
def test_any_other_answer_starts_a_new_game(game: Game, answer: str) -> None:
    save_world(saved_game(), game.save_path)

    code, out = game.play(answer, "quit")

    assert code == 0
    assert out == LOAD_PROMPT + shown(game.screen(game.new_game())) + PROMPT
    assert load_world(game.save_path) == saved_game()  # the old save is untouched


def test_a_save_missing_a_resource_loads_with_it_at_0(game: Game) -> None:
    game = game.with_resource(WATER)
    save_world(saved_game(), game.save_path)  # food only
    fitted = replace(saved_game(), resources={"food": 12, "water": 0})

    code, out = game.play("y", "save", "quit")

    assert code == 0
    assert out == (
        LOAD_PROMPT + shown(game.screen(fitted)) + PROMPT + shown(SAVED_TEXT) + PROMPT
    )
    assert load_world(game.save_path) == fitted  # the fitted world is the one played


def test_a_save_with_an_unknown_resource_returns_1_and_shows_the_message(
    game: Game,
) -> None:
    saved = replace(saved_game(), resources={"food": 12, "water": 5})
    save_world(saved, game.save_path)
    with pytest.raises(SaveFileError) as error:
        setup.fit_world(saved, game.content)

    code, out = game.play("y")

    assert code == 1
    assert out == LOAD_PROMPT + shown(str(error.value))
    assert load_world(game.save_path) == saved  # left for the player to deal with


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

    # ui.ask answers "quit": a no at the load prompt, then quit at the "> " prompt
    assert code == 0
    first = LOAD_PROMPT if has_save else ""
    assert out == first + shown(game.screen(game.new_game())) + PROMPT
    assert game.save_path.exists() == has_save


def test_no_arguments_mean_the_working_folder_and_a_random_seed(game: Game) -> None:
    game.monkeypatch.chdir(game.data_dir.parent)  # holds data/, as DATA_DIR expects
    game.type_lines("save", "quit")

    assert main() == 0

    saved = load_world(game.data_dir.parent / SAVE_PATH)
    assert 0 <= saved.seed < 2**31
    assert saved == game.new_game(saved.seed)
