# tests/test_persistence_load_file.py
"""Tests for persistence.load_world: reading the file and its top level.

Covers the loading half of the "persistence.py" section of CONTRACTS.md up
to the "world" object: a missing or unreadable file, text that isn't UTF-8,
a byte order mark, invalid JSON with its line and column, JSON Python can't
read (a number with too many digits, nesting too deep), a bad value nested
so deeply that quoting it back could crash the message (D28), and the checks
on the top level and "format_version". Also two checks on the module itself.
The fields inside "world" are tested in test_persistence_load_world.py.

Each test writes its file by hand, so these tests don't depend on save_world.
"""

import ast
import json
import sys
from pathlib import Path

import pytest

from outpost import persistence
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
    expected = f"{path}: the file is not UTF-8 text; save it with UTF-8 encoding"
    assert load_error(path) == expected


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


# --- JSON that Python can't read, and values too deep to quote back -----------
# Python's nesting limit differs between versions, so tests find it at run time.

CANT_READ = "Python can't read this JSON"


def nested(depth: int) -> str:
    """JSON for empty lists nested depth deep, such as [[[]]] for 3."""
    return "[" * depth + "]" * depth


def depth_python_cannot_read() -> int:
    """A depth of nesting that json.loads refuses with RecursionError here."""
    for power in range(10, 25):
        try:
            json.loads(nested(2**power))
        except RecursionError:
            return 2**power
    raise AssertionError("json.loads read lists nested 16 million deep")


def test_number_with_more_digits_than_python_reads(tmp_path: Path) -> None:
    digits = b"7" * 1001
    path = write(tmp_path, b'{"format_version": 1, "world": {"seed": ' + digits + b"}}")
    usual_limit = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(1000)  # not the usual 4300: the message must ask
    try:
        message = load_error(path)
    finally:
        sys.set_int_max_str_digits(usual_limit)
    assert message == f"{path}: {CANT_READ}: a number in it has more than 1000 digits"


def test_json_nested_deeper_than_python_reads(tmp_path: Path) -> None:
    path = write(tmp_path, nested(depth_python_cannot_read()).encode("ascii"))
    assert load_error(path) == f"{path}: {CANT_READ}: it is nested too deeply"


def test_deeply_nested_bad_value_in_a_field_gives_save_file_error(
    tmp_path: Path,
) -> None:
    def message(depth: int) -> str:  # anything but SaveFileError fails the test
        text = '{"format_version": 1, "world": {"seed": ' + nested(depth) + "}}"
        return load_error(write(tmp_path, text.encode("ascii")))

    # The deepest value load_world can read is the hardest to quote back: on
    # some Pythons json.dumps can't write it out, so it is shown as [...].
    readable, unreadable = 1, depth_python_cannot_read()
    while unreadable - readable > 1:
        middle = (readable + unreadable) // 2
        if message(middle).endswith(f"{CANT_READ}: it is nested too deeply"):
            unreadable = middle
        else:
            readable = middle
    start = f'{tmp_path / "savegame.json"}: world: "seed" must be a whole number, got '
    assert message(readable) in (start + "[...]", start + "[" * 37 + "...")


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


# --- The module itself --------------------------------------------------------


def test_no_dict_or_other_mutable_container_at_module_level() -> None:
    mutable = [
        name
        for name, value in vars(persistence).items()
        if not name.startswith("__") and isinstance(value, (dict, list, set))
    ]
    assert mutable == []


def test_world_and_its_parts_are_built_with_keyword_arguments() -> None:
    tree = ast.parse(Path(persistence.__file__).read_text(encoding="utf-8"))
    built_by_position = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"World", "Date", "Colonist", "Building"}
        and node.args
    ]
    assert built_by_position == []
