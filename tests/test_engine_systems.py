# tests/test_engine_systems.py
"""Tests for how engine.run_day calls the systems, and for engine.make_rng.

Part of the tests for the "engine.py" section of CONTRACTS.md: steps 1, 2
and 4 of "One day, step by step" in ARCHITECTURE.md.

These tests swap the four systems' propose functions for fakes (with
pytest's monkeypatch fixture), so they test the engine's wiring whatever the
real systems do.
"""

import copy
import random
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from outpost import buildings, economy, engine, events, people
from outpost.models import Change, ChangeError, Content, Order, OrderError, World
from tests.helpers import make_colonist, make_content, make_world

SYSTEM_ORDER = ["events", "buildings", "people", "economy"]
SYSTEM_MODULES = [events, buildings, people, economy]

Propose = Callable[[World, Content, random.Random], list[Change]]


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


def fake_systems(
    monkeypatch: pytest.MonkeyPatch, **proposals: list[Change]
) -> list[dict[str, Any]]:
    """Swap every system's propose for a fake; return the record of its calls.

    Each fake records its system's name, the world it was given ("given"), a
    deep copy of that world made during the call ("world"), the content, and
    the first number from its rng. It returns a new list of the changes
    passed here under its system's name (none if absent).
    """
    calls: list[dict[str, Any]] = []

    def make_fake(name: str) -> Propose:
        def propose(world: World, content: Content, rng: random.Random) -> list[Change]:
            calls.append(
                {
                    "system": name,
                    "given": world,
                    "world": copy.deepcopy(world),
                    "content": content,
                    "draw": rng.random(),
                }
            )
            return list(proposals.get(name, []))

        return propose

    for name, module in zip(SYSTEM_ORDER, SYSTEM_MODULES, strict=True):
        monkeypatch.setattr(module, "propose", make_fake(name))
    return calls


def fakes_that_use_food_and_log(
    monkeypatch: pytest.MonkeyPatch,
) -> list[dict[str, Any]]:
    """Fakes where every system takes 1 food and logs "<system> ran"."""
    proposals = {
        name: [
            change("adjust_resource", "food", amount=-1, source=name),
            change("log", reason=f"{name} ran", source=name),
        ]
        for name in SYSTEM_ORDER
    }
    return fake_systems(monkeypatch, **proposals)


# --- make_rng -------------------------------------------------------------------


def first_draws(rng: random.Random) -> list[float]:
    """The first five numbers from a generator."""
    return [rng.random() for _ in range(5)]


def test_make_rng_returns_a_random_generator() -> None:
    assert isinstance(engine.make_rng(1, 1, "people"), random.Random)


def test_make_rng_is_seeded_with_the_contract_string() -> None:
    expected = first_draws(random.Random("42:7:events"))
    assert first_draws(engine.make_rng(42, 7, "events")) == expected


def test_make_rng_gives_the_same_sequence_for_the_same_arguments() -> None:
    first = first_draws(engine.make_rng(42, 7, "events"))
    assert first_draws(engine.make_rng(42, 7, "events")) == first


@pytest.mark.parametrize(
    "seed, day, system_name",
    [(42, 7, "people"), (42, 8, "events"), (43, 7, "events")],
    ids=["other-system", "other-day", "other-seed"],
)
def test_make_rng_gives_a_different_sequence_for_other_arguments(
    seed: int, day: int, system_name: str
) -> None:
    base = first_draws(engine.make_rng(42, 7, "events"))
    assert first_draws(engine.make_rng(seed, day, system_name)) != base


# --- How run_day calls the systems ----------------------------------------------


def test_orders_are_checked_before_any_system_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = fake_systems(monkeypatch)
    with pytest.raises(OrderError):
        engine.run_day(make_world(), make_content(), [Order(kind="quit")])
    assert calls == []


def test_systems_run_in_the_contract_order(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_systems(monkeypatch)
    engine.run_day(make_world(), make_content(), [])
    assert [call["system"] for call in calls] == SYSTEM_ORDER


def test_a_later_system_sees_the_changes_of_the_systems_before_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rockfall = [
        change("adjust_colonist", "c1", "health", -100, source="events"),
        change("adjust_resource", "food", amount=-5, source="events"),
        change("log", reason="A rockfall.", source="events"),
    ]
    upkeep = [change("adjust_resource", "food", amount=-10, source="buildings")]
    calls = fake_systems(monkeypatch, events=rockfall, buildings=upkeep)
    ava = make_colonist(id="c1", name="Ava")
    ben = make_colonist(id="c2", name="Ben")
    world = make_world(resources={"food": 30}, colonists=[ava, ben])
    content = make_content()
    start = copy.deepcopy(world)
    result = engine.run_day(world, content, [])
    dead_ava = replace(ava, health=0, alive=False)
    after_events = replace(start, resources={"food": 25}, colonists=(dead_ava, ben))
    after_buildings = replace(after_events, resources={"food": 15})
    assert [(call["system"], call["world"]) for call in calls] == [
        ("events", start),
        ("buildings", after_events),  # Ava is dead and 5 food is gone
        ("people", after_buildings),  # and the upkeep has used 10 more
        ("economy", after_buildings),  # people proposed nothing
    ]
    for call in calls:
        assert call["content"] == content, call["system"]
    assert result.world.resources == {"food": 15}
    assert result.world.colonists == (dead_ava, ben)


def test_an_earlier_system_does_not_see_a_later_ones_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trade = [
        change("adjust_resource", "food", amount=-12, source="economy"),
        change("adjust_colonist", "c1", "mood", 20, source="economy"),
    ]
    calls = fake_systems(monkeypatch, economy=trade)
    world = make_world(resources={"food": 30}, colonists=[make_colonist(mood=50)])
    start = copy.deepcopy(world)
    result = engine.run_day(world, make_content(), [])
    assert [call["system"] for call in calls] == SYSTEM_ORDER
    for call in calls[:3]:  # events, buildings and people
        assert call["world"] == start, call["system"]  # not while it ran,
        assert call["given"] == start, call["system"]  # nor in the world it kept
    assert result.world.resources == {"food": 18}  # economy's changes did apply
    assert result.world.colonists[0].mood == 70


def test_each_system_gets_its_own_generator_for_the_start_of_day(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = fakes_that_use_food_and_log(monkeypatch)  # the world changes in between
    engine.run_day(make_world(seed=42, day=7), make_content(), [])
    assert len(calls) == 4
    for call in calls:
        expected = engine.make_rng(42, 7, call["system"]).random()
        assert call["draw"] == expected, call["system"]


def test_changes_and_log_lines_come_in_system_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fakes_that_use_food_and_log(monkeypatch)
    result = engine.run_day(make_world(), make_content(), [])
    sources = " ".join(change.source for change in result.applied)
    assert sources == "events events buildings buildings people people economy economy"
    assert result.log == ("events ran", "buildings ran", "people ran", "economy ran")
    assert type(result.applied) is tuple
    assert type(result.log) is tuple


def test_applied_lists_a_change_skipped_because_its_colonist_died(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    accident = change("adjust_colonist", "c1", "health", -100, source="events")
    meal = change("adjust_colonist", "c1", "hunger", -30, source="people")
    fake_systems(monkeypatch, events=[accident], people=[meal])
    ava = make_colonist(hunger=40)
    result = engine.run_day(make_world(colonists=[ava]), make_content(), [])
    assert result.applied == (accident, meal)
    # The meal was skipped: Ava died first, so her hunger is still 40.
    assert result.world.colonists == (replace(ava, health=0, alive=False),)


def test_change_error_from_a_system_reaches_the_caller(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gold = change("adjust_resource", "gold", amount=5, source="events")
    fake_systems(monkeypatch, events=[gold])
    with pytest.raises(ChangeError) as caught:
        engine.run_day(make_world(), make_content(), [])
    assert "'events'" in str(caught.value)
    assert "'gold'" in str(caught.value)


@pytest.mark.parametrize("failing", SYSTEM_ORDER[1:])
def test_a_failure_in_a_later_system_gives_no_partial_result(
    monkeypatch: pytest.MonkeyPatch, failing: str
) -> None:
    earlier = SYSTEM_ORDER[: SYSTEM_ORDER.index(failing)]
    proposals = {
        name: [change("adjust_resource", "food", amount=-1, source=name)]
        for name in earlier
    }
    # 30 food would have been there at the start of the day, but not by now.
    proposals[failing] = [change("adjust_resource", "food", amount=-30, source=failing)]
    calls = fake_systems(monkeypatch, **proposals)
    world = make_world(resources={"food": 30})
    before = copy.deepcopy(world)
    with pytest.raises(ChangeError, match="below 0") as caught:
        engine.run_day(world, make_content(), [])
    assert f"'{failing}'" in str(caught.value)
    # The systems before it ran and their changes were applied ...
    assert [call["system"] for call in calls] == [*earlier, failing]
    assert calls[-1]["world"].resources == {"food": 30 - len(earlier)}
    # ... but the day ends there: no later system runs, no world comes back,
    # and the input world is untouched.
    assert world == before
