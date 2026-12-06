# tests/test_engine_new_world.py
"""Tests for engine.new_world and the starting stats.

Part of the tests for the "engine.py" section of CONTRACTS.md. The others
are tests/test_engine_apply_changes.py, tests/test_engine_run_day.py and
tests/test_engine_systems.py.
"""

import copy

from outpost import engine
from outpost.models import Content, Date, ResourceDef
from tests.helpers import make_colonist, make_content


def content_water_food_metal() -> Content:
    """Content with three resources, in an order that is not alphabetical."""
    return Content(
        resources={
            "water": ResourceDef(id="water", name="Water", start_amount=12),
            "food": ResourceDef(id="food", name="Food", start_amount=30),
            "metal": ResourceDef(id="metal", name="Metal", start_amount=0),
        }
    )


def test_starting_stats_are_the_contract_values() -> None:
    assert engine.START_HEALTH == 100
    assert engine.START_HUNGER == 0
    assert engine.START_MOOD == 70


def test_new_world_is_day_1_with_the_given_seed() -> None:
    world = engine.new_world(make_content(), 4242, ["Ava"])
    assert world.date == Date(1)
    assert world.seed == 4242


def test_new_world_resources_are_start_amounts_in_content_order() -> None:
    world = engine.new_world(content_water_food_metal(), 1, ["Ava"])
    assert world.resources == {"water": 12, "food": 30, "metal": 0}
    # Dict equality ignores order, so check the order on its own.
    assert list(world.resources) == ["water", "food", "metal"]


def test_new_world_makes_one_living_colonist_per_name_in_order() -> None:
    world = engine.new_world(make_content(), 1, ["Ava", "Ben", "Cleo"])
    assert world.colonists == tuple(
        make_colonist(
            id=colonist_id,
            name=name,
            health=engine.START_HEALTH,
            hunger=engine.START_HUNGER,
            mood=engine.START_MOOD,
            alive=True,
        )
        for colonist_id, name in [("c1", "Ava"), ("c2", "Ben"), ("c3", "Cleo")]
    )


def test_new_world_ids_keep_counting_past_nine() -> None:
    names = [f"Crew {number}" for number in range(1, 13)]
    world = engine.new_world(make_content(), 1, names)
    ids = " ".join(colonist.id for colonist in world.colonists)
    assert ids == "c1 c2 c3 c4 c5 c6 c7 c8 c9 c10 c11 c12"
    assert [colonist.name for colonist in world.colonists] == names


def test_new_world_gives_duplicate_names_different_ids() -> None:
    world = engine.new_world(make_content(), 1, ["Ava", "Ava"])
    assert [(c.id, c.name) for c in world.colonists] == [("c1", "Ava"), ("c2", "Ava")]


def test_new_world_has_no_buildings() -> None:
    world = engine.new_world(make_content(), 1, ["Ava"])
    assert world.buildings == ()


def test_new_world_with_no_names_has_no_colonists() -> None:
    world = engine.new_world(make_content(), 1, [])
    assert world.colonists == ()
    assert world.resources == {"food": 30}
    assert world.date == Date(1)


def test_new_world_with_no_resources_in_content() -> None:
    world = engine.new_world(Content(resources={}), 1, ["Ava"])
    assert world.resources == {}


def test_new_world_holds_tuples_even_when_the_names_are_a_list() -> None:
    world = engine.new_world(make_content(), 1, ["Ava", "Ben"])
    assert type(world.colonists) is tuple
    assert type(world.buildings) is tuple
    assert type(world.resources) is dict


def test_new_world_is_the_same_for_a_list_or_a_tuple_of_names() -> None:
    from_list = engine.new_world(make_content(), 7, ["Ava", "Ben"])
    from_tuple = engine.new_world(make_content(), 7, ("Ava", "Ben"))
    assert from_list == from_tuple
    assert from_list.resources is not from_tuple.resources  # no shared dict


def test_new_world_does_not_modify_the_content() -> None:
    content = content_water_food_metal()
    before = copy.deepcopy(content)
    engine.new_world(content, 1, ["Ava"])
    assert content == before
