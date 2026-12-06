# outpost/content.py
"""Load and validate the game content in a data folder.

Implements the "content.py" section of CONTRACTS.md.

load_content(data_dir) reads data_dir/resources.json and returns a Content.
Anything wrong with the file raises ContentError. Every message starts with
the file's path. For a problem inside one entry it then names the entry:
entries are numbered from 1 in file order, and the entry's id is added once
the id itself has been checked. Messages are complete sentences that can be
shown to the player as they are, for example:

    data/resources.json: entry 2 (id "water"): missing "start_amount"

The file is read as UTF-8. A UTF-8 byte order mark, which some Windows
editors add, is allowed.

Keeps no state and reads nothing outside data_dir. Imports only models.
"""

import json
from pathlib import Path

from outpost.models import Content, ContentError, ResourceDef

_RESOURCES_FILE = "resources.json"
_MAX_SHOWN = 40  # longest bad value quoted back in a message, in characters


def load_content(data_dir: Path) -> Content:
    """Load and check the content files in data_dir. Raises ContentError."""
    path = data_dir / _RESOURCES_FILE
    return Content(resources=_parse_resources(path, _read_list(path)))


# --- Reading the file ---------------------------------------------------------


def _read_list(path: Path) -> list[object]:
    """Read a JSON file whose top level must be a list, and return the list."""
    try:
        text = path.read_text(encoding="utf-8-sig")  # "-sig" allows a BOM
    except FileNotFoundError as exc:
        raise ContentError(f"{path}: file not found") from exc
    except UnicodeDecodeError as exc:
        raise ContentError(
            f"{path}: the file is not UTF-8 text; save it with UTF-8 encoding"
        ) from exc
    except OSError as exc:  # no permission, a folder with this name, ...
        reason = exc.strerror or str(exc)
        raise ContentError(f"{path}: could not read the file ({reason})") from exc

    try:
        data = json.loads(text)
    except ValueError as exc:  # json.JSONDecodeError is a kind of ValueError
        raise ContentError(f"{path}: invalid JSON: {exc}") from exc

    if not isinstance(data, list):
        raise ContentError(
            f"{path}: the file must hold a list [...] of resources, got {_show(data)}"
        )
    return data


# --- Checking the entries -----------------------------------------------------


def _parse_resources(path: Path, entries: list[object]) -> dict[str, ResourceDef]:
    """Check every entry and return the resources keyed by id, in file order."""
    resources: dict[str, ResourceDef] = {}
    first_used_by: dict[str, int] = {}  # id -> number of the entry that used it
    for number, entry in enumerate(entries, start=1):
        resource = _parse_resource(path, number, entry)
        if resource.id in first_used_by:
            raise ContentError(
                f"{_where(path, number, resource.id)}: duplicate id, "
                f"already used by entry {first_used_by[resource.id]}"
            )
        first_used_by[resource.id] = number
        resources[resource.id] = resource
    return resources


def _parse_resource(path: Path, number: int, entry: object) -> ResourceDef:
    """Check one entry and return it as a ResourceDef. Extra keys are ignored."""
    where = _where(path, number, None)
    if not isinstance(entry, dict):
        raise ContentError(f"{where}: must be an object {{...}}, got {_show(entry)}")
    id_ = _get_str(entry, "id", where)
    where = _where(path, number, id_)  # from here on, messages give the id
    name = _get_str(entry, "name", where)
    start_amount = _get_int(entry, "start_amount", where)
    if start_amount < 0:
        raise ContentError(
            f'{where}: "start_amount" must not be negative, got {start_amount}'
        )
    return ResourceDef(id=id_, name=name, start_amount=start_amount)


def _get_str(entry: dict[str, object], key: str, where: str) -> str:
    """Return entry[key], which must be present and a string."""
    value = _get(entry, key, where)
    if not isinstance(value, str):
        raise ContentError(f'{where}: "{key}" must be a string, got {_show(value)}')
    return value


def _get_int(entry: dict[str, object], key: str, where: str) -> int:
    """Return entry[key], which must be present and a whole number."""
    value = _get(entry, key, where)
    # bool is a kind of int in Python, but true/false is not an amount here
    if not isinstance(value, int) or isinstance(value, bool):
        raise ContentError(
            f'{where}: "{key}" must be a whole number, got {_show(value)}'
        )
    return value


def _get(entry: dict[str, object], key: str, where: str) -> object:
    """Return entry[key], raising ContentError if the key is missing."""
    if key not in entry:
        raise ContentError(f'{where}: missing "{key}"')
    return entry[key]


# --- Wording the messages -----------------------------------------------------


def _where(path: Path, number: int, id_: str | None) -> str:
    """Name an entry: the file, its number counting from 1, and its id if known."""
    if id_ is None:
        return f"{path}: entry {number}"
    return f"{path}: entry {number} (id {_show(id_)})"


def _show(value: object) -> str:
    """Show a value as it is written in JSON, cut short if it is long."""
    text = json.dumps(value, ensure_ascii=False)
    if len(text) > _MAX_SHOWN:
        text = text[: _MAX_SHOWN - 3] + "..."
    return text