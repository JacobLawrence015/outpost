# tests/test_content_resources.py
"""Tests for outpost/content.py: the entries in resources.json.

Part of the tests for the "content.py" section of CONTRACTS.md, split by
topic. This file covers a valid resources file, file order, extra fields
ignored, the values allowed, every ContentError case inside an entry (missing
or wrongly typed field, negative start_amount, duplicate id) and, from session
14, the required food resource. Reading the file itself, and a missing file,
are tested in test_content_files.py.

Each test writes its own data folder in tmp_path, with no buildings.json, so
any problem found is in resources.json.
"""

import json
from pathlib import Path

import pytest

from outpost.content import load_content
from outpost.models import Content, ContentError, ResourceDef

FOOD = {"id": "food", "name": "Food", "start_amount": 30}
WATER = {"id": "water", "name": "Water", "start_amount": 20}


# --- Helpers ------------------------------------------------------------------


def write_resources(folder: Path, data: object) -> None:
    """Write data as folder/resources.json, making the folder if needed."""
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2)
    (folder / "resources.json").write_text(text, encoding="utf-8")


def error_from(folder: Path) -> str:
    """Load folder expecting a ContentError, check that the message starts
    with the path of resources.json, and return the rest of the message.

    tmp_path folder names contain the test's name, so checks for words such
    as "list" or "name" must look at the rest, not the whole message.
    """
    with pytest.raises(ContentError) as caught:
        load_content(folder)
    message = str(caught.value)
    file_path = str(folder / "resources.json")
    assert message.startswith(file_path), message
    return message[len(file_path) :]


# --- A valid file -------------------------------------------------------------


def test_valid_file_gives_resources_keyed_by_id(tmp_path: Path) -> None:
    write_resources(tmp_path, [FOOD, WATER])
    assert load_content(tmp_path) == Content(
        resources={
            "food": ResourceDef(id="food", name="Food", start_amount=30),
            "water": ResourceDef(id="water", name="Water", start_amount=20),
        }
    )


def test_file_order_is_kept(tmp_path: Path) -> None:
    ids = ["water", "food", "metal", "air"]  # neither sorted nor reversed
    write_resources(tmp_path, [{"id": i, "name": i, "start_amount": 1} for i in ids])
    content = load_content(tmp_path)
    assert list(content.resources) == ids  # == on dicts ignores order; this doesn't
    assert [r.id for r in content.resources.values()] == ids


def test_extra_fields_are_ignored(tmp_path: Path) -> None:
    write_resources(tmp_path, [{**FOOD, "note": "tins and seeds", "tags": ["edible"]}])
    assert load_content(tmp_path).resources == {
        "food": ResourceDef(id="food", name="Food", start_amount=30)
    }


def test_zero_start_amount_is_allowed(tmp_path: Path) -> None:
    write_resources(tmp_path, [{**FOOD, "start_amount": 0}])
    assert load_content(tmp_path).resources["food"].start_amount == 0


def test_empty_id_and_name_are_allowed(tmp_path: Path) -> None:
    write_resources(tmp_path, [FOOD, {"id": "", "name": "", "start_amount": 1}])
    assert load_content(tmp_path).resources[""] == ResourceDef(
        id="", name="", start_amount=1
    )


# --- The food resource is required (session 14) -------------------------------


@pytest.mark.parametrize(
    "data",
    [[], [WATER], [{**FOOD, "id": "Food"}]],
    ids=["empty-list", "no-food", "Food-with-a-capital"],  # ids must match exactly
)
def test_food_is_required(tmp_path: Path, data: list[object]) -> None:
    # This replaces the test that allowed an empty list, which can't hold food.
    write_resources(tmp_path, data)
    assert error_from(tmp_path) == ': no resource with id "food" (the game needs it)'


def test_problems_in_entries_are_found_before_food_is_missed(tmp_path: Path) -> None:
    write_resources(tmp_path, [{**WATER, "start_amount": -1}])
    assert "must not be negative" in error_from(tmp_path)


# --- Every ContentError case inside an entry ----------------------------------


@pytest.mark.parametrize("field", ["id", "name", "start_amount"])
def test_missing_field_raises(tmp_path: Path, field: str) -> None:
    entry = {key: value for key, value in WATER.items() if key != field}
    write_resources(tmp_path, [FOOD, entry])
    rest = error_from(tmp_path)
    assert "entry 2" in rest
    assert f'missing "{field}"' in rest


@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("id", 7, id="id-number"),
        pytest.param("id", None, id="id-null"),
        pytest.param("id", ["water"], id="id-list"),
        pytest.param("name", 5, id="name-number"),
        pytest.param("name", None, id="name-null"),
        pytest.param("name", {"en": "Water"}, id="name-object"),
        pytest.param("start_amount", "20", id="amount-string"),
        pytest.param("start_amount", 20.0, id="amount-20.0"),
        pytest.param("start_amount", 20.5, id="amount-decimal"),
        pytest.param("start_amount", True, id="amount-true"),
        pytest.param("start_amount", None, id="amount-null"),
    ],
)
def test_wrongly_typed_field_raises(tmp_path: Path, field: str, value: object) -> None:
    write_resources(tmp_path, [FOOD, {**WATER, field: value}])
    rest = error_from(tmp_path)
    assert "entry 2" in rest
    assert f'"{field}" must be a' in rest


def test_negative_start_amount_raises(tmp_path: Path) -> None:
    write_resources(tmp_path, [FOOD, {**WATER, "start_amount": -1}])
    rest = error_from(tmp_path)
    assert 'entry 2 (id "water")' in rest
    assert "must not be negative" in rest


def test_duplicate_id_raises(tmp_path: Path) -> None:
    write_resources(tmp_path, [FOOD, WATER, {**FOOD, "name": "More food"}])
    rest = error_from(tmp_path)
    assert 'entry 3 (id "food")' in rest
    assert "duplicate id" in rest
    assert "entry 1" in rest
