# tests/test_content.py
"""Tests for outpost/content.py (the "content.py" section of CONTRACTS.md).

Covers the contract's "Tests must cover" list: a valid file; every
ContentError case (missing file, invalid JSON, missing or wrongly typed field,
negative start_amount, duplicate id); extra fields ignored; file order kept.
Also checks the "Must not" rules (no state, nothing read outside data_dir)
and that the real data/resources.json loads.

Each test writes its own data folder in tmp_path, except the one that loads
the real data folder (the exception ARCHITECTURE.md allows for content.py).
"""

import json
from pathlib import Path

import pytest

from outpost.content import load_content
from outpost.models import Content, ContentError, ResourceDef

REPO_ROOT = Path(__file__).resolve().parent.parent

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
    with the file's path, and return the rest of the message.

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


def test_empty_list_gives_no_resources(tmp_path: Path) -> None:
    write_resources(tmp_path, [])
    assert load_content(tmp_path) == Content(resources={})


def test_non_ascii_text_is_read_as_utf8(tmp_path: Path) -> None:
    write_resources(tmp_path, [{**FOOD, "name": "Caf\u00e9 rations"}])
    assert load_content(tmp_path).resources["food"].name == "Caf\u00e9 rations"


def test_utf8_byte_order_mark_is_allowed(tmp_path: Path) -> None:
    # Some Windows editors start UTF-8 files with a byte order mark.
    data = b"\xef\xbb\xbf" + json.dumps([FOOD]).encode("utf-8")
    (tmp_path / "resources.json").write_bytes(data)
    assert list(load_content(tmp_path).resources) == ["food"]


# --- Every ContentError case --------------------------------------------------


def test_missing_file_raises(tmp_path: Path) -> None:
    assert "file not found" in error_from(tmp_path)


def test_missing_data_folder_raises(tmp_path: Path) -> None:
    assert "file not found" in error_from(tmp_path / "no_such_folder")


def test_unreadable_file_raises(tmp_path: Path) -> None:
    (tmp_path / "resources.json").mkdir()  # a folder can't be read as a file
    assert "could not read the file" in error_from(tmp_path)


@pytest.mark.parametrize(
    "text",
    ["", "not json", '[{"id": "food",}]', "[1, 2"],
    ids=["empty", "plain-text", "trailing-comma", "unclosed-list"],
)
def test_invalid_json_raises(tmp_path: Path, text: str) -> None:
    (tmp_path / "resources.json").write_text(text, encoding="utf-8")
    assert "invalid JSON" in error_from(tmp_path)


def test_invalid_json_message_gives_the_line(tmp_path: Path) -> None:
    lines = [
        "[",
        '  {"id": "food", "name": "Food", "start_amount": 30},',
        '  {"id": "water" "name": "Water", "start_amount": 20}',  # missing comma
        "]",
    ]
    (tmp_path / "resources.json").write_text("\n".join(lines), encoding="utf-8")
    assert "line 3" in error_from(tmp_path)


def test_file_not_in_utf8_raises(tmp_path: Path) -> None:
    # e.g. a file made with ">" in Windows PowerShell 5.1, which writes UTF-16
    (tmp_path / "resources.json").write_bytes(json.dumps([FOOD]).encode("utf-16"))
    assert "not UTF-8" in error_from(tmp_path)


@pytest.mark.parametrize(
    "data", [FOOD, "food", 30, None], ids=["object", "string", "number", "null"]
)
def test_top_level_must_be_a_list(tmp_path: Path, data: object) -> None:
    write_resources(tmp_path, data)
    assert "must hold a list" in error_from(tmp_path)


@pytest.mark.parametrize(
    "entry",
    ["water", 20, None, ["water", "Water", 20]],
    ids=["string", "number", "null", "list"],
)
def test_entry_must_be_an_object(tmp_path: Path, entry: object) -> None:
    write_resources(tmp_path, [FOOD, entry])
    rest = error_from(tmp_path)
    assert "entry 2" in rest
    assert "must be an object" in rest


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


# --- What load_content must not do --------------------------------------------


def test_keeps_no_state_between_calls(tmp_path: Path) -> None:
    write_resources(tmp_path, [FOOD])
    first = load_content(tmp_path)
    second = load_content(tmp_path)
    assert second == first  # same file, same result...
    assert second.resources is not first.resources  # ...in a new dict each time
    write_resources(tmp_path, [WATER])
    assert list(load_content(tmp_path).resources) == ["water"]  # sees the change


def test_reads_nothing_outside_data_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Valid files where a careless loader might look instead: the working
    # folder (also data_dir's parent) and the working folder's data/ folder.
    write_resources(tmp_path, [FOOD])
    write_resources(tmp_path / "data", [FOOD])
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.chdir(tmp_path)
    assert "file not found" in error_from(empty)


# --- The real data folder -----------------------------------------------------


def test_real_data_folder_loads() -> None:
    # Checks that the shipped file is valid, not exactly what is in it, so
    # adding resources to data/resources.json won't break this test.
    content = load_content(REPO_ROOT / "data")
    assert len(content.resources) >= 1