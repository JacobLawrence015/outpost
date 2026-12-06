# tests/test_people.py
"""Tests for outpost/people.py, the "people.py (system)" section of CONTRACTS.md.

Expected changes are written as short summaries: (kind, target, field, amount)
for each change and ("log", text) for each log line. That pins everything the
contract fixes, plus the change order, but not the free-text reasons on
non-log changes. Amounts come from the module's constants, and
test_constants_match_the_contract checks those against the contract.
"""

import copy
import random

import pytest

from outpost import people
from outpost.models import Change, World
from tests.helpers import make_colonist, make_content, make_world

SHORTAGE = "Not enough food for everyone today."

Summary = tuple[object, ...]


def run(world: World, seed: int = 1) -> list[Change]:
    """Call people.propose with the test content and a seeded generator."""
    return people.propose(world, make_content(), random.Random(seed))


def summary(changes: list[Change]) -> list[Summary]:
    """Each change as ("log", text) or (kind, target, field, amount)."""
    return [
        ("log", c.reason) if c.kind == "log" else (c.kind, c.target, c.field, c.amount)
        for c in changes
    ]


# --- Expected summaries, straight from the contract ---------------------------


def eats(cid: str) -> list[Summary]:
    """A colonist who eats: one portion of food out, hunger down."""
    return [
        ("adjust_resource", "food", "", -people.FOOD_PER_COLONIST),
        ("adjust_colonist", cid, "hunger", -people.HUNGER_RELIEF),
    ]


def goes_without(cid: str) -> list[Summary]:
    """A colonist who can't eat and wasn't starving: hunger up."""
    return [("adjust_colonist", cid, "hunger", people.HUNGER_GAIN)]


def starves(cid: str) -> list[Summary]:
    """A colonist who can't eat and was starving: hunger up, mood and health down."""
    return goes_without(cid) + [
        ("adjust_colonist", cid, "mood", -people.STARVATION_MOOD_LOSS),
        ("adjust_colonist", cid, "health", -people.STARVATION_HEALTH_LOSS),
    ]


def log(text: str) -> list[Summary]:
    """A log line shown to the player."""
    return [("log", text)]


def busy_world() -> World:
    """One portion of food and a colonist for every path through propose."""
    return make_world(
        resources={"food": people.FOOD_PER_COLONIST},
        colonists=[
            make_colonist(id="c1", name="Ava", hunger=90),  # eats the only portion
            make_colonist(id="c2", name="Ben", alive=False, health=0),  # dead
            make_colonist(id="c3", name="Cleo", hunger=40),  # goes without
            make_colonist(id="c4", name="Dev", hunger=85, health=2),  # starves, dies
            make_colonist(id="c5", name="Eli", hunger=100, health=50),  # starves, lives
            make_colonist(id="c6", name="Fay", hunger=80, health=10),  # starves, dies
        ],
    )


# --- The contract's constants -------------------------------------------------


def test_constants_match_the_contract() -> None:
    assert people.FOOD_PER_COLONIST == 1
    assert people.HUNGER_RELIEF == 30
    assert people.HUNGER_GAIN == 20
    assert people.STARVING_HUNGER == 80
    assert people.STARVATION_HEALTH_LOSS == 10
    assert people.STARVATION_MOOD_LOSS == 5


# --- Sharing out the food -----------------------------------------------------


def test_plenty_of_food_everyone_eats_one_portion() -> None:
    world = make_world(resources={"food": 30})
    assert summary(run(world)) == eats("c1") + eats("c2") + eats("c3")


def test_exactly_enough_food_everyone_eats_and_no_shortage_line() -> None:
    world = make_world(resources={"food": 3 * people.FOOD_PER_COLONIST})
    assert summary(run(world)) == eats("c1") + eats("c2") + eats("c3")


def test_not_enough_food_the_last_in_line_go_without() -> None:
    world = make_world(resources={"food": 2 * people.FOOD_PER_COLONIST})
    expected = eats("c1") + eats("c2") + goes_without("c3") + log(SHORTAGE)
    assert summary(run(world)) == expected


def test_place_in_world_colonists_decides_who_eats_not_id_or_name() -> None:
    world = make_world(
        resources={"food": people.FOOD_PER_COLONIST},
        colonists=[
            make_colonist(id="c3", name="Cleo"),
            make_colonist(id="c1", name="Ava"),
        ],
    )
    assert summary(run(world)) == eats("c3") + goes_without("c1") + log(SHORTAGE)


def test_no_food_at_all_everyone_goes_without_and_one_shortage_line() -> None:
    world = make_world(resources={"food": 0})
    expected = goes_without("c1") + goes_without("c2") + goes_without("c3")
    assert summary(run(world)) == expected + log(SHORTAGE)


@pytest.mark.parametrize(
    "resources", [{}, {"water": 50}], ids=["no_resources", "water_only"]
)
def test_missing_food_entry_counts_as_zero(resources: dict[str, int]) -> None:
    world = make_world(resources=resources)
    expected = goes_without("c1") + goes_without("c2") + goes_without("c3")
    assert summary(run(world)) == expected + log(SHORTAGE)


def test_no_partial_meals(monkeypatch: pytest.MonkeyPatch) -> None:
    """With 2 food per colonist and 3 in store, the 1 left over feeds nobody."""
    monkeypatch.setattr(people, "FOOD_PER_COLONIST", 2)
    world = make_world(resources={"food": 3})
    expected = eats("c1") + goes_without("c2") + goes_without("c3")
    assert summary(run(world)) == expected + log(SHORTAGE)


def test_full_amounts_are_proposed_and_clamping_is_left_to_apply_changes() -> None:
    """Hunger 0 still gets the full relief; hunger 95 still gets the full gain."""
    world = make_world(
        resources={"food": people.FOOD_PER_COLONIST},
        colonists=[
            make_colonist(id="c1", name="Ava", hunger=0),
            make_colonist(id="c2", name="Ben", hunger=95),
        ],
    )
    assert summary(run(world)) == eats("c1") + starves("c2") + log(SHORTAGE)


# --- Dead colonists -----------------------------------------------------------


def test_dead_colonists_take_no_food_and_get_no_changes() -> None:
    """Food for exactly the living two, so no shortage line either."""
    world = make_world(
        resources={"food": 2 * people.FOOD_PER_COLONIST},
        colonists=[
            make_colonist(id="c1", name="Ava"),
            make_colonist(id="c2", name="Ben", alive=False),
            make_colonist(id="c3", name="Cleo"),
        ],
    )
    assert summary(run(world)) == eats("c1") + eats("c3")


def test_dead_colonist_gets_no_starvation_and_no_death_line() -> None:
    world = make_world(
        resources={"food": 0},
        colonists=[make_colonist(alive=False, hunger=100, health=5)],
    )
    assert run(world) == []


# --- Starvation ---------------------------------------------------------------


def test_starving_colonist_with_no_food_loses_health_and_mood() -> None:
    world = make_world(
        resources={"food": 0},
        colonists=[make_colonist(hunger=people.STARVING_HUNGER)],
    )
    assert summary(run(world)) == starves("c1") + log(SHORTAGE)


def test_hunger_just_below_starving_does_no_harm_today() -> None:
    """The check uses start-of-day hunger: 79 + 20 passes 80, but harm waits."""
    world = make_world(
        resources={"food": 0},
        colonists=[make_colonist(hunger=people.STARVING_HUNGER - 1)],
    )
    assert summary(run(world)) == goes_without("c1") + log(SHORTAGE)


def test_starving_colonist_who_eats_takes_no_harm() -> None:
    world = make_world(
        resources={"food": people.FOOD_PER_COLONIST},
        colonists=[make_colonist(hunger=100)],
    )
    assert summary(run(world)) == eats("c1")


# --- Death line ---------------------------------------------------------------


@pytest.mark.parametrize(
    "health",
    [people.STARVATION_HEALTH_LOSS, 3],
    ids=["health_exactly_the_loss", "health_below_the_loss"],
)
def test_death_line_when_starvation_takes_health_to_zero(health: int) -> None:
    world = make_world(
        resources={"food": 0},
        colonists=[make_colonist(id="c1", name="Dmitri", hunger=90, health=health)],
    )
    expected = starves("c1") + log(SHORTAGE) + log("Dmitri has died of hunger.")
    assert summary(run(world)) == expected


def test_no_death_line_when_health_stays_above_zero() -> None:
    world = make_world(
        resources={"food": 0},
        colonists=[make_colonist(hunger=90, health=people.STARVATION_HEALTH_LOSS + 1)],
    )
    assert summary(run(world)) == starves("c1") + log(SHORTAGE)


def test_no_death_line_for_low_health_colonist_who_is_not_starving() -> None:
    world = make_world(
        resources={"food": 0},
        colonists=[make_colonist(hunger=50, health=1)],
    )
    assert summary(run(world)) == goes_without("c1") + log(SHORTAGE)


def test_full_day_colonists_in_order_then_shortage_line_then_deaths() -> None:
    expected = (
        eats("c1")
        + goes_without("c3")
        + starves("c4")
        + starves("c5")
        + starves("c6")
        + log(SHORTAGE)
        + log("Dev has died of hunger.")
        + log("Fay has died of hunger.")
    )
    assert summary(run(busy_world())) == expected


# --- Every change is well formed ----------------------------------------------


def test_every_change_is_well_formed() -> None:
    world = busy_world()
    living_ids = {c.id for c in world.colonists if c.alive}
    changes = run(world)
    assert isinstance(changes, list) and changes
    for change in changes:
        assert change.source == "people"
        assert change.reason != ""
        if change.kind == "log":
            assert (change.target, change.field, change.amount) == ("", "", 0)
        elif change.kind == "adjust_resource":
            assert (change.target, change.field) == ("food", "")
        else:
            assert change.kind == "adjust_colonist"
            assert change.target in living_ids
            assert change.field in {"health", "hunger", "mood"}


# --- Standard system checks (ARCHITECTURE.md) ---------------------------------


def test_does_not_modify_the_world() -> None:
    world = busy_world()
    before = copy.deepcopy(world)
    run(world)
    assert world == before


def test_same_world_content_and_seed_give_the_same_changes() -> None:
    world = busy_world()
    assert run(world, seed=7) == run(copy.deepcopy(world), seed=7)


@pytest.mark.parametrize("food", [0, 30])
def test_no_colonists_no_changes(food: int) -> None:
    world = make_world(resources={"food": food}, colonists=())
    assert run(world) == []
