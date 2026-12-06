# outpost/ui.py
"""Text screens and command parsing for Outpost.

Implements the "ui.py" section of CONTRACTS.md, including the points decided
before the ui session.

This is the only module allowed to print or read input, and only show() and
ask() do either. render() and parse_command() just turn values into text and
text into values, so they can be tested without a console.

render() lays the screen out like this. Lines are joined with newlines, with
no newline at the end, and the Log section appears only when there are log
lines:

    Day 3 (spring)

    Resources
      Food: 27

    Colonists
      Ava: health 100, hunger 20, mood 70
      Ben: dead

    Log
      Not enough food for everyone today.

Imports only models and clock from the project.
"""

from collections.abc import Sequence

from outpost import clock
from outpost.models import Colonist, Content, Order, World

PROMPT = "> "
HELP_TEXT = "Commands: Enter or e = end the day, s = save, q = quit"

_INDENT = "  "  # in front of every line inside a section
_EMPTY = "(none)"  # what an empty Resources or Colonists section shows


# --- Screens ------------------------------------------------------------------


def render(world: World, content: Content, log: Sequence[str]) -> str:
    """Return the whole screen as text, laid out as in this module's docstring.

    Resources are named from `content`, falling back to the id. A colonist
    whose `alive` is False shows as "dead", whatever their health says. A
    ValueError from clock.season_of (day below 1) is not caught.
    """
    header = f"Day {world.date.day} ({clock.season_of(world.date)})"
    resources = [
        f"{_resource_name(resource_id, content)}: {amount}"
        for resource_id, amount in world.resources.items()
    ]
    colonists = [_colonist_text(colonist) for colonist in world.colonists]
    log_lines = list(log)

    lines = [header]
    lines += _section("Resources", resources or [_EMPTY])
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


def _colonist_text(colonist: Colonist) -> str:
    """Return a colonist's line without its indent, e.g. "Ben: dead"."""
    if not colonist.alive:
        return f"{colonist.name}: dead"
    return (
        f"{colonist.name}: health {colonist.health}, "
        f"hunger {colonist.hunger}, mood {colonist.mood}"
    )


# --- Commands -----------------------------------------------------------------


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