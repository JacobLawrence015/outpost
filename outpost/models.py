# outpost/models.py
"""Shared data types for Outpost: the edges every other module fits against.

Implements the "models.py: shared types" section of CONTRACTS.md.

Data only. Every type is a frozen dataclass with no logic beyond what
@dataclass generates, and nothing here checks values: limits such as
"0 to 100" are kept by the code that creates and changes these objects.

Collections inside these types are tuples, except the mappings, which are
plain dicts. Frozen stops a field being reassigned but cannot stop a dict
being changed in place, so treat every dict here as read-only: to change
amounts, build a new dict. Types that hold a dict cannot be hashed.

Imports nothing from the project.
"""

from dataclasses import dataclass, field

# --- Time ---------------------------------------------------------------------


@dataclass(frozen=True)
class Date:
    """A day of game time."""

    day: int  # day number since landing, starting at 1


# --- The world ----------------------------------------------------------------


@dataclass(frozen=True)
class Colonist:
    """One colonist."""

    id: str  # unique in the world, e.g. "c1"
    name: str
    health: int  # 0 to 100
    hunger: int  # 0 to 100; 0 is full, higher is worse
    mood: int  # 0 to 100
    alive: bool


@dataclass(frozen=True)
class Building:
    """One building."""

    id: str  # unique in the world, e.g. "b1"
    type_id: str  # will key into Content.buildings (later)


@dataclass(frozen=True)
class World:
    """The whole state of the game at one moment."""

    seed: int
    date: Date
    resources: dict[str, int]  # resource id -> amount, never negative; read-only
    colonists: tuple[Colonist, ...]
    buildings: tuple[Building, ...]


# --- Changes (what systems propose) ------------------------------------------


@dataclass(frozen=True)
class Change:
    """One change a system proposes. The kinds are listed in CONTRACTS.md."""

    kind: str  # one of the kinds in the CONTRACTS.md table
    target: str  # id of the thing changed; "" for log
    field: str  # attribute changed; "" if unused
    amount: int  # signed change; 0 if unused
    reason: str  # why it was proposed; for "log", the text shown to the player
    source: str  # proposing module: "people", "events", ...


# --- Orders (what the player asks for) ---------------------------------------


@dataclass(frozen=True)
class Order:
    """A player order. Only "end_day" ever reaches the engine."""

    kind: str  # v1: "end_day", "save", "quit"
    target: str = ""
    args: tuple[str, ...] = ()


# --- Results ------------------------------------------------------------------


@dataclass(frozen=True)
class DayResult:
    """What engine.run_day returns."""

    world: World  # the world after the day
    # every change handed to apply_changes, in order, skipped ones included
    applied: tuple[Change, ...]
    log: tuple[str, ...]  # lines to show the player, in order


# --- Content definitions (loaded from data files) ----------------------------


@dataclass(frozen=True)
class ResourceDef:
    """One resource as defined in data/resources.json."""

    id: str
    name: str
    start_amount: int


@dataclass(frozen=True)
class BuildingDef:
    """One building type as defined in data/."""

    id: str
    name: str
    produces: dict[str, int]  # resource id -> amount made per day; read-only
    upkeep: dict[str, int]  # resource id -> amount used per day; read-only
    start_count: int  # how many a new colony starts with


@dataclass(frozen=True)
class Content:
    """All game content loaded from data/. Events come later."""

    resources: dict[str, ResourceDef]  # keyed by resource id; read-only
    # keyed by building type id; read-only
    buildings: dict[str, BuildingDef] = field(default_factory=dict)


# --- Errors -------------------------------------------------------------------


class OutpostError(Exception):
    """Base class for every Outpost error."""


class ContentError(OutpostError):
    """Bad content data in data/*.json."""


class ChangeError(OutpostError):
    """A Change that cannot be applied."""


class OrderError(OutpostError):
    """An order that cannot be carried out."""


class SaveFileError(OutpostError):
    """A bad or unreadable save file."""
