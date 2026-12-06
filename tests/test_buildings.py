# tests/test_buildings.py
"""Tests for outpost/buildings.py.

Covers the "buildings.py (system, session 18)" section of CONTRACTS.md, plus
the standard system checks in ARCHITECTURE.md: (a) the world is not modified,
(b) the same world, content and seed give the same changes, (c) a world with
no colonists is handled.

Content is built by hand from BuildingDefs. Their upkeep and produces dicts
are deliberately not in alphabetical order, so code that sorted them would
fail these tests.
"""

import copy
import random
from dataclasses import replace

import pytest

from outpost import buildings
from outpost.models import (
    Building,
    BuildingDef,
    Change,
    Content,
    ContentError,
    ResourceDef,
    World,
)
from tests.helpers import make_world

# --- Builders -----------------------------------------------------------------


def building_type(
    type_id: str,
    name: str,
    produces: dict[str, int] | None = None,
    upkeep: dict[str, int] | None = None,
) -> BuildingDef:
    """A building type. start_count doesn't matter to this system."""
    return BuildingDef(
        id=type_id,
        name=name,
        produces=dict(produces or {}),
        upkeep=dict(upkeep or {}),
        start_count=0,
    )


SOLAR = building_type("solar", "Solar Array", produces={"power": 3})
PUMP = building_type("pump", "Water Pump", produces={"water": 2}, upkeep={"power": 1})
GREENHOUSE = building_type(
    "greenhouse",
    "Greenhouse",
    produces={"food": 3, "air": 1},
    upkeep={"water": 2, "power": 1},
)
REACTOR = building_type(
    "reactor", "Reactor", produces={"power": 9}, upkeep={"uranium": 1}
)
FISH_FARM = building_type(
    "fish_farm", "Fish Farm", produces={"food": 3}, upkeep={"food": 1}
)

# Resource names for idle lines. "uranium" deliberately has none.
RESOURCE_NAMES = {"food": "Food", "water": "Water", "power": "Power"}


def every_type() -> Content:
    """Content with the RESOURCE_NAMES resources and every test building type."""
    resources = {
        resource_id: ResourceDef(id=resource_id, name=name, start_amount=0)
        for resource_id, name in RESOURCE_NAMES.items()
    }
    types = (SOLAR, PUMP, GREENHOUSE, REACTOR, FISH_FARM)
    return Content(
        resources=resources,
        buildings={definition.id: definition for definition in types},
    )


def world_with(resources: dict[str, int], *type_ids: str) -> World:
    """make_world()'s colonists, these resources, and one building per type id,
    in order, with ids b1, b2, ..."""
    built = tuple(
        Building(id=f"b{number}", type_id=type_id)
        for number, type_id in enumerate(type_ids, start=1)
    )
    return make_world(resources=resources, buildings=built)


def propose(world: World) -> list[Change]:
    """buildings.propose with every test building type and a fixed generator."""
    return buildings.propose(world, every_type(), random.Random(1))


def pays(resource_id: str, amount: int, building: str) -> Change:
    """The upkeep change for amount of a resource; building is "<name> (<id>)"."""
    return Change(
        kind="adjust_resource",
        target=resource_id,
        field="",
        amount=-amount,
        reason=f"{building} upkeep",
        source="buildings",
    )


def makes(resource_id: str, amount: int, building: str) -> Change:
    """The production change for amount of a resource."""
    return Change(
        kind="adjust_resource",
        target=resource_id,
        field="",
        amount=amount,
        reason=f"{building} production",
        source="buildings",
    )


def idle(text: str) -> Change:
    """An idle line: a log change whose reason is the text the player sees."""
    return Change(
        kind="log", target="", field="", amount=0, reason=text, source="buildings"
    )


def greenhouse_runs(building_id: str) -> list[Change]:
    """A greenhouse's changes on a day it runs."""
    label = f"Greenhouse ({building_id})"
    return [
        pays("water", 2, label),
        pays("power", 1, label),
        makes("food", 3, label),
        makes("air", 1, label),
    ]


def chain_world() -> World:
    """The solar array (b1) powers the pump (b2); the pump's water and the
    leftover power run the greenhouse (b3), which uses the last of the water."""
    resources = {"food": 0, "air": 0, "water": 0, "power": 0}
    return world_with(resources, "solar", "pump", "greenhouse")


CHAIN_CHANGES = [
    makes("power", 3, "Solar Array (b1)"),
    pays("power", 1, "Water Pump (b2)"),
    makes("water", 2, "Water Pump (b2)"),
    *greenhouse_runs("b3"),
]

# --- One building -------------------------------------------------------------


def test_no_buildings_gives_no_changes() -> None:
    # Keyword arguments pin the parameter names given in the contract.
    changes = buildings.propose(
        world=make_world(), content=every_type(), rng=random.Random(1)
    )
    assert changes == []


def test_a_building_with_no_upkeep_just_produces() -> None:
    changes = propose(world_with({"power": 0}, "solar"))
    assert changes == [makes("power", 3, "Solar Array (b1)")]
    assert type(changes) is list


def test_a_building_pays_its_upkeep_then_produces_each_in_dict_order() -> None:
    world = world_with({"food": 0, "air": 0, "water": 10, "power": 10}, "greenhouse")
    assert propose(world) == [
        pays("water", 2, "Greenhouse (b1)"),
        pays("power", 1, "Greenhouse (b1)"),
        makes("food", 3, "Greenhouse (b1)"),
        makes("air", 1, "Greenhouse (b1)"),
    ]


def test_holding_exactly_the_upkeep_is_enough() -> None:
    world = world_with({"food": 0, "air": 0, "water": 2, "power": 1}, "greenhouse")
    assert propose(world) == greenhouse_runs("b1")


def test_a_building_short_of_any_upkeep_is_idle_and_uses_nothing() -> None:
    # Enough water but no power: not even the water is used.
    world = world_with({"food": 0, "air": 0, "water": 10, "power": 0}, "greenhouse")
    assert propose(world) == [idle("Greenhouse (b1) is idle: not enough Power.")]


def test_the_idle_line_names_the_first_short_upkeep_resource() -> None:
    world = world_with({"food": 0, "air": 0, "water": 0, "power": 0}, "greenhouse")
    assert propose(world) == [idle("Greenhouse (b1) is idle: not enough Water.")]


def test_a_building_cannot_pay_its_upkeep_from_its_own_output() -> None:
    # The feed must be in the store before the day's catch comes in.
    assert propose(world_with({"food": 0}, "fish_farm")) == [
        idle("Fish Farm (b1) is idle: not enough Food.")
    ]
    assert propose(world_with({"food": 1}, "fish_farm")) == [
        pays("food", 1, "Fish Farm (b1)"),
        makes("food", 3, "Fish Farm (b1)"),
    ]


def test_a_resource_missing_from_the_world_counts_as_0() -> None:
    world = world_with({"food": 0, "air": 0, "power": 10}, "greenhouse")  # no water
    assert propose(world) == [idle("Greenhouse (b1) is idle: not enough Water.")]


def test_a_resource_with_no_content_name_is_named_by_its_id() -> None:
    world = world_with({"power": 0, "uranium": 0}, "reactor")
    assert propose(world) == [idle("Reactor (b1) is idle: not enough uranium.")]


def test_an_unknown_building_type_raises_content_error_naming_it() -> None:
    world = world_with({"power": 0}, "solar", "mine")
    with pytest.raises(ContentError) as caught:
        propose(world)
    assert "'b2'" in str(caught.value)
    assert "'mine'" in str(caught.value)


# --- Several buildings --------------------------------------------------------


def test_one_buildings_output_pays_a_later_buildings_upkeep() -> None:
    assert propose(chain_world()) == CHAIN_CHANGES


def test_two_buildings_short_of_the_same_resource_first_runs_second_idles() -> None:
    world = world_with({"water": 0, "power": 1}, "pump", "pump")
    assert propose(world) == [
        pays("power", 1, "Water Pump (b1)"),
        makes("water", 2, "Water Pump (b1)"),
        idle("Water Pump (b2) is idle: not enough Power."),
    ]


def test_an_idle_building_leaves_what_it_could_pay_for_later_buildings() -> None:
    # The first greenhouse has the water but no power, so the water is still
    # there once the solar array has made power for the second greenhouse.
    resources = {"food": 0, "air": 0, "water": 2, "power": 0}
    world = world_with(resources, "greenhouse", "solar", "greenhouse")
    assert propose(world) == [
        makes("power", 3, "Solar Array (b2)"),
        *greenhouse_runs("b3"),
        idle("Greenhouse (b1) is idle: not enough Power."),
    ]


def test_idle_lines_come_after_every_resource_change_in_building_order() -> None:
    # The pump (b1) acts before the solar array (b2) has made any power.
    resources = {"food": 0, "air": 0, "water": 0, "power": 0}
    world = world_with(resources, "pump", "solar", "greenhouse")
    assert propose(world) == [
        makes("power", 3, "Solar Array (b2)"),
        idle("Water Pump (b1) is idle: not enough Power."),
        idle("Greenhouse (b3) is idle: not enough Water."),
    ]


# --- Standard system checks (ARCHITECTURE.md) ---------------------------------


def test_does_not_modify_world_or_content() -> None:
    world = chain_world()
    content = every_type()
    world_before = copy.deepcopy(world)
    content_before = copy.deepcopy(content)
    buildings.propose(world, content, random.Random(1))
    assert world == world_before
    assert content == content_before


def test_same_world_content_and_seed_give_same_changes() -> None:
    world = chain_world()
    content = every_type()
    first = buildings.propose(world, content, random.Random(42))
    second = buildings.propose(world, content, random.Random(42))
    assert first == second == CHAIN_CHANGES
    assert first is not second  # a new list on every call


def test_never_draws_from_rng() -> None:
    rng = random.Random(42)
    state = rng.getstate()
    buildings.propose(chain_world(), every_type(), rng)
    assert rng.getstate() == state


def test_works_the_same_in_a_world_with_no_colonists() -> None:
    world = replace(chain_world(), colonists=())
    assert propose(world) == CHAIN_CHANGES
