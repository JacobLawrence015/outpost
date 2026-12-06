# outpost/content.py
"""Load and validate the game content in a data folder.

Implements the "content.py" section of CONTRACTS.md, including its session 14
part: the optional buildings.json, the required food resource, and the
cross-checks between the files.

resources.json is loaded and checked first, because building types name
resources. Every file goes through the same reader (_read_list) and the same
entry checks (_parse_entries), so each gets the same rules for encoding, JSON,
types, ids and message wording. Only the rest of each entry differs, in
_parse_resource and _parse_building.

Keeps no state and reads nothing outside data_dir. Imports only models.
"""

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TypeGuard, TypeVar

from outpost.models import BuildingDef, Content, ContentError, ResourceDef

_RESOURCES_FILE = "resources.json"
_BUILDINGS_FILE = "buildings.json"
_NEEDED_RESOURCE = "food"  # people depends on it (ARCHITECTURE.md rule 1)
_MAX_SHOWN = 40  # longest bad value quoted back in a message, in characters

_Def = TypeVar("_Def")  # what one file's entries become, e.g. ResourceDef


def load_content(data_dir: Path) -> Content:
    """Load and check the content files in data_dir. Raises ContentError."""
    resources_path = data_dir / _RESOURCES_FILE
    resources = _parse_entries(
        resources_path, _read_list(resources_path, "resources"), _parse_resource
    )
    if _NEEDED_RESOURCE not in resources:
        raise ContentError(
            f"{resources_path}: no resource with id {_show(_NEEDED_RESOURCE)} "
            "(the game needs it)"
        )

    buildings_path = data_dir / _BUILDINGS_FILE
    buildings = _parse_entries(
        buildings_path,
        _read_list(buildings_path, "building types", optional=True),
        lambda entry, id_, where: _parse_building(entry, id_, where, resources),
    )
    return Content(resources=resources, buildings=buildings)


# --- Reading a file -----------------------------------------------------------


def _read_list(path: Path, holds: str, *, optional: bool = False) -> list[object]:
    """Read a JSON file whose top level must be a list, and return the list.

    holds says what the list is of, for the message if it isn't a list. A
    missing file is an error, unless it is optional: then it counts as [].
    """
    try:
        text = path.read_text(encoding="utf-8-sig")  # "-sig" allows a BOM
    except FileNotFoundError as exc:
        if optional:
            return []
        raise ContentError(f"{path}: file not found") from exc
    except UnicodeDecodeError as exc:
        raise ContentError(
            f"{path}: the file is not UTF-8 text; save it with UTF-8 encoding"
        ) from exc
    except OSError as exc:  # no permission, a folder with this name, ...
        reason = exc.strerror or str(exc)
        raise ContentError(f"{path}: could not read the file ({reason})") from exc

    data = _parse_json(path, text)
    if not isinstance(data, list):
        raise ContentError(
            f"{path}: the file must hold a list [...] of {holds}, got {_show(data)}"
        )
    return data


def _parse_json(path: Path, text: str) -> object:
    """Parse text as JSON. Raises ContentError if it is invalid, or if it is
    beyond what Python can read, even though it may be valid JSON."""
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ContentError(f"{path}: invalid JSON: {exc}") from exc
    except RecursionError as exc:
        raise ContentError(
            f"{path}: Python can't read this JSON: it is nested too deeply"
        ) from exc
    except ValueError as exc:  # the only other kind: a number too long for int()
        raise ContentError(
            f"{path}: Python can't read this JSON: a number in it has more than "
            f"{sys.get_int_max_str_digits()} digits"
        ) from exc


# --- Checking the entries -----------------------------------------------------


def _parse_entries(
    path: Path,
    entries: list[object],
    parse_rest: Callable[[dict[str, object], str, str], _Def],
) -> dict[str, _Def]:
    """Check every entry and return them keyed by id, in file order.

    Checks what the entries in every file share: each is an object with a
    string "id", and no id is used twice. parse_rest(entry, id_, where) checks
    and builds the rest of one entry; where names the entry for messages.
    """
    parsed: dict[str, _Def] = {}
    first_used_by: dict[str, int] = {}  # id -> number of the entry that used it
    for number, entry in enumerate(entries, start=1):
        where = _where(path, number, None)
        if not isinstance(entry, dict):
            raise ContentError(
                f"{where}: must be an object {{...}}, got {_show(entry)}"
            )
        id_ = _get_str(entry, "id", where)
        where = _where(path, number, id_)  # from here on, messages give the id
        built = parse_rest(entry, id_, where)
        if id_ in first_used_by:
            raise ContentError(
                f"{where}: duplicate id, already used by entry {first_used_by[id_]}"
            )
        first_used_by[id_] = number
        parsed[id_] = built
    return parsed


def _parse_resource(entry: dict[str, object], id_: str, where: str) -> ResourceDef:
    """The rest of one resources.json entry. Extra keys are ignored."""
    name = _get_str(entry, "name", where)
    start_amount = _get_count(entry, "start_amount", where)
    return ResourceDef(id=id_, name=name, start_amount=start_amount)


def _parse_building(
    entry: dict[str, object], id_: str, where: str, resources: dict[str, ResourceDef]
) -> BuildingDef:
    """The rest of one buildings.json entry. Extra keys are ignored."""
    name = _get_str(entry, "name", where)
    produces = _get_amounts(entry, "produces", where, resources)
    upkeep = _get_amounts(entry, "upkeep", where, resources)
    start_count = _get_count(entry, "start_count", where)
    return BuildingDef(
        id=id_, name=name, produces=produces, upkeep=upkeep, start_count=start_count
    )


def _get_amounts(
    entry: dict[str, object], key: str, where: str, resources: dict[str, ResourceDef]
) -> dict[str, int]:
    """Return entry[key], which must be an object from resource ids to whole
    numbers of at least 1 (it may be empty), as a new dict in file order."""
    value = _get(entry, key, where)
    if not isinstance(value, dict):
        raise ContentError(
            f'{where}: "{key}" must be an object {{...}}, got {_show(value)}'
        )
    amounts: dict[str, int] = {}
    for resource_id, amount in value.items():
        if resource_id not in resources:
            raise ContentError(
                f'{where}: "{key}" names unknown resource {_show(resource_id)}'
            )
        about = f'{where}: "{key}" amount for {_show(resource_id)}'
        if not _is_whole_number(amount):
            raise ContentError(f"{about} must be a whole number, got {_show(amount)}")
        if amount < 1:
            raise ContentError(f"{about} must be at least 1, got {amount}")
        amounts[resource_id] = amount
    return amounts


def _get_str(entry: dict[str, object], key: str, where: str) -> str:
    """Return entry[key], which must be present and a string."""
    value = _get(entry, key, where)
    if not isinstance(value, str):
        raise ContentError(f'{where}: "{key}" must be a string, got {_show(value)}')
    return value


def _get_count(entry: dict[str, object], key: str, where: str) -> int:
    """Return entry[key], which must be present and a whole number of 0 or more."""
    value = _get(entry, key, where)
    if not _is_whole_number(value):
        raise ContentError(
            f'{where}: "{key}" must be a whole number, got {_show(value)}'
        )
    if value < 0:
        raise ContentError(f'{where}: "{key}" must not be negative, got {value}')
    return value


def _get(entry: dict[str, object], key: str, where: str) -> object:
    """Return entry[key], raising ContentError if the key is missing."""
    if key not in entry:
        raise ContentError(f'{where}: missing "{key}"')
    return entry[key]


def _is_whole_number(value: object) -> TypeGuard[int]:
    """Whether value is a JSON whole number. Python counts true and false as
    ints, but they are not numbers here; 30.0 is a float, so not one either."""
    return isinstance(value, int) and not isinstance(value, bool)


# --- Wording the messages -----------------------------------------------------


def _where(path: Path, number: int, id_: str | None) -> str:
    """Name an entry: the file, its number counting from 1, and its id if known."""
    if id_ is None:
        return f"{path}: entry {number}"
    return f"{path}: entry {number} (id {_show(id_)})"


def _show(value: object) -> str:
    """Show a value as it is written in JSON, cut short if it is long."""
    try:
        text = json.dumps(value, ensure_ascii=False)
    except RecursionError:
        # On Python 3.15, json.dumps gives up at a shallower depth than
        # json.loads, so a list or object Python could read may be too deep
        # to write back out. Its brackets are as much as a message needs.
        text = "[...]" if isinstance(value, list) else "{...}"
    if len(text) > _MAX_SHOWN:
        text = text[: _MAX_SHOWN - 3] + "..."
    return text
