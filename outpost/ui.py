# outpost/ui.py
"""Text screens and command parsing for Outpost.

Implements the "ui.py" section of CONTRACTS.md: the points decided before and
in the ui session, and the "(session 16)" block (the Buildings section and
yes/no answers). The screen layout is the one shown there.

This is the only module allowed to print or read input, and only show() and
ask() do either. render(), parse_command() and parse_yes_no() just turn
values into text and text into values, so they can be tested without a
console.

Imports only models and clock from the project.
"""

from collections import Counter
from collections.abc import Sequence

from outpost import clock
from outpost.models import Colonist, Content, Order, World

PROMPT = "> "
HELP_TEXT = "Commands: Enter or e = end the day, s = save, q = quit"

_INDENT = "  "  # in front of every line inside a section
_EMPTY = "(none)"  # what an empty Resources, Buildings or Colonists section shows


# --- Screens ------------------------------------------------------------------


def render(world: World, content: Content, log: Sequence[str]) -> str:
    """Return the whole screen as text, laid out as in CONTRACTS.md.

    Resources and building types are named from `content`, falling back to
    their ids. A colonist whose `alive` is False shows as "dead", whatever
    their health says. A ValueError from clock.season_of (day below 1) is not
    caught.
    """
    header = f"Day {world.date.day} ({clock.season_of(world.date)})"
    resources = [
        f"{_resource_name(resource_id, content)}: {amount}"
        for resource_id, amount in world.resources.items()
    ]
    buildings = [
        f"{_building_name(type_id, content)}: {count}"
        for type_id, count in _building_counts(world).items()
    ]
    colonists = [_colonist_text(colonist) for colonist in world.colonists]
    log_lines = list(log)

    lines = [header]
    lines += _section("Resources", resources or [_EMPTY])
    lines += _section("Buildings", buildings or [_EMPTY])
    lines += _section("Colonists", colonists or [_EMPTY])
    if log_lines:  # no log leaves the whole section out, rather than "(none)"
        lines += _section("Log", log_lines)
    return "\n".join(lines)


def _section(title: str, body: list[str]) -> list[str]:
    """Return a section's lines: a blank line, the title, then the body indented."""
    return ["", title, *(_INDENT + line for line in body)]


def _resource_name(resource_id: str, content: Content) -> str:
    """Return the resource's name from `content`, or its id if content lacks it."""
    definition = content.resources.get(resource_id)
    return resource_id if definition is None else definition.name


def _building_counts(world: World) -> Counter[str]:
    """Return how many buildings of each type id the world has.

    Counted by type id, so two types that share a name still count apart.
    A Counter keeps the type ids in order of first appearance.
    """
    return Counter(building.type_id for building in world.buildings)


def _building_name(type_id: str, content: Content) -> str:
    """Return the type's name from `content`, or the type id if content lacks it."""
    definition = content.buildings.get(type_id)
    return type_id if definition is None else definition.name


def _colonist_text(colonist: Colonist) -> str:
    """Return a colonist's line without its indent, e.g. "Ben: dead"."""
    if not colonist.alive:
        return f"{colonist.name}: dead"
    return (
        f"{colonist.name}: health {colonist.health}, "
        f"hunger {colonist.hunger}, mood {colonist.mood}"
    )


# --- Commands and yes/no answers ----------------------------------------------


def parse_command(text: str) -> Order | None:
    """Turn a line the player typed into an Order, or None if it isn't one.

    Surrounding whitespace is ignored and case doesn't matter, so a blank
    line ends the day. Unlisted text, such as "end day", gives None.
    """
    match text.strip().lower():
        case "" | "e" | "end" | "end_day":
            return Order(kind="end_day")
        case "s" | "save":
            return Order(kind="save")
        case "q" | "quit":
            return Order(kind="quit")
        case _:
            return None


def parse_yes_no(text: str) -> bool:
    """Return True if the player answered "y" or "yes", otherwise False.

    Surrounding whitespace and case are ignored, as in parse_command. Anything
    else is a no, including a blank line and the "quit" that ask() returns
    once input is closed.
    """
    return text.strip().lower() in ("y", "yes")


# --- Console: the only print and input in Outpost -----------------------------


def show(text: str) -> None:
    """Print `text` followed by a newline."""
    print(text)


def ask(prompt: str) -> str:
    """Print `prompt`, read one line and return it without the newline.

    If input has been closed (EOFError), return "quit" so the game exits
    cleanly. Anything else, such as KeyboardInterrupt from Ctrl+C, is not
    caught.
    """
    try:
        return input(prompt)
    except EOFError:
        return "quit"
