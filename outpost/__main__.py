# outpost/__main__.py
"""Composition root: wires the modules together and runs the game loop.

Implements the "__main__.py" section of CONTRACTS.md, including its
"(session 17)" block. Holds no game rules: content loads the data, setup
builds a new game's world or fits a loaded one to the data, engine runs each
day, persistence saves and loads, and ui does all the printing and reading.
This file only decides what happens in what order.

Run the game with `python -m outpost` from the repo root.
"""

import random
import sys
from pathlib import Path

from outpost import engine, setup, ui
from outpost.content import load_content
from outpost.models import Content, Order, OutpostError, SaveFileError, World
from outpost.persistence import load_world, save_world

DATA_DIR = Path("data")
SAVE_PATH = Path("savegame.json")
COLONIST_NAMES = ("Ava", "Ben", "Cleo")
LOAD_PROMPT = "Load saved game? (y/n) "
SAVED_TEXT = "Game saved."
GAME_OVER_TEXT = "Everyone has died. Game over."

_SEED_LIMIT = 2**31  # a random seed is a whole number from 0 to 2**31 - 1


def main(
    *, data_dir: Path = DATA_DIR, save_path: Path = SAVE_PATH, seed: int | None = None
) -> int:
    """Run one game. Return 0 for a normal finish, 1 after an OutpostError.

    `seed` is used only for a new game, and None picks a random one. A loaded
    game keeps the seed stored in its save. Other exceptions are not caught.
    """
    try:
        content = load_content(data_dir)
        world = _first_world(content, save_path, seed)
        _play(world, content, save_path)
    except OutpostError as error:
        ui.show(str(error))
        return 1
    return 0


def _first_world(content: Content, save_path: Path, seed: int | None) -> World:
    """Load the save if there is one and the player says yes; else start a new game.

    A loaded world is fitted to the data at once, so a SaveFileError from
    fit_world ends the run just like one from load_world.
    """
    if save_path.exists() and ui.parse_yes_no(ui.ask(LOAD_PROMPT)):
        return setup.fit_world(load_world(save_path), content)
    if seed is None:
        seed = random.randrange(_SEED_LIMIT)
    return setup.new_world(content, seed, COLONIST_NAMES)


def _play(world: World, content: Content, save_path: Path) -> None:
    """Draw the screen and take commands until the player quits or everyone is dead."""
    log: tuple[str, ...] = ()  # no log lines after a start or a load
    while True:
        ui.show(ui.render(world, content, log))
        if engine.is_game_over(world):
            ui.show(GAME_OVER_TEXT)
            return
        order = _ask_until_the_day_ends(world, save_path)
        if order is None:
            return
        result = engine.run_day(world, content, (order,))
        world, log = result.world, result.log


def _ask_until_the_day_ends(world: World, save_path: Path) -> Order | None:
    """Ask for commands until one ends the day, and return it; None means quit.

    Saving and unknown commands are dealt with here and don't redraw the screen.
    """
    while True:
        match ui.parse_command(ui.ask(ui.PROMPT)):
            case Order(kind="end_day") as order:
                return order
            case Order(kind="save"):
                _save(world, save_path)
            case Order(kind="quit"):
                return None
            case _:  # None (unknown command), or an order kind v1 doesn't use
                ui.show(ui.HELP_TEXT)


def _save(world: World, save_path: Path) -> None:
    """Save the world and say so, or show why the save failed; either way, play on.

    Only a SaveFileError is caught. A ValueError means the world breaks the
    game's rules, which is a bug in our own code, so it is left to end the run.
    """
    try:
        save_world(world, save_path)
    except SaveFileError as error:
        ui.show(str(error))
    else:
        ui.show(SAVED_TEXT)


if __name__ == "__main__":
    sys.exit(main())
