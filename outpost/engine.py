# outpost/engine.py
"""Engine: start a new game, run one day, apply changes, check for game over.

Implements the "engine.py" section of CONTRACTS.md, and the steps in
"One day, step by step" in ARCHITECTURE.md.

The engine is the only code that makes a new World from an old one. Systems
propose Change objects; apply_changes checks each one against the change
table in the models.py section of CONTRACTS.md and applies it. Nothing here
modifies its inputs, prints, reads files or keeps state between calls.

Decided here where the contract is silent:
- DayResult.applied lists every change handed to apply_changes, in order,
  including log changes, changes clamped to no effect, and changes skipped
  because their colonist was already dead.
- Every column of the change table is checked: an adjust_resource change
  must have field "", and a log change target "", field "" and amount 0.
  A bad change raises ChangeError even when its colonist is dead.
- "Unknown resource id" means not in world.resources, so apply_changes can
  never add a resource.
- A colonist dies when a health change leaves their health at 0.
- Each system's random generator is seeded with the system's module name
  ("events", "buildings", "people", "economy"). Renaming one changes every
  random outcome for that system, so treat it as a contract change.
- Only an order's kind is checked. Several end_day orders still run one
  day, and target and args on end_day are ignored.
- is_game_over looks only at each colonist's alive flag, never at health,
  so a colonist at health 0 who is still marked alive keeps the game going.

Imports models, clock and the four system modules.
"""

import random
from collections.abc import Sequence
from dataclasses import replace
from types import ModuleType

from outpost import buildings, economy, events, people
from outpost.clock import next_date
from outpost.models import (
    Change,
    ChangeError,
    Colonist,
    Content,
    Date,
    DayResult,
    Order,
    OrderError,
    World,
)

START_HEALTH = 100  # a new colonist's health
START_HUNGER = 0  # a new colonist's hunger (0 is full)
START_MOOD = 70  # a new colonist's mood

# The systems in the order run_day calls them, each with the name that seeds
# its random generator. propose is looked up on the module at call time, so
# tests can swap it for a fake.
_SYSTEMS: tuple[tuple[str, ModuleType], ...] = (
    ("events", events),
    ("buildings", buildings),
    ("people", people),
    ("economy", economy),
)

_END_DAY = "end_day"  # the only order the engine accepts in v1
_COLONIST_FIELDS = ("health", "hunger", "mood")  # what adjust_colonist may change
_STAT_MIN = 0  # colonist stats are clamped to _STAT_MIN.._STAT_MAX
_STAT_MAX = 100


def new_world(content: Content, seed: int, colonist_names: Sequence[str]) -> World:
    """Return the first world of a new game.

    Day 1 and the given seed; every resource in content.resources at its
    start_amount, in content order; one living colonist per name, in order,
    with ids c1, c2, ... and the START_ stats; no buildings. The names may be
    empty.
    """
    resources = {
        resource_id: definition.start_amount
        for resource_id, definition in content.resources.items()
    }
    colonists = tuple(
        Colonist(
            id=f"c{number}",
            name=name,
            health=START_HEALTH,
            hunger=START_HUNGER,
            mood=START_MOOD,
            alive=True,
        )
        for number, name in enumerate(colonist_names, start=1)
    )
    return World(
        seed=seed,
        date=Date(day=1),
        resources=resources,
        colonists=colonists,
        buildings=(),
    )


def make_rng(seed: int, day: int, system_name: str) -> random.Random:
    """Return the random generator for one system on one day.

    It is seeded with the string "<seed>:<day>:<system_name>", so the same
    arguments always give the same sequence.
    """
    return random.Random(f"{seed}:{day}:{system_name}")


def apply_changes(world: World, changes: Sequence[Change]) -> World:
    """Return a new world with the changes applied one at a time, in order.

    The rules are the change table in CONTRACTS.md: a resource is clamped at
    0; a colonist's health, hunger and mood are clamped to 0-100; a colonist
    whose health reaches 0 dies; changes to a dead colonist are skipped; a
    log change leaves the world as it is. The date does not move.

    Raises ChangeError for a change that breaks the table, naming its index
    in `changes` and its source. The input world is never modified.
    """
    resources = dict(world.resources)  # a new dict: never write into world's
    colonists = list(world.colonists)
    position_of = {colonist.id: i for i, colonist in enumerate(colonists)}

    for index, change in enumerate(changes):
        if change.kind == "adjust_resource":
            _check_resource_change(index, change, resources)
            resources[change.target] = max(0, resources[change.target] + change.amount)
        elif change.kind == "adjust_colonist":
            _check_colonist_change(index, change, position_of)
            i = position_of[change.target]
            colonists[i] = _adjust_colonist(colonists[i], change.field, change.amount)
        elif change.kind == "log":
            _check_log_change(index, change)
        else:
            raise _change_error(index, change, f"unknown kind {change.kind!r}")

    return replace(world, resources=resources, colonists=tuple(colonists))


def run_day(world: World, content: Content, orders: Sequence[Order]) -> DayResult:
    """Run one day: the steps in "One day, step by step" in ARCHITECTURE.md.

    Every system sees the same start-of-day world and gets its own random
    generator. Their changes are joined in system order and applied, then
    the date moves on by one day. The input world is never modified.

    Raises OrderError for any order other than end_day, before any system
    runs (no orders at all counts as end_day), and ChangeError from
    apply_changes.
    """
    # 1. Check the orders.
    _check_orders(orders)

    # 2-4. Each system proposes from the start-of-day world with its own
    # generator; the changes are joined in system order and applied.
    changes: list[Change] = []
    for system_name, system in _SYSTEMS:
        rng = make_rng(world.seed, world.date.day, system_name)
        changes.extend(system.propose(world, content, rng))
    changed = apply_changes(world, changes)

    # 5. Move the date on.
    next_world = replace(changed, date=next_date(world.date))

    # 6. Report what happened.
    return DayResult(
        world=next_world,
        applied=tuple(changes),
        log=tuple(change.reason for change in changes if change.kind == "log"),
    )


def is_game_over(world: World) -> bool:
    """Return True when no colonist in world.colonists is alive, else False.

    A world with no colonists counts as over. Only each colonist's alive
    flag is read: the dead stay in world.colonists and simply don't count,
    and nothing else about the world (resources, date, buildings) matters.
    It never raises and never changes the world.
    """
    return not any(colonist.alive for colonist in world.colonists)


# --- Helpers ------------------------------------------------------------------


def _check_orders(orders: Sequence[Order]) -> None:
    """Raise OrderError for any order that is not end_day."""
    for index, order in enumerate(orders):
        if order.kind != _END_DAY:
            raise OrderError(
                f"order at index {index}: the engine only accepts {_END_DAY!r}, "
                f"got {order.kind!r}"
            )


def _check_resource_change(
    index: int, change: Change, resources: dict[str, int]
) -> None:
    """Raise ChangeError unless this adjust_resource change fits the table."""
    if change.target not in resources:
        raise _change_error(index, change, f"unknown resource id {change.target!r}")
    if change.field != "":
        raise _change_error(
            index, change, f"adjust_resource takes field '', got {change.field!r}"
        )


def _check_colonist_change(
    index: int, change: Change, position_of: dict[str, int]
) -> None:
    """Raise ChangeError unless this adjust_colonist change fits the table."""
    if change.target not in position_of:
        raise _change_error(index, change, f"unknown colonist id {change.target!r}")
    if change.field not in _COLONIST_FIELDS:
        raise _change_error(
            index,
            change,
            f"unknown field {change.field!r}; adjust_colonist takes one of "
            f"{_COLONIST_FIELDS}",
        )


def _check_log_change(index: int, change: Change) -> None:
    """Raise ChangeError unless this log change fits the table."""
    if change.target != "" or change.field != "" or change.amount != 0:
        raise _change_error(
            index, change, "a log change takes target '', field '' and amount 0"
        )


def _change_error(index: int, change: Change, problem: str) -> ChangeError:
    """A ChangeError saying what was wrong with a change and where it was."""
    return ChangeError(
        f"bad change at index {index} from {change.source!r}: {problem}. "
        f"The change: {change!r}"
    )


def _adjust_colonist(colonist: Colonist, field: str, amount: int) -> Colonist:
    """Return the colonist after one stat change; a dead colonist is unchanged."""
    if not colonist.alive:
        return colonist
    value = max(_STAT_MIN, min(_STAT_MAX, getattr(colonist, field) + amount))
    adjusted = replace(colonist, **{field: value})
    if field == "health" and value == _STAT_MIN:
        adjusted = replace(adjusted, alive=False)
    return adjusted
