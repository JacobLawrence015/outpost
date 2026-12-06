# tests/test_persistence_load_file.py
"""Tests for persistence.load_world: reading the file and its top level.

Covers the loading half of the "persistence.py" section of CONTRACTS.md up
to the "world" object: a missing or unreadable file, text that isn't UTF-8,
a byte order mark, invalid JSON with its line and column, JSON too big for
Python to read, and the checks on the top level and "format_version". The
fields inside "world" are tested in test_persistence_load_world.py.

Each test writes its file by hand, so these tests don't depend on save_world.
"""

import json
from pathlib import Path

import pytest

from outpost.models import SaveFileError
from outpost.persistence import load_world
from tests.helpers import make_world

# The smallest correct save file, and the World it holds.
MINIMAL = {
    "format_version": 1,
    "world": {
        "seed": 1,
        "date": {"day": 1},
        "resources": {},
        "colonists": [],
        "buildings": [],
    },
}
MINIMAL_WORLD = make_world(seed=1, day=1, resources={}, colonists=())


def write(tmp_path: Path, content: bytes) -> Path:
    """Write content to tmp_path/savegame.json and return the path."""
    path = tmp_path / "savegame.json"
    path.write_bytes(content)
    return path


def write_json(tmp_path: Path, data: object) -> Path:
    """Write data as JSON to tmp_path/savegame.json and return the path."""
    return write(tmp_path, json.dumps(data, indent=2).encode("utf-8"))


def load_error(path: Path) -> str:
    """Load path, which must fail, and return the SaveFileError's message."""
    with pytest.raises(SaveFileError) as info:
        load_world(path)
    return str(info.value)


# --- Files that load ----------------------------------------------------------


def test_smallest_correct_file_loads(tmp_path: Path) -> None:
    assert load_world(write_json(tmp_path, MINIMAL)) == MINIMAL_WORLD


def test_byte_order_mark_is_allowed(tmp_path: Path) -> None:
    content = b"\xef\xbb\xbf" + json.dumps(MINIMAL).encode("utf-8")
    assert load_world(write(tmp_path, content)) == MINIMAL_WORLD


def test_windows_line_endings_are_allowed(tmp_path: Path) -> None:
    text = json.dumps(MINIMAL, indent=2).replace("\n", "\r\n")
    assert load_world(write(tmp_path, text.encode("utf-8"))) == MINIMAL_WORLD


# --- Files that can't be read -------------------------------------------------


def test_missing_file(tmp_path: Path) -> None:
    path = tmp_path / "savegame.json"
    assert load_error(path) == f"{path}: file not found"


def test_folder_instead_of_a_file(tmp_path: Path) -> None:
    assert load_error(tmp_path).startswith(f"{tmp_path}: could not read the file (")


def test_file_that_is_not_utf8_text(tmp_path: Path) -> None:
    path = write(tmp_path, json.dumps(MINIMAL).encode("utf-16"))
    assert load_error(path) == f"{path}: the file is not UTF-8 text"


@pytest.mark.parametrize(
    "content, line, column",
    [(b"", 1, 1), (b'{\n  "format_version": 1\n  "world": {}\n}\n', 3, 3)],
    ids=["empty file", "missing comma"],
)
def test_invalid_json_gives_the_line_and_column(
    tmp_path: Path, content: bytes, line: int, column: int
) -> None:
    path = write(tmp_path, content)
    message = load_error(path)
    start = f"{path}: invalid JSON at line {line}, column {column}: "
    assert message.startswith(start)
    assert len(message) > len(start)  # then what is wrong, in Python's words


@pytest.mark.parametrize(
    "content",
    [b"1" * 5000, b"[" * 100_000],
    ids=["5000-digit number", "100000 levels deep"],
)
def test_json_too_big_for_python_raises_save_file_error(
    tmp_path: Path, content: bytes
) -> None:
    path = write(tmp_path, content)
    assert load_error(path).startswith(f"{path}: ")


# --- The top level and the format version -------------------------------------


@pytest.mark.parametrize(
    "data, problem",
    [
        ([], "the file must hold an object {...}, got []"),
        ("hello", 'the file must hold an object {...}, got "hello"'),
        ({"world": {}}, 'missing "format_version"'),
        ({"format_version": "1"}, '"format_version" must be a whole number, got "1"'),
        ({"format_version": 1.0}, '"format_version" must be a whole number, got 1.0'),
        ({"format_version": True}, '"format_version" must be a whole number, got true'),
        ({"format_version": None}, '"format_version" must be a whole number, got null'),
        ({"format_version": 2}, 'unknown "format_version" 2 (expected 1)'),
        ({"format_version": 0}, 'unknown "format_version" 0 (expected 1)'),
        ({"format_version": 1}, 'missing "world"'),
        ({"format_version": 1, "world": []}, '"world" must be an object {...}, got []'),
        ({"format_version": 1, "world": 5}, '"world" must be an object {...}, got 5'),
    ],
)
def test_bad_top_level(tmp_path: Path, data: object, problem: str) -> None:
    path = write_json(tmp_path, data)
    assert load_error(path) == f"{path}: {problem}"


def test_newer_format_is_refused_even_with_a_good_world(tmp_path: Path) -> None:
    path = write_json(tmp_path, {**MINIMAL, "format_version": 2})
    assert load_error(path) == f'{path}: unknown "format_version" 2 (expected 1)'
