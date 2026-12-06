# tests/test_persistence_save.py
"""Tests for persistence.save_world: the file it writes and how it writes it.

Covers the saving half of the "persistence.py" section of CONTRACTS.md:
round trips, the file layout, saving over an existing file, writing through
a temporary file, failed and interrupted saves, and refusing a world that
breaks the rules. Loading bad files is tested in test_persistence_load_*.py.

Non-ASCII names are written as escape codes so this file stays plain ASCII.
"""

import dataclasses
import errno
import json
import os
from pathlib import Path

import pytest

from outpost.models import Building, Colonist, SaveFileError, World
from outpost.persistence import load_world, save_world
from tests.helpers import make_colonist, make_world

SAVE_NAME = "savegame.json"


def rich_world() -> World:
    """A world using every field: limits, a dead colonist, non-ASCII names."""
    return make_world(
        seed=-42,
        day=12,
        resources={"water": 5, "food": 0, "metal": 250},
        colonists=[
            make_colonist(id="c1", name="Zo\u00eb", health=100, hunger=0, mood=100),
            make_colonist(id="c2", name="\u0141ucja \u738b", health=1, hunger=99),
            make_colonist(id="c3", name="Ben", health=0, mood=0, alive=False),
        ],
        buildings=[Building("b1", "shelter"), Building("b2", "greenhouse")],
    )


def saved(tmp_path: Path, world: World) -> Path:
    """Save world as tmp_path/savegame.json and return the path."""
    path = tmp_path / SAVE_NAME
    save_world(world, path)
    return path


# --- Round trips --------------------------------------------------------------


@pytest.mark.parametrize(
    "world",
    [
        make_world(),
        make_world(resources={}, colonists=(), buildings=()),
        rich_world(),
        make_world(seed=2**80),
    ],
    ids=["default world", "empty world", "rich world", "huge seed"],
)
def test_round_trip_gives_back_an_equal_world(tmp_path: Path, world: World) -> None:
    assert load_world(saved(tmp_path, world)) == world


def test_loaded_world_has_tuples_and_resources_in_saved_order(tmp_path: Path) -> None:
    world = load_world(saved(tmp_path, rich_world()))
    assert type(world.colonists) is tuple
    assert type(world.buildings) is tuple
    assert list(world.resources) == ["water", "food", "metal"]


# --- The file -----------------------------------------------------------------

# Exactly what save_world writes for layout_world(): UTF-8, 2-space indents,
# the field names in order, non-ASCII as it is (not \u escapes), LF line
# endings and a final newline.
EXPECTED_FILE = """\
{
  "format_version": 1,
  "world": {
    "seed": 7,
    "date": {
      "day": 3
    },
    "resources": {
      "water": 12,
      "food": 30
    },
    "colonists": [
      {
        "id": "c1",
        "name": "Zo\u00eb",
        "health": 90,
        "hunger": 10,
        "mood": 55,
        "alive": true
      }
    ],
    "buildings": [
      {
        "id": "b1",
        "type_id": "shelter"
      }
    ]
  }
}
"""


def layout_world() -> World:
    """The world that EXPECTED_FILE shows."""
    return make_world(
        seed=7,
        day=3,
        resources={"water": 12, "food": 30},
        colonists=[make_colonist(name="Zo\u00eb", health=90, hunger=10, mood=55)],
        buildings=[Building("b1", "shelter")],
    )


def test_file_is_written_exactly_as_agreed(tmp_path: Path) -> None:
    path = saved(tmp_path, layout_world())
    assert path.read_bytes() == EXPECTED_FILE.encode("utf-8")


def test_file_holds_format_version_1(tmp_path: Path) -> None:
    data = json.loads(saved(tmp_path, make_world()).read_text(encoding="utf-8"))
    assert data["format_version"] == 1
    assert type(data["format_version"]) is int


def test_keys_are_the_dataclass_field_names(tmp_path: Path) -> None:
    path = saved(tmp_path, rich_world())
    data = json.loads(path.read_text(encoding="utf-8"))
    assert list(data) == ["format_version", "world"]
    world = data["world"]
    assert list(world) == [field.name for field in dataclasses.fields(World)]
    assert world["date"] == {"day": 12}
    for colonist in world["colonists"]:
        assert list(colonist) == [field.name for field in dataclasses.fields(Colonist)]
    for building in world["buildings"]:
        assert list(building) == [field.name for field in dataclasses.fields(Building)]


# --- Writing safely -----------------------------------------------------------


def test_saving_over_an_existing_file_replaces_it(tmp_path: Path) -> None:
    path = saved(tmp_path, rich_world())
    newer = make_world(seed=2, day=5)
    save_world(newer, path)
    assert load_world(path) == newer
    assert list(tmp_path.iterdir()) == [path]  # no temporary file left over


def test_save_writes_a_temporary_file_in_the_same_folder_then_replaces(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    moves: list[tuple[Path, Path]] = []
    real_replace = os.replace

    def recording_replace(source: str, target: Path) -> None:
        moves.append((Path(source), Path(target)))
        real_replace(source, target)

    monkeypatch.setattr(os, "replace", recording_replace)
    path = saved(tmp_path, make_world())
    assert len(moves) == 1
    temporary, target = moves[0]
    assert target == path
    assert temporary.parent == path.parent
    assert temporary != path
    assert load_world(path) == make_world()


def disk_error(*args: object) -> None:
    raise OSError(errno.EIO, "simulated disk error")


@pytest.mark.parametrize("step", ["fsync", "replace"])
def test_failed_save_keeps_the_old_save_and_leaves_no_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    path = saved(tmp_path, rich_world())
    old = path.read_bytes()
    monkeypatch.setattr(os, step, disk_error)  # fail while writing, or at the swap
    with pytest.raises(SaveFileError) as info:
        save_world(make_world(), path)
    assert str(info.value) == f"{path}: could not save the file (simulated disk error)"
    assert path.read_bytes() == old
    assert list(tmp_path.iterdir()) == [path]


def test_interrupted_save_keeps_the_old_save_and_leaves_no_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = saved(tmp_path, rich_world())
    old = path.read_bytes()

    def press_ctrl_c(fd: int) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(os, "fsync", press_ctrl_c)
    with pytest.raises(KeyboardInterrupt):
        save_world(make_world(), path)
    assert path.read_bytes() == old
    assert list(tmp_path.iterdir()) == [path]


def test_save_into_a_missing_folder_fails_and_creates_nothing(tmp_path: Path) -> None:
    path = tmp_path / "no-such-folder" / SAVE_NAME
    with pytest.raises(SaveFileError) as info:
        save_world(make_world(), path)
    assert str(info.value).startswith(f"{path}: could not save the file (")
    assert list(tmp_path.iterdir()) == []


def test_save_onto_a_folder_fails_and_leaves_no_temporary_file(tmp_path: Path) -> None:
    path = tmp_path / "taken"
    path.mkdir()
    with pytest.raises(SaveFileError) as info:
        save_world(make_world(), path)
    assert str(info.value).startswith(f"{path}: could not save the file (")
    assert list(tmp_path.iterdir()) == [path]


# --- Refusing a world that load_world would reject ----------------------------


@pytest.mark.parametrize(
    "world",
    [  # wrong on purpose, so some of these don't match the type hints
        make_world(seed=True),
        make_world(day=0),
        make_world(resources={"food": -1}),
        make_world(resources={"food": 2.5}),
        make_world(resources={1: 5}),
        make_world(colonists=[make_colonist(health=101)]),
        make_world(colonists=[make_colonist(hunger=-1)]),
        make_world(colonists=[make_colonist(mood=70.0)]),
        make_world(colonists=[make_colonist(alive=1)]),
        make_world(colonists=[make_colonist(name=None)]),
        make_world(colonists=[make_colonist(), make_colonist()]),
        make_world(buildings=[Building("b1", "shelter"), Building("b1", "farm")]),
    ],
    ids=[
        "seed True",
        "day 0",
        "negative amount",
        "fractional amount",
        "resource id not text",
        "health 101",
        "hunger -1",
        "mood 70.0",
        "alive 1",
        "name None",
        "two colonists c1",
        "two buildings b1",
    ],
)
def test_world_that_breaks_a_rule_is_refused_before_any_file_is_touched(
    tmp_path: Path, world: World
) -> None:
    path = saved(tmp_path, make_world())
    old = path.read_bytes()
    with pytest.raises(ValueError):
        save_world(world, path)
    assert path.read_bytes() == old
    assert list(tmp_path.iterdir()) == [path]


def test_refusal_says_what_is_wrong(tmp_path: Path) -> None:
    path = tmp_path / SAVE_NAME
    second = make_colonist(id="c2", name="Ben", health=101)
    with pytest.raises(ValueError) as info:
        save_world(make_world(colonists=[make_colonist(), second]), path)
    assert str(info.value) == (
        f'{path}: cannot save this world: colonist 2 (id "c2"): '
        '"health" must be a whole number from 0 to 100, got 101'
    )
    assert not path.exists()


@pytest.mark.parametrize("shown", ["[...]", "{...}"])
def test_refusal_shows_a_value_too_deep_to_quote(tmp_path: Path, shown: str) -> None:
    seed: object = None  # nested until json.dumps can't write it on this Python
    for depth in range(1, 200_001):
        seed = [seed] if shown == "[...]" else {"x": seed}
        try:
            if depth % 1000 == 0:  # every 1000 levels, see if it can be written
                json.dumps(seed)
        except RecursionError:
            break
    path = tmp_path / SAVE_NAME
    with pytest.raises(ValueError) as info:  # not a RecursionError (D28)
        save_world(make_world(seed=seed), path)
    expected = 'cannot save this world: world: "seed" must be a whole number, got '
    assert str(info.value) == f"{path}: {expected}{shown}"
