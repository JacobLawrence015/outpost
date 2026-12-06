# outpost/setup.py
"""Setup: build a new game's first world, and fit a loaded world to the data.

Implements the "setup.py (session 15)" section of CONTRACTS.md. new_world
moved here from engine.py, so what the "engine.py" section and its
"Decided" lines say about new_world still applies to it.
"""

from collections.abc import Sequence
from dataclasses import replace

from outpost.models import (
    Building,
    Colonist,
    Content,
    Date,
    SaveFileError,
    World,
)

START_HEALTH = 100  # a new colonist's health
START_HUNGER = 0  # a new colonist's hunger (0 is full)
START_MOOD = 70  # a new colonist's mood

_MISMATCH = "the save doesn't match the data"  # starts every fit_world error


def new_world(content: Content, seed: int, colonist_names: Sequence[str]) -> World:
    """Return the first world of a new game.

    Day 1 and the given seed; every resource in content.resources at its
    start_amount, in content order; one living colonist per name, in order,
    with ids c1, c2, ... and the START_ stats; start_count buildings of each
    type, in content.buildings order, with ids b1, b2, ... carrying on across
    types. The names may be empty.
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
    # One entry per building to build, so numbering them afterwards carries
    # the ids on across types.
    type_ids = [
        type_id
        for type_id, definition in content.buildings.items()
        for _ in range(definition.start_count)
    ]
    buildings = tuple(
        Building(id=f"b{number}", type_id=type_id)
        for number, type_id in enumerate(type_ids, start=1)
    )
    return World(
        seed=seed,
        date=Date(day=1),
        resources=resources,
        colonists=colonists,
        buildings=buildings,
    )


def fit_world(world: World, content: Content) -> World:
    """Return a new world: the loaded one made to match the data.

    Raises SaveFileError naming the first mismatch only: resources are
    checked in the world's order, then buildings in the world's order.
    The input world is never modified.
    """
    for resource_id in world.resources:
        if resource_id not in content.resources:
            raise SaveFileError(
                f'{_MISMATCH}: resource "{resource_id}" isn\'t in resources.json'
            )
    for building in world.buildings:
        if building.type_id not in content.buildings:
            raise SaveFileError(
                f'{_MISMATCH}: building "{building.id}" has type '
                f'"{building.type_id}", which isn\'t in buildings.json'
            )
    resources = dict(world.resources)  # a new dict: never write into world's
    for resource_id in content.resources:
        if resource_id not in resources:
            resources[resource_id] = 0
    return replace(world, resources=resources)
