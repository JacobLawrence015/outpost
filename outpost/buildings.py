# outpost/buildings.py
"""Buildings system: each building's daily upkeep and production.

Implements the "buildings.py (system, session 18)" section of CONTRACTS.md.

Like every system, this only proposes changes; engine.apply_changes applies
them. The running store is a private copy of world.resources, so neither the
world nor the content passed in is ever modified.

Imports from the project: models only.
"""

import random
from collections.abc import Mapping

from outpost.models import Building, BuildingDef, Change, Content, ContentError, World

_SOURCE = "buildings"


def propose(world: World, content: Content, rng: random.Random) -> list[Change]:
    """Return the day's upkeep and production changes, then the idle lines.

    rng is taken only to match the other systems: buildings never draws from it.
    """
    store = dict(world.resources)
    changes: list[Change] = []
    idle_lines: list[Change] = []
    for building in world.buildings:
        definition = _definition(building, content)
        short = _first_short(definition.upkeep, store)
        if short is None:
            changes.extend(_run(building, definition, store))
        else:
            idle_lines.append(_idle_line(building, definition, short, content))
    return changes + idle_lines


def _definition(building: Building, content: Content) -> BuildingDef:
    """The building's type from content.buildings; ContentError if unknown."""
    if building.type_id not in content.buildings:
        raise ContentError(
            f"building {building.id!r} has unknown type {building.type_id!r}: "
            "not in content.buildings"
        )
    return content.buildings[building.type_id]


def _first_short(upkeep: Mapping[str, int], store: Mapping[str, int]) -> str | None:
    """The first upkeep resource, in upkeep order, the store can't pay in full."""
    for resource_id, amount in upkeep.items():
        if store.get(resource_id, 0) < amount:
            return resource_id
    return None


def _run(
    building: Building, definition: BuildingDef, store: dict[str, int]
) -> list[Change]:
    """Pay the upkeep, then add the production, updating store as it goes."""
    label = _label(building, definition)
    changes: list[Change] = []
    for resource_id, amount in definition.upkeep.items():
        store[resource_id] = store.get(resource_id, 0) - amount
        changes.append(_adjust(resource_id, -amount, f"{label} upkeep"))
    for resource_id, amount in definition.produces.items():
        store[resource_id] = store.get(resource_id, 0) + amount
        changes.append(_adjust(resource_id, amount, f"{label} production"))
    return changes


def _idle_line(
    building: Building, definition: BuildingDef, resource_id: str, content: Content
) -> Change:
    """The log change for a building that can't pay its upkeep today."""
    resource = content.resources.get(resource_id)
    resource_name = resource.name if resource is not None else resource_id
    text = f"{_label(building, definition)} is idle: not enough {resource_name}."
    return Change(
        kind="log", target="", field="", amount=0, reason=text, source=_SOURCE
    )


def _label(building: Building, definition: BuildingDef) -> str:
    """How idle lines and reasons name a building: "<type name> (<building id>)"."""
    return f"{definition.name} ({building.id})"


def _adjust(resource_id: str, amount: int, reason: str) -> Change:
    """An adjust_resource change from this system."""
    return Change(
        kind="adjust_resource",
        target=resource_id,
        field="",
        amount=amount,
        reason=reason,
        source=_SOURCE,
    )
