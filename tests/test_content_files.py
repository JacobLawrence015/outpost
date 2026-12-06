# tests/test_content_files.py
"""Tests for outpost/content.py: reading the data files.

Part of the tests for the "content.py" section of CONTRACTS.md, split by
topic. This file covers what every data file shares, so most of its tests run
once per file: encoding, invalid JSON, JSON Python can't read (session 14),
the top level being a list of objects, and messages that fit the file. It also
covers the missing resources file, the "Must not" rules (no state, nothing
read outside data_dir) and the real data folder. What goes in each file's
entries is tested in test_content_resources.py and test_content_buildings.py.

Each test writes its own data folder in tmp_path, except the one that loads
the real data folder (the exception ARCHITECTURE.md allows for content.py).
"""

import json
from pathlib import Path

import pytest

from outpost.content import load_content
from outpost.models import BuildingDef, ContentError, ResourceDef

REPO_ROOT = Path(__file__).resolve().parent.parent

FOOD = {"id": "food", "name": "Food", "start_amount": 30}
WATER = {"id": "water", "name": "Water", "start_amount": 20}
HYDROPONICS = {
    "id": "hydroponics",
    "name": "Hydroponics bay",
    "produces": {"food": 2},
    "upkeep": {},
    "start_count": 1,
}
VALID: dict[str, list[dict[str, object]]] = {  # a valid entry list for each file
    "resources.json": [FOOD],
    "buildings.json": [HYDROPONICS],
}
FILES = list(VALID)  # for the tests that run once per data file
HOLDS = {"resources.json": "resources", "buildings.json": "building types"}
DEPTH = 1_000_000  # far deeper than json.loads can go, on any system
HUGE = "9" * 5000  # a whole number with more digits than Python reads (4300)


# --- Helpers ------------------------------------------------------------------


def write_json(folder: Path, name: str, data: object) -> None:
    """Write data as JSON to folder/name, making the folder if needed."""
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2)
    (folder / name).write_text(text, encoding="utf-8")


def write_valid_files(folder: Path) -> None:
    """Write a valid version of every data file to folder. Tests then replace
    the file they are about, so any problem found is in that file."""
    for name, data in VALID.items():
        write_json(folder, name, data)


def error_from(folder: Path, name: str) -> str:
    """Load folder expecting a ContentError about the file `name`, check that
    the message starts with that file's path, and return the rest of it.

    tmp_path folder names contain the test's name, so checks for words such
    as "list" or "name" must look at the rest, not the whole message.
    """
    with pytest.raises(ContentError) as caught:
        load_content(folder)
    message = str(caught.value)
    file_path = str(folder / name)
    assert message.startswith(file_path), message
    return message[len(file_path) :]


def loaded_from(
    folder: Path, name: str
) -> dict[str, ResourceDef] | dict[str, BuildingDef]:
    """Load folder and return what came from the file `name`, keyed by id."""
    content = load_content(folder)
    return content.resources if name == "resources.json" else content.buildings


def deepest_json_python_can_read() -> int:
    """How deeply json.loads can nest lists here (it varies), found by halving."""
    readable, unreadable = 1, DEPTH
    while unreadable - readable > 1:
        middle = (readable + unreadable) // 2
        try:
            json.loads("[" * middle + "]" * middle)
            readable = middle
        except RecursionError:
            unreadable = middle
    return readable


# --- The resources file must be there -----------------------------------------


def test_missing_resources_file_raises(tmp_path: Path) -> None:
    write_json(tmp_path, "buildings.json", [HYDROPONICS])  # doesn't stand in for it
    assert "file not found" in error_from(tmp_path, "resources.json")


def test_missing_data_folder_raises(tmp_path: Path) -> None:
    assert "file not found" in error_from(tmp_path / "no_such_folder", "resources.json")


# --- Every file is read with the same rules -----------------------------------


@pytest.mark.parametrize("name", FILES)
def test_unreadable_file_raises(tmp_path: Path, name: str) -> None:
    write_valid_files(tmp_path)
    (tmp_path / name).unlink()
    (tmp_path / name).mkdir()  # a folder can't be read as a file, but isn't missing
    assert "could not read the file" in error_from(tmp_path, name)


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize(
    "text",
    ["", "not json", '[{"id": "food",}]', "[1, 2"],
    ids=["empty", "plain-text", "trailing-comma", "unclosed-list"],
)
def test_invalid_json_raises(tmp_path: Path, name: str, text: str) -> None:
    write_valid_files(tmp_path)
    (tmp_path / name).write_text(text, encoding="utf-8")
    assert "invalid JSON" in error_from(tmp_path, name)


@pytest.mark.parametrize("name", FILES)
def test_invalid_json_message_gives_the_line(tmp_path: Path, name: str) -> None:
    lines = [
        "[",
        '  {"id": "a", "name": "A"},',
        '  {"id": "b" "name": "B"}',  # missing comma
        "]",
    ]
    write_valid_files(tmp_path)
    (tmp_path / name).write_text("\n".join(lines), encoding="utf-8")
    assert "line 3" in error_from(tmp_path, name)


@pytest.mark.parametrize("name", FILES)
def test_file_not_in_utf8_raises(tmp_path: Path, name: str) -> None:
    # e.g. a file made with ">" in Windows PowerShell 5.1, which writes UTF-16
    write_valid_files(tmp_path)
    (tmp_path / name).write_bytes(json.dumps(VALID[name]).encode("utf-16"))
    assert "not UTF-8" in error_from(tmp_path, name)


@pytest.mark.parametrize("name", FILES)
def test_utf8_byte_order_mark_is_allowed(tmp_path: Path, name: str) -> None:
    # Some Windows editors start UTF-8 files with a byte order mark.
    write_valid_files(tmp_path)
    data = b"\xef\xbb\xbf" + json.dumps(VALID[name]).encode("utf-8")
    (tmp_path / name).write_bytes(data)
    assert list(loaded_from(tmp_path, name)) == [VALID[name][0]["id"]]


@pytest.mark.parametrize("name", FILES)
def test_non_ascii_text_is_read_as_utf8(tmp_path: Path, name: str) -> None:
    write_valid_files(tmp_path)
    write_json(tmp_path, name, [{**VALID[name][0], "name": "Caf\u00e9 \u00e9toile"}])
    loaded = loaded_from(tmp_path, name)
    assert [entry.name for entry in loaded.values()] == ["Caf\u00e9 \u00e9toile"]


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize(
    "data", [{"id": "x"}, "x", 30, None], ids=["object", "string", "number", "null"]
)
def test_top_level_must_be_a_list(tmp_path: Path, name: str, data: object) -> None:
    write_valid_files(tmp_path)
    write_json(tmp_path, name, data)
    assert f"must hold a list [...] of {HOLDS[name]}, got" in error_from(tmp_path, name)


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize(
    "entry", ["x", 20, None, ["x", "X", 20]], ids=["string", "number", "null", "list"]
)
def test_entry_must_be_an_object(tmp_path: Path, name: str, entry: object) -> None:
    write_valid_files(tmp_path)
    write_json(tmp_path, name, [*VALID[name], entry])
    assert error_from(tmp_path, name).startswith(": entry 2: must be an object")


# --- JSON Python can't read (session 14) --------------------------------------


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize(
    ("text", "problem"),
    [
        pytest.param("[" * DEPTH + "]" * DEPTH, "nested too deeply", id="deep-nesting"),
        pytest.param(f"[{HUGE}]", "more than 4300 digits", id="huge-number"),
    ],
)
def test_json_python_cant_read_says_so(
    tmp_path: Path, name: str, text: str, problem: str
) -> None:
    write_valid_files(tmp_path)
    (tmp_path / name).write_text(text, encoding="utf-8")
    rest = error_from(tmp_path, name)  # a ContentError, not a traceback
    assert rest.startswith(": Python can't read this JSON: ")
    assert problem in rest
    assert "invalid JSON" not in rest


def test_a_list_too_deep_to_quote_back_still_gives_a_message(tmp_path: Path) -> None:
    # On Python 3.15, json.dumps gives up at a shallower depth than json.loads,
    # so content.py may be unable to quote back a list it could read. Nest the
    # entry nearly as deeply as json.loads can manage here.
    depth = deepest_json_python_can_read() - 100
    write_valid_files(tmp_path)
    text = "[" * depth + "]" * depth
    (tmp_path / "resources.json").write_text(text, encoding="utf-8")
    rest = error_from(tmp_path, "resources.json")  # a ContentError, not a traceback
    assert rest.startswith(": entry 1: must be an object")


# --- Messages fit the file ----------------------------------------------------

BROKEN_BUILDINGS = [  # (test id, buildings.json bytes): problems every file can have
    ("not-utf8", json.dumps([HYDROPONICS]).encode("utf-16")),
    ("invalid-json", b"[1, 2"),
    ("deep-nesting", b"[" * DEPTH + b"]" * DEPTH),
    ("huge-number", f"[{HUGE}]".encode()),
    ("not-a-list", json.dumps(HYDROPONICS).encode()),
    ("entry-not-an-object", b"[7]"),
    ("missing-id", json.dumps([{"name": "Bay"}]).encode()),
    ("id-not-a-string", json.dumps([{"id": 7}]).encode()),
    ("missing-name", json.dumps([{"id": "bay"}]).encode()),
    ("name-not-a-string", json.dumps([{"id": "bay", "name": 7}]).encode()),
    ("count-not-a-number", json.dumps([{**HYDROPONICS, "start_count": "1"}]).encode()),
    ("negative-count", json.dumps([{**HYDROPONICS, "start_count": -1}]).encode()),
    ("duplicate-id", json.dumps([HYDROPONICS, HYDROPONICS]).encode()),
]


@pytest.mark.parametrize(
    "data", [pytest.param(data, id=name) for name, data in BROKEN_BUILDINGS]
)
def test_messages_about_buildings_json_do_not_mention_resources(
    tmp_path: Path, data: bytes
) -> None:
    write_valid_files(tmp_path)
    (tmp_path / "buildings.json").write_bytes(data)
    assert "resource" not in error_from(tmp_path, "buildings.json")


# --- What load_content must not do --------------------------------------------


def test_keeps_no_state_between_calls(tmp_path: Path) -> None:
    write_valid_files(tmp_path)
    first = load_content(tmp_path)
    second = load_content(tmp_path)
    assert second == first  # same files, same result...
    assert second.resources is not first.resources  # ...in new dicts each time
    assert second.buildings is not first.buildings
    write_json(tmp_path, "resources.json", [WATER, FOOD])
    write_json(tmp_path, "buildings.json", [{**HYDROPONICS, "id": "farm"}])
    changed = load_content(tmp_path)  # sees the changes...
    assert list(changed.resources) == ["water", "food"]
    assert list(changed.buildings) == ["farm"]
    (tmp_path / "buildings.json").unlink()
    assert load_content(tmp_path).buildings == {}  # ...and the file going


def test_reads_nothing_outside_data_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Valid files where a careless loader might look instead: the working
    # folder (also data_dir's parent) and the working folder's data/ folder.
    write_valid_files(tmp_path)
    write_valid_files(tmp_path / "data")
    empty = tmp_path / "empty"
    empty.mkdir()
    food_only = tmp_path / "food_only"
    write_json(food_only, "resources.json", [FOOD])
    monkeypatch.chdir(tmp_path)
    assert "file not found" in error_from(empty, "resources.json")
    assert load_content(food_only).buildings == {}  # no buildings.json found elsewhere


# --- The real data folder -----------------------------------------------------


def test_real_data_folder_loads() -> None:
    # Checks that the shipped files are there and valid, not exactly what is in
    # them, so adding resources or building types won't break this test.
    content = load_content(REPO_ROOT / "data")
    assert "food" in content.resources
    assert len(content.buildings) >= 1  # so data/buildings.json is there too
