# outpost/persistence.py
"""Save a World to a JSON file and load it back.

Implements the "persistence.py" section of CONTRACTS.md.

A save file is a JSON object {"format_version": 1, "world": {...}}. The keys
inside "world" are World's field names: seed, date ({"day": n}), resources,
colonists and buildings. It is written as UTF-8 with 2-space indentation,
non-ASCII characters as they are, LF line endings and a final newline.

save_world writes a temporary file in the same folder, flushes it to the
disk, then replaces the real file with it, so a failed or interrupted save
leaves any earlier save as it was and no temporary file behind. It does not
create folders. A world that breaks a rule load_world checks is refused
with ValueError before any file is touched, so every save can be loaded.

load_world is as strict as content.py and also checks the rules the game
depends on. Anything wrong raises SaveFileError. Every message starts with
the file's path, then says where the problem is, counting from 1 in file
order, and can be shown to the player as it is, for example:

    savegame.json: colonist 2 (id "c2"): "health" must be a whole number
    from 0 to 100, got 150

Keeps no state. Imports only models.
"""

import dataclasses
import json
import os
import tempfile
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import TypeGuard, TypeVar

from outpost.models import Building, Colonist, Date, SaveFileError, World

_FORMAT_VERSION = 1  # the only format this version of Outpost reads and writes
_MAX_SHOWN = 40  # longest bad value quoted back in a message, in characters
_DESCRIBED = {  # how messages name the JSON kinds a field can need
    dict: "an object {...}",
    list: "a list [...]",
    str: "a string",
    bool: "true or false",
}

_Json = dict[str, object]  # a JSON object, as json.loads returns it
_T = TypeVar("_T")


class _Problem(Exception):
    """Something wrong in save data. The message says where, not which file."""


# --- Saving -------------------------------------------------------------------


def save_world(world: World, path: Path) -> None:
    """Write world to path as a save file, replacing any file already there.

    Raises SaveFileError if the file can't be written. Raises ValueError,
    before touching any file, if the world breaks a rule load_world checks.
    """
    data = _world_to_json(world)
    try:
        _parse_world(data)  # the same checks load_world makes
    except _Problem as exc:
        raise ValueError(f"{path}: cannot save this world: {exc}") from None
    file_data = {"format_version": _FORMAT_VERSION, "world": data}
    text = json.dumps(file_data, indent=2, ensure_ascii=False) + "\n"
    try:
        _replace_file(path, text.encode("utf-8"))
    except OSError as exc:
        raise SaveFileError(
            f"{path}: could not save the file ({_reason(exc)})"
        ) from exc


def _world_to_json(world: World) -> _Json:
    """Turn world into plain JSON values, keyed by the dataclass field names."""
    return {
        "seed": world.seed,
        "date": {"day": world.date.day},
        "resources": dict(world.resources),
        "colonists": [dataclasses.asdict(c) for c in world.colonists],
        "buildings": [dataclasses.asdict(b) for b in world.buildings],
    }


def _replace_file(path: Path, payload: bytes) -> None:
    """Write payload to a temporary file beside path, then swap it into place."""
    fd, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f"{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(payload)
            file.flush()
            os.fsync(file.fileno())  # on the disk before it replaces the save
        os.replace(temp_name, path)  # one rename: the old save or the new one
    except BaseException:  # any failure, even Ctrl+C: remove the temporary file
        with suppress(OSError):
            os.remove(temp_name)
        raise


# --- Loading ------------------------------------------------------------------


def load_world(path: Path) -> World:
    """Read the save file at path and return its World. Raises SaveFileError."""
    data = _read_json(path)
    try:
        return _parse_file(data)
    except _Problem as exc:
        raise SaveFileError(f"{path}: {exc}") from None


def _read_json(path: Path) -> object:
    """Read path as UTF-8 JSON (a byte order mark is allowed) and return it."""
    try:
        text = path.read_text(encoding="utf-8-sig")  # "-sig" allows a BOM
    except FileNotFoundError as exc:
        raise SaveFileError(f"{path}: file not found") from exc
    except UnicodeDecodeError as exc:
        raise SaveFileError(f"{path}: the file is not UTF-8 text") from exc
    except OSError as exc:  # no permission, a folder with this name, ...
        raise SaveFileError(
            f"{path}: could not read the file ({_reason(exc)})"
        ) from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise SaveFileError(
            f"{path}: invalid JSON at line {exc.lineno}, column {exc.colno}: "
            f"{exc.msg}"
        ) from exc
    except (ValueError, RecursionError) as exc:  # a huge number, deep nesting
        raise SaveFileError(f"{path}: could not read the JSON ({exc})") from exc


def _parse_file(data: object) -> World:
    """Check the top level and the format version, then read the world."""
    if not isinstance(data, dict):
        raise _Problem(f"the file must hold an object {{...}}, got {_show(data)}")
    version = _get(data, "format_version", "")
    if not _is_whole(version):
        raise _Problem(f'"format_version" must be a whole number, got {_show(version)}')
    if version != _FORMAT_VERSION:
        raise _Problem(
            f'unknown "format_version" {version} (expected {_FORMAT_VERSION})'
        )
    return _parse_world(_get_as(data, "world", "", dict))


def _parse_world(data: _Json) -> World:
    """Check the fields inside "world" and the rules on them; return the World."""
    seed = _get_int(data, "seed", "world")
    day = _get_int(_get_as(data, "date", "world", dict), "day", "date", low=1)
    resources = _parse_resources(_get_as(data, "resources", "world", dict))
    colonists = _parse_entries(
        _get_as(data, "colonists", "world", list), "colonist", _parse_colonist
    )
    buildings = _parse_entries(
        _get_as(data, "buildings", "world", list), "building", _parse_building
    )
    return World(seed, Date(day), resources, colonists, buildings)


def _parse_resources(data: _Json) -> dict[str, int]:
    """Read resource id -> amount in file order. Amounts are 0 or more."""
    resources: dict[str, int] = {}
    for number, (id_, amount) in enumerate(data.items(), start=1):
        if not isinstance(id_, str):  # JSON keys are text; a World's may not be
            raise _problem(
                _where("resource", number, None),
                f"the id must be a string, got {_show(id_)}",
            )
        if not _is_whole(amount, low=0):
            raise _problem(
                _where("resource", number, id_),
                f"the amount must be {_wanted(0, None)}, got {_show(amount)}",
            )
        resources[id_] = amount
    return resources


def _parse_entries(
    items: list[object], kind: str, parse_one: Callable[[_Json, str, str], _T]
) -> tuple[_T, ...]:
    """Read a list of colonists or buildings, whose ids must be unique."""
    entries: list[_T] = []
    first_used_by: dict[str, int] = {}  # id -> number of the entry that used it
    for number, item in enumerate(items, start=1):
        where = _where(kind, number, None)
        if not isinstance(item, dict):
            raise _problem(where, f"must be an object {{...}}, got {_show(item)}")
        id_ = _get_as(item, "id", where, str)
        where = _where(kind, number, id_)  # from here on, messages give the id
        entry = parse_one(item, id_, where)
        if id_ in first_used_by:
            raise _problem(
                where, f"duplicate id, already used by {kind} {first_used_by[id_]}"
            )
        first_used_by[id_] = number
        entries.append(entry)
    return tuple(entries)


def _parse_colonist(data: _Json, id_: str, where: str) -> Colonist:
    """Read one colonist whose id has already been checked."""
    return Colonist(
        id=id_,
        name=_get_as(data, "name", where, str),
        health=_get_int(data, "health", where, low=0, high=100),
        hunger=_get_int(data, "hunger", where, low=0, high=100),
        mood=_get_int(data, "mood", where, low=0, high=100),
        alive=_get_as(data, "alive", where, bool),
    )


def _parse_building(data: _Json, id_: str, where: str) -> Building:
    """Read one building whose id has already been checked."""
    return Building(id=id_, type_id=_get_as(data, "type_id", where, str))


# --- Reading one field --------------------------------------------------------


def _get(data: _Json, key: str, where: str) -> object:
    """Return data[key], which must be present."""
    if key not in data:
        raise _problem(where, f'missing "{key}"')
    return data[key]


def _get_as(data: _Json, key: str, where: str, kind: type[_T]) -> _T:
    """Return data[key], which must be a dict, list, str or bool, as kind says."""
    value = _get(data, key, where)
    if not isinstance(value, kind):
        raise _problem(where, f'"{key}" must be {_DESCRIBED[kind]}, got {_show(value)}')
    return value


def _get_int(
    data: _Json, key: str, where: str, low: int | None = None, high: int | None = None
) -> int:
    """Return data[key], which must be a whole number from low to high."""
    value = _get(data, key, where)
    if not _is_whole(value, low, high):
        raise _problem(
            where, f'"{key}" must be {_wanted(low, high)}, got {_show(value)}'
        )
    return value


def _is_whole(
    value: object, low: int | None = None, high: int | None = None
) -> TypeGuard[int]:
    """True for a whole number from low to high; None leaves that end open."""
    # bool is a kind of int in Python, but true/false is not a number here
    if not isinstance(value, int) or isinstance(value, bool):
        return False
    return (low is None or value >= low) and (high is None or value <= high)


# --- Wording the messages -----------------------------------------------------


def _problem(where: str, text: str) -> _Problem:
    """Make a _Problem located at where ("" means the top of the file)."""
    return _Problem(f"{where}: {text}" if where else text)


def _where(kind: str, number: int, id_: str | None) -> str:
    """Name an entry: its kind, its number counting from 1, its id if known."""
    if id_ is None:
        return f"{kind} {number}"
    return f"{kind} {number} (id {_show(id_)})"


def _wanted(low: int | None, high: int | None) -> str:
    """Say which whole numbers are allowed."""
    if low is None:
        return "a whole number"
    if high is None:
        return f"a whole number, {low} or more"
    return f"a whole number from {low} to {high}"


def _show(value: object) -> str:
    """Show a value as it is written in JSON, cut short if it is long."""
    text = json.dumps(value, ensure_ascii=False, default=repr)
    if len(text) > _MAX_SHOWN:
        text = text[: _MAX_SHOWN - 3] + "..."
    return text


def _reason(exc: OSError) -> str:
    """The system's reason for an error, such as "Permission denied"."""
    return exc.strerror or str(exc)
