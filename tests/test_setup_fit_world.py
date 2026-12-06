# tests/test_setup_fit_world.py
"""Tests for setup.fit_world.

Implements the fit_world part of "Tests must cover" in the "setup.py
(session 15)" section of CONTRACTS.md, plus the error order and the
building message decided in that session. Dicts compare equal whatever
their order, so order is checked by comparing lists of items.
"""

import copy
from dataclasses import replace

import pytest

from outpost import setup
from outpost.models import (
    Building,
    BuildingDef,
    Content,
    ResourceDef,
    SaveFileError,
    World,
)
from tests.helpers import make_colonist, make_content, make_world


def content_of(
    resources: dict[str, int], buildings: dict[str, int] | None = None
) -> Content:
    """Content with these resources (id -> start_amount) and building types
    (id -> start_count), in the order given."""
    return Content(
        resources={
            resource_id: ResourceDef(
                id=resource_id, name=resource_id.title(), start_amount=amount
            )
            for resource_id, amount in resources.items()
        },
        buildings={
            type_id: BuildingDef(
                id=type_id,
                name=type_id.title(),
                produces={},
                upkeep={},
                start_count=count,
            )
            for type_id, count in (buildings or {}).items()
        },
    )


def fit_content() -> Content:
    """Food, power, water and metal, in that order, and two building types."""
    return content_of(
        {"food": 30, "power": 20, "water": 40, "metal": 12},
        {"hydroponics": 1, "habitat": 1},
    )


def loaded_world(
    resources: dict[str, int],
    buildings: tuple[Building, ...] = (
        Building(id="b1", type_id="hydroponics"),
        Building(id="b2", type_id="habitat"),
    ),
) -> World:
    """A world as if loaded from a save: seed 99, day 12, one colonist dead."""
    return make_world(
        seed=99,
        day=12,
        resources=resources,
        colonists=(
            make_colonist(id="c1", name="Ava", hunger=40, mood=55),
            make_colonist(id="c2", name="Ben", health=0, alive=False),
        ),
        buildings=buildings,
    )


# --- Fitting ------------------------------------------------------------------


def test_fit_world_gives_an_equal_world_back_when_it_already_matches() -> None:
    world = loaded_world({"metal": 3, "food": 12, "power": 0, "water": 5})
    fitted = setup.fit_world(world, fit_content())
    assert fitted == world
    assert list(fitted.resources.items()) == list(world.resources.items())
    assert fitted is not world


def test_fit_world_adds_one_missing_resource_at_0_at_the_end() -> None:
    # food is first in the content but goes after the world's own resources.
    world = loaded_world({"power": 7, "water": 5, "metal": 3})
    fitted = setup.fit_world(world, fit_content())
    expected = [("power", 7), ("water", 5), ("metal", 3), ("food", 0)]
    assert list(fitted.resources.items()) == expected
    assert fitted == replace(world, resources=dict(expected))


def test_fit_world_adds_several_missing_resources_in_content_order() -> None:
    # The world's own order (water before food) is kept, then power and
    # metal follow in content order.
    world = loaded_world({"water": 5, "food": 12})
    fitted = setup.fit_world(world, fit_content())
    expected = [("water", 5), ("food", 12), ("power", 0), ("metal", 0)]
    assert list(fitted.resources.items()) == expected
    assert fitted == replace(world, resources=dict(expected))


def test_fit_world_copes_with_a_world_with_no_colonists_or_buildings() -> None:
    world = make_world(resources={}, colonists=())
    fitted = setup.fit_world(world, make_content())
    assert fitted == replace(world, resources={"food": 0})


def test_fit_world_leaves_the_input_untouched() -> None:
    world = loaded_world({"water": 5, "food": 12})
    content = fit_content()
    world_before = copy.deepcopy(world)
    content_before = copy.deepcopy(content)
    setup.fit_world(world, content)
    assert world == world_before
    assert list(world.resources.items()) == list(world_before.resources.items())
    assert content == content_before


# --- Refusing a save that doesn't match ---------------------------------------


def test_fit_world_raises_for_a_resource_the_data_does_not_define() -> None:
    # water and oxygen are both unknown: the first in the world's order is named.
    world = loaded_world({"food": 12, "water": 5, "oxygen": 2})
    content = content_of({"food": 30}, {"hydroponics": 1, "habitat": 1})
    with pytest.raises(SaveFileError) as caught:
        setup.fit_world(world, content)
    assert str(caught.value) == (
        "the save doesn't match the data: resource \"water\" isn't in resources.json"
    )


def test_fit_world_raises_for_a_building_type_the_data_does_not_define() -> None:
    # greenhouse and mine are both unknown: the first building is named.
    buildings = (
        Building(id="b1", type_id="hydroponics"),
        Building(id="b2", type_id="greenhouse"),
        Building(id="b3", type_id="mine"),
    )
    with pytest.raises(SaveFileError) as caught:
        setup.fit_world(loaded_world({"food": 12}, buildings), fit_content())
    assert str(caught.value) == (
        "the save doesn't match the data: building \"b2\" has type "
        "\"greenhouse\", which isn't in buildings.json"
    )


def test_fit_world_names_an_unknown_resource_before_an_unknown_building() -> None:
    world = loaded_world({"oxygen": 2}, (Building(id="b1", type_id="greenhouse"),))
    with pytest.raises(SaveFileError, match='resource "oxygen"'):
        setup.fit_world(world, fit_content())
