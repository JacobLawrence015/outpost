# tests/test_persistence_load_world.py
"""Tests for persistence.load_world: the fields inside "world" and their rules.

Covers the loading half of the "persistence.py" section of CONTRACTS.md from
the "world" object down: what a correct file gives back, extra fields being
ignored, values at their limits, every missing or wrongly typed field, the
rules the game depends on (day 1 or more, amounts 0 or more, colonist values
0 to 100, alive true or false, unique ids) and how messages name the place.

Each test writes its file by hand, so these tests don't depend on save_world.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from outpost.models import Building, SaveFileError, World
from outpost.persistence import load_world
from tests.helpers import make_colonist, make_world

C2 = 'colonist 2 (id "c2")'  # how messages name the second colonist below
B2 = 'building 2 (id "b2")'  # and the second building
NOT_WHOLE = [("7", '"7"'), (7.0, "7.0"), (True, "true"), (None, "null")]
DELETE = object()  # tells changed() to remove the key


def colonist_data(
    id_: str, name: str, health: int, hunger: int, mood: int, alive: bool
) -> dict[str, Any]:
    """One colonist as it is written in a save file."""
    return {
        "id": id_,
        "name": name,
        "health": health,
        "hunger": hunger,
        "mood": mood,
        "alive": alive,
    }


def valid_data() -> dict[str, Any]:
    """A correct save file as JSON values. Returns a new copy each time."""
    return {
        "format_version": 1,
        "world": {
            "seed": 7,
            "date": {"day": 3},
            "resources": {"food": 30, "water": 12},
            "colonists": [
                colonist_data("c1", "Ava", 100, 0, 70, True),
                colonist_data("c2", "Ben", 80, 25, 55, True),
                colonist_data("c3", "Cleo", 0, 90, 10, False),
            ],
            "buildings": [
                {"id": "b1", "type_id": "shelter"},
                {"id": "b2", "type_id": "greenhouse"},
            ],
        },
    }


def valid_world() -> World:
    """The World that valid_data() holds."""
    return make_world(
        seed=7,
        day=3,
        resources={"food": 30, "water": 12},
        colonists=[
            make_colonist("c1", "Ava", 100, 0, 70, True),
            make_colonist("c2", "Ben", 80, 25, 55, True),
            make_colonist("c3", "Cleo", 0, 90, 10, False),
        ],
        buildings=[Building("b1", "shelter"), Building("b2", "greenhouse")],
    )


def changed(place: str, value: object) -> dict[str, Any]:
    """valid_data() with one value inside "world" set, or removed by DELETE.

    place is a dotted path such as "colonists.1.health". List positions count
    from 0 here, so "colonists.1" is the file's colonist 2.
    """
    data = valid_data()
    *parents, last = place.split(".")
    container: Any = data["world"]
    for key in parents:
        container = container[int(key) if isinstance(container, list) else key]
    final: Any = int(last) if isinstance(container, list) else last
    if value is DELETE:
        del container[final]
    else:
        container[final] = value
    return data


def write_json(tmp_path: Path, data: object) -> Path:
    """Write data as JSON to tmp_path/savegame.json and return the path."""
    path = tmp_path / "savegame.json"
    path.write_bytes(json.dumps(data, indent=2).encode("utf-8"))
    return path


def problem(tmp_path: Path, data: object) -> str:
    """Write data, load it (which must fail) and return the message after the
    file's path, checking on the way that the message starts with the path."""
    path = write_json(tmp_path, data)
    with pytest.raises(SaveFileError) as info:
        load_world(path)
    message = str(info.value)
    assert message.startswith(f"{path}: ")
    return message[len(f"{path}: ") :]


# --- Files that load ----------------------------------------------------------


def test_correct_file_loads(tmp_path: Path) -> None:
    assert load_world(write_json(tmp_path, valid_data())) == valid_world()


def test_colonists_and_buildings_are_tuples_and_resources_keep_file_order(
    tmp_path: Path,
) -> None:
    data = changed("resources", {"water": 1, "metal": 2, "food": 3})
    world = load_world(write_json(tmp_path, data))
    assert type(world.colonists) is tuple
    assert type(world.buildings) is tuple
    assert list(world.resources) == ["water", "metal", "food"]


def test_extra_fields_are_ignored(tmp_path: Path) -> None:
    data = valid_data()
    data["saved_by"] = "Outpost 0.1"
    data["world"]["weather"] = "dust storm"
    data["world"]["date"]["season"] = "spring"
    data["world"]["colonists"][1]["job"] = "cook"
    data["world"]["buildings"][1]["level"] = 2
    assert load_world(write_json(tmp_path, data)) == valid_world()


@pytest.mark.parametrize("value", [0, 100])
def test_colonist_values_at_the_limits_are_allowed(tmp_path: Path, value: int) -> None:
    data = valid_data()
    data["world"]["colonists"][1].update(health=value, hunger=value, mood=value)
    colonist = load_world(write_json(tmp_path, data)).colonists[1]
    assert (colonist.health, colonist.hunger, colonist.mood) == (value, value, value)


def test_day_1_and_amount_0_are_allowed(tmp_path: Path) -> None:
    data = changed("date.day", 1)
    data["world"]["resources"]["water"] = 0
    world = load_world(write_json(tmp_path, data))
    assert world.date.day == 1
    assert world.resources == {"food": 30, "water": 0}


# --- Missing and wrongly typed fields -----------------------------------------


@pytest.mark.parametrize(
    "place, where",
    [
        ("seed", "world"),
        ("date", "world"),
        ("date.day", "date"),
        ("resources", "world"),
        ("colonists", "world"),
        ("colonists.1.id", "colonist 2"),
        ("colonists.1.name", C2),
        ("colonists.1.health", C2),
        ("colonists.1.hunger", C2),
        ("colonists.1.mood", C2),
        ("colonists.1.alive", C2),
        ("buildings", "world"),
        ("buildings.1.id", "building 2"),
        ("buildings.1.type_id", B2),
    ],
)
def test_missing_field(tmp_path: Path, place: str, where: str) -> None:
    key = place.split(".")[-1]
    assert problem(tmp_path, changed(place, DELETE)) == f'{where}: missing "{key}"'


@pytest.mark.parametrize(
    "place, value, expected",
    [
        ("date", 3, 'world: "date" must be an object {...}, got 3'),
        ("resources", [], 'world: "resources" must be an object {...}, got []'),
        ("colonists", {}, 'world: "colonists" must be a list [...], got {}'),
        ("buildings", "b1", 'world: "buildings" must be a list [...], got "b1"'),
        ("colonists.1", "c2", 'colonist 2: must be an object {...}, got "c2"'),
        ("buildings.1", ["b2"], 'building 2: must be an object {...}, got ["b2"]'),
        ("colonists.1.id", 2, 'colonist 2: "id" must be a string, got 2'),
        ("colonists.1.name", None, f'{C2}: "name" must be a string, got null'),
        ("buildings.1.id", None, 'building 2: "id" must be a string, got null'),
        ("buildings.1.type_id", 4, f'{B2}: "type_id" must be a string, got 4'),
    ],
)
def test_wrong_kind_of_value(
    tmp_path: Path, place: str, value: object, expected: str
) -> None:
    assert problem(tmp_path, changed(place, value)) == expected


# --- The rules on values ------------------------------------------------------


@pytest.mark.parametrize("value, shown", NOT_WHOLE)
def test_seed_must_be_a_whole_number(tmp_path: Path, value: object, shown: str) -> None:
    expected = f'world: "seed" must be a whole number, got {shown}'
    assert problem(tmp_path, changed("seed", value)) == expected


@pytest.mark.parametrize("value, shown", [(0, "0"), (-1, "-1"), *NOT_WHOLE])
def test_day_must_be_a_whole_number_1_or_more(
    tmp_path: Path, value: object, shown: str
) -> None:
    expected = f'date: "day" must be a whole number, 1 or more, got {shown}'
    assert problem(tmp_path, changed("date.day", value)) == expected


@pytest.mark.parametrize("value, shown", [(-1, "-1"), *NOT_WHOLE])
def test_resource_amount_must_be_a_whole_number_0_or_more(
    tmp_path: Path, value: object, shown: str
) -> None:
    expected = (
        'resource 2 (id "water"): '
        f"the amount must be a whole number, 0 or more, got {shown}"
    )
    assert problem(tmp_path, changed("resources.water", value)) == expected


@pytest.mark.parametrize("field", ["health", "hunger", "mood"])
@pytest.mark.parametrize("value, shown", [(-1, "-1"), (101, "101"), *NOT_WHOLE])
def test_colonist_values_must_be_whole_numbers_from_0_to_100(
    tmp_path: Path, field: str, value: object, shown: str
) -> None:
    expected = f'{C2}: "{field}" must be a whole number from 0 to 100, got {shown}'
    assert problem(tmp_path, changed(f"colonists.1.{field}", value)) == expected


@pytest.mark.parametrize(
    "value, shown", [(1, "1"), (0, "0"), ("true", '"true"'), (None, "null")]
)
def test_alive_must_be_true_or_false(tmp_path: Path, value: object, shown: str) -> None:
    expected = f'{C2}: "alive" must be true or false, got {shown}'
    assert problem(tmp_path, changed("colonists.1.alive", value)) == expected


def test_colonist_ids_must_be_unique(tmp_path: Path) -> None:
    expected = 'colonist 3 (id "c1"): duplicate id, already used by colonist 1'
    assert problem(tmp_path, changed("colonists.2.id", "c1")) == expected


def test_building_ids_must_be_unique(tmp_path: Path) -> None:
    expected = 'building 2 (id "b1"): duplicate id, already used by building 1'
    assert problem(tmp_path, changed("buildings.1.id", "b1")) == expected


# --- Messages -----------------------------------------------------------------


def test_message_matches_the_contract_example(tmp_path: Path) -> None:
    expected = (
        'colonist 2 (id "c2"): "health" must be a whole number from 0 to 100, got 150'
    )
    assert problem(tmp_path, changed("colonists.1.health", 150)) == expected


def test_long_values_are_cut_short_in_messages(tmp_path: Path) -> None:
    expected = f'world: "seed" must be a whole number, got "{"x" * 36}...'
    assert problem(tmp_path, changed("seed", "x" * 200)) == expected
