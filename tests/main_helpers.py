# tests/main_helpers.py
"""Shared code for the __main__ tests: whole games played with scripted input.

Used by tests/test_main_start.py and tests/test_main_loop.py, which between
them implement the tests in the "__main__.py" section of CONTRACTS.md. A Game
runs main() on a temporary folder holding a hand-written resources.json,
replaces input() with monkeypatch and reads the output with capsys, so a test
can compare all the output with the exact transcript expected. Screens come
from the real setup, engine and ui.render, so these tests check the wiring only.

Not a test file: pytest only collects files named test_*.py.
"""

import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

import outpost.__main__ as main_module  # the module itself, to wrap its save_world
from outpost import engine, persistence, setup, ui
from outpost.models import Content, DayResult, Order, ResourceDef, SaveFileError, World
from tests.helpers import make_content

END_DAY = (Order(kind="end_day"),)  # what main passes to engine.run_day
PROMPT = ui.PROMPT  # ui.ask prints it with no newline; typed answers aren't echoed


def shown(*texts: str) -> str:
    """What ui.show prints for each text in turn: the text, then a newline."""
    return "".join(f"{text}\n" for text in texts)


@dataclass(frozen=True)
class Game:
    """Runs main() on a temporary folder, with scripted input and captured output.

    `content` is what main loads from `data_dir`; screens are drawn with it.
    """

    monkeypatch: pytest.MonkeyPatch
    capsys: pytest.CaptureFixture[str]
    data_dir: Path
    save_path: Path
    content: Content

    # --- The data, and what main should build and show from it ----------------

    def with_resource(self, resource: ResourceDef) -> "Game":
        """Add `resource` to resources.json; return the game with matching content.

        The file is rewritten in place, so use the returned game from then on.
        """
        resources = {**self.content.resources, resource.id: resource}
        content = replace(self.content, resources=resources)
        _write_resources_json(self.data_dir, content)
        return replace(self, content=content)

    def new_game(self, seed: int = 1) -> World:
        """The first world of a new game, as main should build it."""
        return setup.new_world(self.content, seed, main_module.COLONIST_NAMES)

    def screen(self, world: World, log: Sequence[str] = ()) -> str:
        """The screen for this world and log, as ui.render draws it."""
        return ui.render(world, self.content, log)

    # --- Playing ----------------------------------------------------------------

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
        code = main_module.main(
            data_dir=self.data_dir, save_path=self.save_path, seed=1
        )
        return code, self.capsys.readouterr().out

    def after_each_day(self, edit: Callable[[DayResult], DayResult]) -> list[DayResult]:
        """Pass each real day's result through `edit`. Return the results main got."""
        real_run_day = engine.run_day
        days: list[DayResult] = []

        def run_day(
            world: World, content: Content, orders: Sequence[Order]
        ) -> DayResult:
            # main passes the parsed order as a 1-tuple
            assert orders == END_DAY, f"main passed {orders!r} to engine.run_day"
            days.append(edit(real_run_day(world, content, orders)))
            return days[-1]

        self.monkeypatch.setattr(engine, "run_day", run_day)
        return days

    def record_save_errors(self) -> list[SaveFileError]:
        """Record each SaveFileError the real save_world raises while main runs.

        A failed save's message may include an error from the operating system
        naming a temporary file with a random name, so a test can't predict it
        by saving again itself. It compares the output with the recorded one.
        main imports save_world by name, so the wrapper replaces main's copy.
        """
        errors: list[SaveFileError] = []

        def save_world(world: World, path: Path) -> None:
            try:
                persistence.save_world(world, path)
            except SaveFileError as error:
                errors.append(error)
                raise

        self.monkeypatch.setattr(main_module, "save_world", save_world)
        return errors


def make_game(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> Game:
    """A game whose data folder holds resources.json (food, 30) only. No save file yet.

    Each test file's `game` fixture returns one.
    """
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    content = make_content()  # one resource: food, start amount 30
    _write_resources_json(data_dir, content)
    return Game(
        monkeypatch=monkeypatch,
        capsys=capsys,
        data_dir=data_dir,
        save_path=tmp_path / "savegame.json",
        content=content,
    )


def _write_resources_json(data_dir: Path, content: Content) -> None:
    """Write data_dir/resources.json listing content's resources, in order."""
    entries = [
        {"id": r.id, "name": r.name, "start_amount": r.start_amount}
        for r in content.resources.values()
    ]
    text = json.dumps(entries) + "\n"
    (data_dir / "resources.json").write_text(text, encoding="utf-8")
