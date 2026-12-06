# tests/test_end_to_end.py
"""End-to-end test: a seeded 30-day run of the real game, compared with a saved result.

Implements the "End-to-end test (tests/test_end_to_end.py)" section of CONTRACTS.md.

The run uses the real modules and the real data/ files: setup.new_world with
seed 1 and the starting crew from outpost.__main__, then engine.run_day 30
times, carrying on after game over. Every day goes into the record, and the
record must match tests/expected/end_to_end_seed1.json exactly: the same
values, of the same JSON types, in the same order. Whitespace and line endings
in the file don't count.

To create or update the file, run this test with the environment variable
OUTPOST_UPDATE_EXPECTED=1 (the commands are in HOW_TO_UPDATE below). Log every
update in docs/LOG.md with the reason. Never update it just to make a failure
go away.

Reads only data/ and the expected file. Writes only the expected file
(creating tests/expected/ if it is missing), and only in update mode.
"""

import json
import os
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from outpost import engine
from outpost import setup
from outpost.__main__ import COLONIST_NAMES
from outpost.content import load_content
from outpost.models import DayResult

SEED = 1
DAYS = 30
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
EXPECTED_FILE = Path(__file__).resolve().parent / "expected" / "end_to_end_seed1.json"
EXPECTED_NAME = "tests/expected/end_to_end_seed1.json"
UPDATE_VARIABLE = "OUTPOST_UPDATE_EXPECTED"

HOW_TO_UPDATE = f"""\
To write the file from the game as it is now, run one of these from the repo root:
  PowerShell:      $env:{UPDATE_VARIABLE} = "1"; python -m pytest tests/test_end_to_end.py; Remove-Item Env:{UPDATE_VARIABLE}
  Command Prompt:  set "{UPDATE_VARIABLE}=1" & python -m pytest tests/test_end_to_end.py & set "{UPDATE_VARIABLE}="
  macOS or Linux:  {UPDATE_VARIABLE}=1 python -m pytest tests/test_end_to_end.py
Then run python -m pytest, commit the file, and write the reason in docs/LOG.md."""

Record = list[dict[str, Any]]


# --- Running the game and recording it ----------------------------------------


def _run_thirty_days() -> Record:
    """Play the real game for 30 days from seed 1 and record every day."""
    content = load_content(DATA_DIR)
    world = setup.new_world(content, SEED, COLONIST_NAMES)
    record: Record = []
    for _ in range(DAYS):  # carries on after game over
        day_run = world.date.day
        result = engine.run_day(world, content, ())
        record.append(_day_entry(day_run, result))
        world = result.world
    return record


def _day_entry(day_run: int, result: DayResult) -> dict[str, Any]:
    """One record entry: the day that was run, then the world after that day."""
    world = result.world
    return {
        "day": day_run,
        "resources": dict(world.resources),
        "colonists": [
            {"id": c.id, "health": c.health, "hunger": c.hunger, "mood": c.mood, "alive": c.alive}
            for c in world.colonists
        ],
        "log": list(result.log),
        "game_over": engine.is_game_over(world),
    }


def _file_bytes(record: Any) -> bytes:
    """The file's contents: UTF-8 JSON, 2-space indents, LF line endings, one final newline."""
    return (json.dumps(record, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _as_saved(record: Record) -> Any:
    """The record exactly as it would read back from the expected file."""
    return json.loads(_file_bytes(record).decode("utf-8"))


def _read_expected() -> Any:
    """The expected file's data. Fails the test with a clear message if the file is damaged."""
    try:
        return json.loads(EXPECTED_FILE.read_bytes().decode("utf-8-sig"))
    except (OSError, ValueError) as error:
        problem = str(error)
    pytest.fail(  # outside the except block, so pytest doesn't show the parser's traceback
        f"{EXPECTED_NAME} could not be read as UTF-8 JSON: {problem}\n"
        "Only this test should write it. If it was damaged by accident, restore it with:\n"
        f"  git checkout -- {EXPECTED_NAME}",
        pytrace=False,
    )


# --- Finding the first difference ---------------------------------------------


def _first_difference(expected: Any, actual: Record) -> str | None:
    """Name the first day and field where actual differs from expected, or return None.

    Equal means the same values, of the same JSON types, in the same order,
    including the order of keys. So 1, 1.0 and true are all different.
    """
    if not isinstance(expected, list):
        return "the expected file does not hold a list of days"
    for index, (want, got) in enumerate(zip(expected, actual)):
        found = _field_difference(want, got, "")
        if found is not None:
            field, want_text, got_text = found
            where = field or "(the whole day)"
            return f"day {index + 1}, field {where}: expected {want_text}, got {got_text}"
    if len(expected) != len(actual):
        day = min(len(expected), len(actual)) + 1
        return f"day {day}: the expected file has {len(expected)} days, this run has {len(actual)}"
    return None


def _field_difference(want: Any, got: Any, field: str) -> tuple[str, str, str] | None:
    """(field, expected text, actual text) for the first difference within one day, or None."""
    if isinstance(want, dict) and isinstance(got, dict):
        for key in want:
            if key not in got:
                return _join(field, key), _show(want[key]), "nothing"
            found = _field_difference(want[key], got[key], _join(field, key))
            if found is not None:
                return found
        for key in got:
            if key not in want:
                return _join(field, key), "nothing", _show(got[key])
        if list(want) != list(got):
            return field, f"key order {_show(list(want))}", _show(list(got))
        return None
    if isinstance(want, list) and isinstance(got, list):
        for index, (want_item, got_item) in enumerate(zip(want, got)):
            found = _field_difference(want_item, got_item, f"{field}[{index}]")
            if found is not None:
                return found
        if len(want) > len(got):
            return f"{field}[{len(got)}]", _show(want[len(got)]), "nothing"
        if len(got) > len(want):
            return f"{field}[{len(want)}]", "nothing", _show(got[len(want)])
        return None
    if type(want) is type(got) and want == got:
        return None
    return field, _show(want), _show(got)


def _join(field: str, key: Any) -> str:
    return f"{field}.{key}" if field else str(key)


def _show(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=repr)


# --- The contract's tests -----------------------------------------------------


def test_thirty_days_match_the_expected_file() -> None:
    record = _as_saved(_run_thirty_days())
    if os.environ.get(UPDATE_VARIABLE, "").strip() == "1":
        EXPECTED_FILE.parent.mkdir(parents=True, exist_ok=True)
        EXPECTED_FILE.write_bytes(_file_bytes(record))
        warnings.warn(
            f"{UPDATE_VARIABLE}=1, so {EXPECTED_NAME} was rewritten instead of compared. "
            "Switch the variable off before the next run, and write the reason in docs/LOG.md."
        )
        return
    if not EXPECTED_FILE.is_file():
        pytest.fail(
            f"{EXPECTED_NAME} is missing, so there is nothing to compare with.\n{HOW_TO_UPDATE}",
            pytrace=False,
        )
    difference = _first_difference(_read_expected(), record)
    if difference is not None:
        pytest.fail(
            f"The 30-day run no longer matches {EXPECTED_NAME}.\n"
            f"First difference: {difference}\n"
            "If the game's behaviour changed on purpose, update the file and write the reason "
            "in docs/LOG.md. Never update it just to make this failure go away.\n"
            f"{HOW_TO_UPDATE}",
            pytrace=False,
        )


def test_running_thirty_days_twice_gives_identical_records() -> None:
    difference = _first_difference(_run_thirty_days(), _run_thirty_days())
    assert difference is None, f"two runs differ ('expected' is the first run): {difference}"


def test_record_has_exactly_thirty_entries_for_days_1_to_30() -> None:
    record = _run_thirty_days()
    assert len(record) == DAYS
    assert [entry["day"] for entry in record] == list(range(1, DAYS + 1))


# --- Checks on this file's own helpers (in memory, no files) ------------------


def test_file_bytes_are_utf8_with_two_space_indents_lf_and_one_final_newline() -> None:
    assert _file_bytes([{"log": ["Zo\u00eb ate."], "game_over": False}]) == (
        b'[\n  {\n    "log": [\n      "Zo\xc3\xab ate."\n    ],\n    "game_over": false\n  }\n]\n'
    )


def _sample_record() -> Record:
    """A small hand-made record for checking how differences are reported."""
    return [
        {
            "day": day,
            "resources": {"food": 30 - day, "water": 10},
            "colonists": [
                {"id": "c1", "health": 100, "hunger": 0, "mood": 70, "alive": True},
                {"id": "c2", "health": 90, "hunger": 10, "mood": 60, "alive": True},
            ],
            "log": [f"Day {day} passed."],
            "game_over": False,
        }
        for day in (1, 2, 3)
    ]


def test_identical_records_have_no_difference() -> None:
    assert _first_difference(_sample_record(), _sample_record()) is None


def test_an_expected_file_that_is_not_a_list_is_reported() -> None:
    message = _first_difference({"day": 1}, _sample_record())
    assert message == "the expected file does not hold a list of days"


MISMATCHES: list[tuple[str, Callable[[Record], object], str]] = [
    # (test id, what to change in the run's copy of the sample, the message expected)
    ("changed-number", lambda r: r[1]["colonists"][1].update(hunger=25),
     "day 2, field colonists[1].hunger: expected 10, got 25"),
    ("true-vs-1", lambda r: r[2]["colonists"][0].update(alive=1),
     "day 3, field colonists[0].alive: expected true, got 1"),
    ("100-vs-100.0", lambda r: r[0]["colonists"][0].update(health=100.0),
     "day 1, field colonists[0].health: expected 100, got 100.0"),
    ("missing-resource", lambda r: r[0]["resources"].pop("water"),
     "day 1, field resources.water: expected 10, got nothing"),
    ("extra-resource", lambda r: r[0]["resources"].update(ore=5),
     "day 1, field resources.ore: expected nothing, got 5"),
    ("resource-order", lambda r: r[0].update(resources={"water": 10, "food": 29}),
     'day 1, field resources: expected key order ["food", "water"], got ["water", "food"]'),
    ("earliest-day-first", lambda r: (r[2].update(game_over=True), r[1]["log"].append("Extra.")),
     'day 2, field log[1]: expected nothing, got "Extra."'),
    ("missing-log-line", lambda r: r[2]["log"].clear(),
     'day 3, field log[0]: expected "Day 3 passed.", got nothing'),
    ("missing-day", lambda r: r.pop(),
     "day 3: the expected file has 3 days, this run has 2"),
]


@pytest.mark.parametrize(
    ("change", "message"),
    [pytest.param(change, message, id=name) for name, change, message in MISMATCHES],
)
def test_a_mismatch_names_the_first_day_and_field(
    change: Callable[[Record], object], message: str
) -> None:
    changed = _sample_record()
    change(changed)
    assert _first_difference(_sample_record(), changed) == message