# tests/helpers.py
"""Shared test builders: make models.py values by hand, in one line.

Implements the "tests/helpers.py: shared test builders" section of
CONTRACTS.md.

Test files import them like this:

    from tests.helpers import make_colonist, make_content, make_world

Rules this file keeps:
- It never reads files. Every value is built by hand, so tests don't depend
  on what is in data/.
- No two calls share a resources dict, so one test can't leak into another.
- It doesn't check values, just like models.py, so a test can build an odd
  case on purpose (health 0 but still alive, day 0, ...).
"""

from collections.abc import Iterable, Mapping

from outpost.models import Building, Colonist, Content, Date, ResourceDef, World


def make_colonist(
    id: str = "c1",
    name: str = "Ava",
    health: int = 100,
    hunger: int = 0,
    mood: int = 70,
    alive: bool = True,
) -> Colonist:
    """Return a Colonist. By default: c1 Ava, healthy, full, mood 70, alive."""
    return Colonist(
        id=id, name=name, health=health, hunger=hunger, mood=mood, alive=alive
    )


def make_world(
    seed: int = 1,
    day: int = 1,
    resources: Mapping[str, int] | None = None,
    colonists: Iterable[Colonist] | None = None,
    buildings: Iterable[Building] = (),
) -> World:
    """Return a World.

    None means "use the default": resources {"food": 30}, and three
    colonists with make_colonist's defaults: c1 Ava, c2 Ben and c3 Cleo.
    Empty means empty: resources={} gives no resources at all (not even
    food), and colonists=() gives no colonists.

    resources is always copied into a new dict, and colonists and buildings
    are turned into tuples, so passing lists is fine.
    """
    if resources is None:
        resources = {"food": 30}
    if colonists is None:
        colonists = (
            make_colonist(id="c1", name="Ava"),
            make_colonist(id="c2", name="Ben"),
            make_colonist(id="c3", name="Cleo"),
        )
    return World(
        seed=seed,
        date=Date(day=day),
        resources=dict(resources),
        colonists=tuple(colonists),
        buildings=tuple(buildings),
    )


def make_content() -> Content:
    """Return Content with one resource: food, named "Food", start amount 30."""
    return Content(
        resources={"food": ResourceDef(id="food", name="Food", start_amount=30)}
    )