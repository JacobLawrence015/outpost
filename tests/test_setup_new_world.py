# tests/test_setup_new_world.py
"""Tests for setup.new_world, the starting stats and setup.py's edges.

Implements the new_world and starting-building parts of "Tests must cover"
in the "setup.py (session 15)" section of CONTRACTS.md. The new_world tests
moved here from tests/test_engine_new_world.py. fit_world's tests are in
tests/test_setup_fit_world.py. Dicts compare equal whatever their order, so
order is checked by comparing lists of items.
"""

import ast
import copy
from pathlib import Path

from outpost import engine, setup
from outpost.models import (
    Building,
    BuildingDef,
    Colonist,
    Content,
    Date,
    ResourceDef,
)
from tests.helpers import make_content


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


# --- What moved from engine, and setup's own edges ----------------------------


def test_starting_stats_are_the_contract_values() -> None:
    assert setup.START_HEALTH == 100
    assert setup.START_HUNGER == 0
    assert setup.START_MOOD == 70


def test_engine_no_longer_has_new_world_or_the_starting_stats() -> None:
    # Moved with no re-export, so nothing can still reach them through engine.
    for name in ("new_world", "START_HEALTH", "START_HUNGER", "START_MOOD"):
        assert not hasattr(engine, name), f"engine.{name} still exists"


def test_setup_imports_only_models_from_the_project_and_no_random() -> None:
    tree = ast.parse(Path(setup.__file__).read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module == "outpost":
            imported.update(f"outpost.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    project = {name for name in imported if name.split(".")[0] == "outpost"}
    assert project == {"outpost.models"}
    assert "random" not in imported


# --- Day, seed, resources and colonists ---------------------------------------


def test_new_world_is_day_1_with_the_given_seed() -> None:
    world = setup.new_world(make_content(), 4242, ["Ava"])
    assert world.date == Date(day=1)
    assert world.seed == 4242


def test_new_world_resources_are_start_amounts_in_content_order() -> None:
    content = content_of({"water": 40, "food": 30, "metal": 12})
    world = setup.new_world(content, 1, ["Ava"])
    assert list(world.resources.items()) == [
        ("water", 40),
        ("food", 30),
        ("metal", 12),
    ]


def test_new_world_makes_one_living_colonist_per_name_in_order() -> None:
    world = setup.new_world(make_content(), 1, ["Ava", "Ben", "Cleo"])
    assert world.colonists == tuple(
        Colonist(
            id=colonist_id,
            name=name,
            health=setup.START_HEALTH,
            hunger=setup.START_HUNGER,
            mood=setup.START_MOOD,
            alive=True,
        )
        for colonist_id, name in [("c1", "Ava"), ("c2", "Ben"), ("c3", "Cleo")]
    )


def test_new_world_ids_keep_counting_past_nine() -> None:
    names = [f"Colonist {number}" for number in range(1, 13)]
    world = setup.new_world(make_content(), 1, names)
    assert [c.id for c in world.colonists] == [f"c{n}" for n in range(1, 13)]
    assert [c.name for c in world.colonists] == names


def test_new_world_gives_duplicate_names_different_ids() -> None:
    world = setup.new_world(make_content(), 1, ["Ava", "Ava"])
    assert [(c.id, c.name) for c in world.colonists] == [("c1", "Ava"), ("c2", "Ava")]


def test_new_world_with_no_names_has_no_colonists() -> None:
    world = setup.new_world(make_content(), 1, [])
    assert world.colonists == ()
    assert world.resources == {"food": 30}


def test_new_world_with_no_resources_in_content() -> None:
    world = setup.new_world(Content(resources={}), 1, ["Ava"])
    assert world.resources == {}
    assert [c.id for c in world.colonists] == ["c1"]


def test_new_world_holds_tuples_even_when_the_names_are_a_list() -> None:
    content = content_of({"food": 30}, {"habitat": 2})
    world = setup.new_world(content, 1, ["Ava", "Ben"])
    assert type(world.colonists) is tuple
    assert type(world.buildings) is tuple


def test_new_world_is_the_same_for_a_list_or_a_tuple_of_names() -> None:
    from_list = setup.new_world(make_content(), 7, ["Ava", "Ben"])
    from_tuple = setup.new_world(make_content(), 7, ("Ava", "Ben"))
    assert from_list == from_tuple


def test_new_world_does_not_modify_the_content() -> None:
    content = content_of({"water": 40, "food": 30}, {"habitat": 1, "workshop": 2})
    before = copy.deepcopy(content)
    setup.new_world(content, 1, ["Ava"])
    assert content == before
    assert list(content.resources) == list(before.resources)
    assert list(content.buildings) == list(before.buildings)


# --- Starting buildings -------------------------------------------------------


def test_new_world_has_no_buildings_when_content_has_no_building_types() -> None:
    world = setup.new_world(make_content(), 1, ["Ava"])
    assert world.buildings == ()


def test_new_world_adds_start_count_buildings_of_each_type_in_content_order() -> None:
    # workshop is first in the content, so its buildings come first. Building
    # ids start at b1 whatever the number of colonists.
    content = content_of({"food": 30}, {"workshop": 2, "habitat": 1})
    world = setup.new_world(content, 1, ["Ava", "Ben", "Cleo"])
    assert world.buildings == (
        Building(id="b1", type_id="workshop"),
        Building(id="b2", type_id="workshop"),
        Building(id="b3", type_id="habitat"),
    )


def test_new_world_skips_a_building_type_with_a_start_count_of_0() -> None:
    content = content_of({"food": 30}, {"habitat": 1, "workshop": 0, "lab": 1})
    world = setup.new_world(content, 1, ["Ava"])
    assert world.buildings == (
        Building(id="b1", type_id="habitat"),
        Building(id="b2", type_id="lab"),
    )


def test_new_world_building_ids_keep_counting_past_nine_across_types() -> None:
    content = content_of({"food": 30}, {"habitat": 9, "workshop": 3})
    world = setup.new_world(content, 1, [])
    assert [b.id for b in world.buildings] == [f"b{n}" for n in range(1, 13)]
    assert world.buildings[8:10] == (
        Building(id="b9", type_id="habitat"),
        Building(id="b10", type_id="workshop"),
    )


def test_new_world_numbers_the_buildings_afresh_on_every_call() -> None:
    content = content_of({"food": 30}, {"habitat": 2})
    first = setup.new_world(content, 1, ["Ava"])
    assert setup.new_world(content, 1, ["Ava"]) == first
