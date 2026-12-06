# tests/test_content_buildings.py
"""Tests for outpost/content.py: the entries in buildings.json (session 14).

Part of the tests for the "content.py" section of CONTRACTS.md, split by
topic. This file covers a valid buildings file; no buildings file; the values
allowed; every ContentError case inside an entry (missing or wrongly typed
field, an amount below 1, a negative start_count, a duplicate id, an unknown
resource in produces and in upkeep); and file order in buildings and in each
dict. Reading the file itself (encoding, JSON, JSON Python can't read, messages
that don't mention resources) is tested in test_content_files.py.

Each test writes its own data folder in tmp_path: a resources.json holding the
resources its buildings name, and usually a buildings.json.
"""

import json
from pathlib import Path

import pytest

from outpost.content import load_content
from outpost.models import BuildingDef, Content, ContentError, ResourceDef

FOOD = {"id": "food", "name": "Food", "start_amount": 30}
WATER = {"id": "water", "name": "Water", "start_amount": 20}
HYDROPONICS = {
    "id": "hydroponics",
    "name": "Hydroponics bay",
    "produces": {"food": 2},
    "upkeep": {},
    "start_count": 1,
}
WELL = {
    "id": "well",
    "name": "Water well",
    "produces": {"water": 3},
    "upkeep": {"food": 1},
    "start_count": 0,
}
AMOUNT_FIELDS = ["produces", "upkeep"]


# --- Helpers ------------------------------------------------------------------


def write_json(folder: Path, name: str, data: object) -> None:
    """Write data as JSON to folder/name, making the folder if needed."""
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2)
    (folder / name).write_text(text, encoding="utf-8")


def write_data(folder: Path, buildings: object, resources: object = None) -> None:
    """Write buildings as folder/buildings.json, and resources (food and water
    unless given) as folder/resources.json."""
    if resources is None:
        resources = [FOOD, WATER]
    write_json(folder, "resources.json", resources)
    write_json(folder, "buildings.json", buildings)


def error_from(folder: Path) -> str:
    """Load folder expecting a ContentError, check that the message starts
    with the path of buildings.json, and return the rest of the message.

    tmp_path folder names contain the test's name, so checks for words such
    as "list" or "name" must look at the rest, not the whole message.
    """
    with pytest.raises(ContentError) as caught:
        load_content(folder)
    message = str(caught.value)
    file_path = str(folder / "buildings.json")
    assert message.startswith(file_path), message
    return message[len(file_path) :]


# --- A valid file -------------------------------------------------------------


def test_valid_file_gives_building_types_keyed_by_id(tmp_path: Path) -> None:
    write_data(tmp_path, [HYDROPONICS, WELL])
    assert load_content(tmp_path) == Content(
        resources={
            "food": ResourceDef(id="food", name="Food", start_amount=30),
            "water": ResourceDef(id="water", name="Water", start_amount=20),
        },
        buildings={
            "hydroponics": BuildingDef(
                id="hydroponics",
                name="Hydroponics bay",
                produces={"food": 2},
                upkeep={},
                start_count=1,
            ),
            "well": BuildingDef(
                id="well",
                name="Water well",
                produces={"water": 3},
                upkeep={"food": 1},
                start_count=0,
            ),
        },
    )


def test_no_buildings_file_means_no_building_types(tmp_path: Path) -> None:
    write_json(tmp_path, "resources.json", [FOOD])
    assert load_content(tmp_path) == Content(
        resources={"food": ResourceDef(id="food", name="Food", start_amount=30)},
        buildings={},
    )


def test_empty_list_means_no_building_types(tmp_path: Path) -> None:
    write_data(tmp_path, [])
    assert load_content(tmp_path).buildings == {}


def test_file_order_is_kept_in_buildings(tmp_path: Path) -> None:
    ids = ["well", "hydroponics", "airlock", "bunks"]  # neither sorted nor reversed
    write_data(tmp_path, [{**HYDROPONICS, "id": i} for i in ids])
    buildings = load_content(tmp_path).buildings
    assert list(buildings) == ids  # == on dicts ignores order; this doesn't
    assert [b.id for b in buildings.values()] == ids


def test_file_order_is_kept_in_produces_and_upkeep(tmp_path: Path) -> None:
    ids = ["food", "water", "metal", "air"]
    resources = [{"id": i, "name": i, "start_amount": 1} for i in ids]
    # Neither sorted, nor reversed, nor in the order of resources.json:
    produces = {"water": 1, "air": 2, "food": 3}
    upkeep = {"metal": 4, "food": 5, "air": 6}
    bay = {**HYDROPONICS, "produces": produces, "upkeep": upkeep}
    write_data(tmp_path, [bay], resources)
    building = load_content(tmp_path).buildings["hydroponics"]
    assert list(building.produces.items()) == list(produces.items())
    assert list(building.upkeep.items()) == list(upkeep.items())


def test_extra_fields_are_ignored(tmp_path: Path) -> None:
    write_data(tmp_path, [{**HYDROPONICS, "note": "grows lettuce", "tags": ["farm"]}])
    assert load_content(tmp_path).buildings == {
        "hydroponics": BuildingDef(
            id="hydroponics",
            name="Hydroponics bay",
            produces={"food": 2},
            upkeep={},
            start_count=1,
        )
    }


def test_empty_dicts_zero_count_and_empty_strings_are_allowed(tmp_path: Path) -> None:
    bare = {"id": "", "name": "", "produces": {}, "upkeep": {}, "start_count": 0}
    write_data(tmp_path, [bare])
    assert load_content(tmp_path).buildings == {
        "": BuildingDef(id="", name="", produces={}, upkeep={}, start_count=0)
    }


def test_a_building_id_may_repeat_a_resource_id(tmp_path: Path) -> None:
    write_data(tmp_path, [{**HYDROPONICS, "id": "food"}])
    content = load_content(tmp_path)
    assert list(content.buildings) == ["food"]
    assert list(content.resources) == ["food", "water"]


# --- Every ContentError case inside an entry ----------------------------------


@pytest.mark.parametrize("field", ["id", "name", "produces", "upkeep", "start_count"])
def test_missing_field_raises(tmp_path: Path, field: str) -> None:
    entry = {key: value for key, value in WELL.items() if key != field}
    write_data(tmp_path, [HYDROPONICS, entry])
    rest = error_from(tmp_path)
    assert "entry 2" in rest
    assert f'missing "{field}"' in rest


@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("id", 7, id="id-number"),
        pytest.param("id", None, id="id-null"),
        pytest.param("name", 5, id="name-number"),
        pytest.param("name", ["Water", "well"], id="name-list"),
        pytest.param("produces", [["water", 3]], id="produces-list"),
        pytest.param("produces", "water", id="produces-string"),
        pytest.param("produces", None, id="produces-null"),
        pytest.param("upkeep", [], id="upkeep-empty-list"),
        pytest.param("upkeep", 1, id="upkeep-number"),
        pytest.param("start_count", "0", id="count-string"),
        pytest.param("start_count", 1.0, id="count-1.0"),
        pytest.param("start_count", 0.5, id="count-decimal"),
        pytest.param("start_count", False, id="count-false"),
        pytest.param("start_count", None, id="count-null"),
    ],
)
def test_wrongly_typed_field_raises(tmp_path: Path, field: str, value: object) -> None:
    write_data(tmp_path, [HYDROPONICS, {**WELL, field: value}])
    rest = error_from(tmp_path)
    assert "entry 2" in rest
    assert f'"{field}" must be a' in rest


@pytest.mark.parametrize("field", AMOUNT_FIELDS)
@pytest.mark.parametrize(
    "amount",
    ["1", 1.0, 1.5, True, None, [1]],
    ids=["string", "1.0", "decimal", "true", "null", "list"],
)
def test_wrongly_typed_amount_raises(
    tmp_path: Path, field: str, amount: object
) -> None:
    write_data(tmp_path, [HYDROPONICS, {**WELL, field: {"water": amount}}])
    rest = error_from(tmp_path)
    assert 'entry 2 (id "well")' in rest
    assert f'"{field}" amount for "water" must be a whole number' in rest


@pytest.mark.parametrize("field", AMOUNT_FIELDS)
@pytest.mark.parametrize("amount", [0, -1])
def test_amount_below_1_raises(tmp_path: Path, field: str, amount: int) -> None:
    amounts = {"food": 1, "water": amount}  # a good one first: all must be checked
    write_data(tmp_path, [HYDROPONICS, {**WELL, field: amounts}])
    rest = error_from(tmp_path)
    assert 'entry 2 (id "well")' in rest
    assert f'"{field}" amount for "water" must be at least 1, got {amount}' in rest


def test_negative_start_count_raises(tmp_path: Path) -> None:
    write_data(tmp_path, [HYDROPONICS, {**WELL, "start_count": -1}])
    rest = error_from(tmp_path)
    assert 'entry 2 (id "well")' in rest
    assert '"start_count" must not be negative' in rest


def test_duplicate_id_raises(tmp_path: Path) -> None:
    write_data(tmp_path, [HYDROPONICS, WELL, {**HYDROPONICS, "name": "Second bay"}])
    rest = error_from(tmp_path)
    assert 'entry 3 (id "hydroponics")' in rest
    assert "duplicate id" in rest
    assert "entry 1" in rest


# --- Cross-checks with resources.json -----------------------------------------


@pytest.mark.parametrize("field", AMOUNT_FIELDS)
def test_unknown_resource_raises(tmp_path: Path, field: str) -> None:
    # The contract's example message, for each field. A known resource comes
    # first, so every key must be checked, not just one.
    write_data(tmp_path, [{**HYDROPONICS, field: {"food": 1, "power": 1}}])
    assert error_from(tmp_path) == (
        f': entry 1 (id "hydroponics"): "{field}" names unknown resource "power"'
    )


@pytest.mark.parametrize("field", AMOUNT_FIELDS)
@pytest.mark.parametrize(
    "key",
    ["water", "hydroponics", "Food"],
    ids=["not-in-this-resources-file", "a-building-id", "Food-with-a-capital"],
)
def test_only_ids_in_resources_json_are_resources(
    tmp_path: Path, field: str, key: str
) -> None:
    write_data(tmp_path, [{**HYDROPONICS, field: {key: 1}}], resources=[FOOD])
    assert error_from(tmp_path) == (
        f': entry 1 (id "hydroponics"): "{field}" names unknown resource "{key}"'
    )
