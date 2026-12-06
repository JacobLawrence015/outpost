# tests/test_engine_apply_changes.py
"""Tests for engine.apply_changes: each change kind, clamping, death, ChangeError.

Part of the tests for the "engine.py" section of CONTRACTS.md. The rules
they check are the change table in the models.py section.
"""

import copy
from dataclasses import replace

import pytest

from outpost import engine
from outpost.models import Building, Change, ChangeError, Date
from tests.helpers import make_colonist, make_world


def change(
    kind: str,
    target: str = "",
    field: str = "",
    amount: int = 0,
    reason: str = "test",
    source: str = "test",
) -> Change:
    """A Change in one line. With only a kind of "log", a valid log change."""
    return Change(kind, target, field, amount, reason, source)


def resource_change(target: str, amount: int, field: str = "") -> Change:
    """An adjust_resource change."""
    return change("adjust_resource", target, field, amount)


def colonist_change(target: str, field: str, amount: int) -> Change:
    """An adjust_colonist change."""
    return change("adjust_colonist", target, field, amount)


# --- Each change kind ---------------------------------------------------------


@pytest.mark.parametrize("amount, expected", [(-4, 26), (4, 34), (0, 30)])
def test_adjust_resource_changes_that_resource_only(amount: int, expected: int) -> None:
    ava = make_colonist()
    world = make_world(resources={"water": 5, "food": 30}, colonists=[ava])
    after = engine.apply_changes(world, [resource_change("food", amount)])
    assert after.resources == {"water": 5, "food": expected}
    assert list(after.resources) == ["water", "food"]  # order kept
    assert after.colonists == (ava,)


@pytest.mark.parametrize("field", ["health", "hunger", "mood"])
@pytest.mark.parametrize("amount", [7, -7])
def test_adjust_colonist_changes_that_field_only(field: str, amount: int) -> None:
    ava = make_colonist(id="c1", name="Ava", health=50, hunger=50, mood=50)
    ben = make_colonist(id="c2", name="Ben", health=50, hunger=50, mood=50)
    world = make_world(resources={"food": 30}, colonists=[ava, ben])
    after = engine.apply_changes(world, [colonist_change("c2", field, amount)])
    assert after.colonists == (ava, replace(ben, **{field: 50 + amount}))
    assert after.resources == {"food": 30}


def test_log_change_leaves_the_world_unchanged() -> None:
    world = make_world()
    after = engine.apply_changes(world, [change("log", reason="A dust storm.")])
    assert after == world


# --- A new world; the input untouched -------------------------------------------


def test_apply_changes_returns_a_new_world_and_leaves_the_input_untouched() -> None:
    world = make_world(resources={"food": 30}, colonists=[make_colonist(health=10)])
    before = copy.deepcopy(world)
    changes = [
        resource_change("food", -5),
        colonist_change("c1", "health", -10),
        change("log"),
    ]
    after = engine.apply_changes(world, changes)
    assert world == before
    assert after != world
    assert after.resources is not world.resources


def test_no_changes_give_an_equal_world_with_its_own_resources_dict() -> None:
    world = make_world()
    after = engine.apply_changes(world, [])
    assert after == world
    assert after is not world
    assert after.resources is not world.resources


def test_apply_changes_keeps_the_date_seed_and_buildings() -> None:
    farm = Building(id="b1", type_id="farm")
    world = make_world(seed=9, day=17, buildings=[farm])
    after = engine.apply_changes(world, [resource_change("food", 1)])
    assert after.date == Date(17)
    assert after.seed == 9
    assert after.buildings == (farm,)


def test_changes_apply_one_at_a_time() -> None:
    world = make_world(resources={"food": 1}, colonists=[make_colonist(hunger=10)])
    changes = (  # a tuple works as well as a list
        resource_change("food", 3),  # 1 + 3 = 4
        resource_change("food", -4),  # then 4 - 4 = 0 (taking 4 first would raise)
        colonist_change("c1", "hunger", -30),  # 10 - 30 is clamped to 0
        colonist_change("c1", "hunger", 20),  # then 0 + 20 = 20 (not 0)
    )
    after = engine.apply_changes(world, changes)
    assert after.resources == {"food": 0}
    assert after.colonists[0].hunger == 20


# --- Clamping -------------------------------------------------------------------


def test_resource_has_no_upper_limit() -> None:
    world = make_world(resources={"food": 30})
    after = engine.apply_changes(world, [resource_change("food", 1000)])
    assert after.resources == {"food": 1030}


@pytest.mark.parametrize("field", ["health", "hunger", "mood"])
def test_colonist_stat_is_clamped_at_100(field: str) -> None:
    world = make_world(colonists=[make_colonist(health=95, hunger=95, mood=95)])
    after = engine.apply_changes(world, [colonist_change("c1", field, 20)])
    assert getattr(after.colonists[0], field) == 100


@pytest.mark.parametrize("field", ["hunger", "mood"])
def test_colonist_stat_is_clamped_at_0(field: str) -> None:
    world = make_world(colonists=[make_colonist(health=50, hunger=5, mood=5)])
    after = engine.apply_changes(world, [colonist_change("c1", field, -20)])
    assert getattr(after.colonists[0], field) == 0
    assert after.colonists[0].alive  # only health can kill


# --- A resource can't go below 0 ------------------------------------------------


@pytest.mark.parametrize(
    "start, amount",
    [(3, -4), (3, -50), (0, -1)],
    ids=["just-below-0", "far-below-0", "from-0"],
)
def test_taking_a_resource_below_0_raises(start: int, amount: int) -> None:
    world = make_world(resources={"food": start})
    with pytest.raises(ChangeError, match="'food' below 0"):
        engine.apply_changes(world, [resource_change("food", amount)])


@pytest.mark.parametrize("start, amount", [(3, -3), (0, 0)], ids=["to-0", "stays-0"])
def test_a_resource_can_land_exactly_on_0(start: int, amount: int) -> None:
    world = make_world(resources={"food": start})
    after = engine.apply_changes(world, [resource_change("food", amount)])
    assert after.resources == {"food": 0}


def test_going_below_0_is_judged_after_the_changes_before_it() -> None:
    world = make_world(resources={"food": 1})
    changes = [resource_change("food", -1), resource_change("food", -1)]
    with pytest.raises(ChangeError, match="index 1"):  # the first one is fine
        engine.apply_changes(world, changes)


# --- Death ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "start_health, amount", [(10, -10), (5, -20)], ids=["to-exactly-0", "past-0"]
)
def test_colonist_dies_when_health_reaches_0(start_health: int, amount: int) -> None:
    ava = make_colonist(health=start_health, hunger=90, mood=30)
    world = make_world(colonists=[ava])
    after = engine.apply_changes(world, [colonist_change("c1", "health", amount)])
    # Health clamped to 0, dead, and still in the world.
    assert after.colonists == (replace(ava, health=0, alive=False),)


def test_colonist_with_health_left_stays_alive() -> None:
    ava = make_colonist(health=11)
    world = make_world(colonists=[ava])
    after = engine.apply_changes(world, [colonist_change("c1", "health", -10)])
    assert after.colonists == (replace(ava, health=1),)


@pytest.mark.parametrize("field", ["health", "hunger", "mood"])
def test_changes_to_a_dead_colonist_are_skipped(field: str) -> None:
    dead = make_colonist(health=0, hunger=60, mood=40, alive=False)
    world = make_world(colonists=[dead])
    after = engine.apply_changes(world, [colonist_change("c1", field, 30)])
    assert after.colonists == (dead,)  # nothing changes; no coming back to life


def test_changes_after_a_death_in_the_same_list_are_skipped() -> None:
    ava = make_colonist(health=10, mood=50)
    changes = [
        colonist_change("c1", "health", -10),  # dies
        colonist_change("c1", "mood", -5),  # skipped
        colonist_change("c1", "health", 50),  # skipped
    ]
    after = engine.apply_changes(make_world(colonists=[ava]), changes)
    assert after.colonists == (replace(ava, health=0, alive=False),)


def test_a_death_does_not_stop_other_changes() -> None:
    ava = make_colonist(id="c1", name="Ava", health=10)
    ben = make_colonist(id="c2", name="Ben", hunger=50)
    world = make_world(resources={"food": 30}, colonists=[ava, ben])
    changes = [
        colonist_change("c1", "health", -10),
        colonist_change("c2", "hunger", -30),
        resource_change("food", -1),
    ]
    after = engine.apply_changes(world, changes)
    assert after.colonists == (
        replace(ava, health=0, alive=False),
        replace(ben, hunger=20),
    )
    assert after.resources == {"food": 29}


# --- ChangeError ----------------------------------------------------------------

# Each bad change, applied to a world with 30 food and colonist c1, and a
# phrase its error message must contain.
BAD_CHANGES = {
    "unknown-kind": (change("teleport", "c1"), "unknown kind"),
    "unknown-resource": (resource_change("gold", 5), "unknown resource id"),
    "c1-as-resource": (resource_change("c1", 5), "unknown resource id"),
    "resource-with-field": (resource_change("food", 5, "amount"), "takes field ''"),
    "resource-below-0": (resource_change("food", -31), "below 0"),
    "unknown-colonist": (colonist_change("c9", "health", -5), "unknown colonist id"),
    "food-as-colonist": (colonist_change("food", "health", -5), "unknown colonist"),
    "unknown-field": (colonist_change("c1", "strength", 5), "unknown field"),
    "alive-field": (colonist_change("c1", "alive", -1), "unknown field"),
    "name-field": (colonist_change("c1", "name", 1), "unknown field"),
    "empty-field": (colonist_change("c1", "", 1), "unknown field"),
    "log-with-target": (change("log", target="c1"), "log change takes"),
    "log-with-field": (change("log", field="mood"), "log change takes"),
    "log-with-amount": (change("log", amount=3), "log change takes"),
}


@pytest.mark.parametrize(
    "bad_change, problem", list(BAD_CHANGES.values()), ids=list(BAD_CHANGES)
)
def test_bad_change_raises_change_error(bad_change: Change, problem: str) -> None:
    world = make_world(resources={"food": 30}, colonists=[make_colonist()])
    with pytest.raises(ChangeError, match=problem):
        engine.apply_changes(world, [bad_change])


def test_change_to_a_resource_the_world_lacks_raises() -> None:
    world = make_world(resources={})  # food is in content, but not in this world
    with pytest.raises(ChangeError, match="unknown resource id 'food'"):
        engine.apply_changes(world, [resource_change("food", 1)])


def test_bad_change_to_a_dead_colonist_still_raises() -> None:
    world = make_world(colonists=[make_colonist(health=0, alive=False)])
    with pytest.raises(ChangeError, match="unknown field"):
        engine.apply_changes(world, [colonist_change("c1", "strength", 1)])


@pytest.mark.parametrize(
    "bad",
    [
        change("adjust_colonist", "c9", "hunger", -30, "Zed ate", source="people"),
        change("adjust_resource", "food", amount=-30, source="buildings"),
    ],
    ids=["unknown-colonist", "resource-below-0"],
)
def test_change_error_says_which_change_and_which_system(bad: Change) -> None:
    changes = [change("log"), resource_change("food", -1), bad]  # 29 food left
    with pytest.raises(ChangeError) as caught:
        engine.apply_changes(make_world(colonists=[make_colonist()]), changes)
    message = str(caught.value)
    assert "index 2" in message
    assert repr(bad.source) in message  # 'people' or 'buildings'
    assert repr(bad.target) in message  # 'c9' or 'food'


def test_change_error_leaves_the_input_world_untouched() -> None:
    world = make_world()
    before = copy.deepcopy(world)
    changes = [
        resource_change("food", -10),
        colonist_change("c1", "health", -50),
        resource_change("gold", 1),
    ]
    with pytest.raises(ChangeError):
        engine.apply_changes(world, changes)
    assert world == before
