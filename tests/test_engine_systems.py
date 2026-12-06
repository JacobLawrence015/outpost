# tests/test_engine_systems.py
"""Tests for how engine.run_day calls the systems, and for engine.make_rng.

Part of the tests for the "engine.py" section of CONTRACTS.md: steps 1-4
and 6 of "One day, step by step" in ARCHITECTURE.md.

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

    Each fake records its system's name, a deep copy of the world it was
    given, the content, and the first number from its rng. It returns a new
    list of the changes passed here under its system's name (none if absent).
    """
    calls: list[dict[str, Any]] = []

    def make_fake(name: str) -> Propose:
        def propose(world: World, content: Content, rng: random.Random) -> list[Change]:
            calls.append(
                {
                    "system": name,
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


def test_every_system_sees_the_start_of_day_world_and_the_content(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = fakes_that_use_food_and_log(monkeypatch)
    world = make_world(resources={"food": 30})
    content = make_content()
    start = copy.deepcopy(world)
    result = engine.run_day(world, content, [])
    assert len(calls) == 4
    for call in calls:
        assert call["world"] == start, call["system"]  # no other system's changes
        assert call["content"] == content, call["system"]
    assert result.world.resources == {"food": 26}  # every system's changes applied


def test_each_system_gets_its_own_generator_for_the_start_of_day(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = fake_systems(monkeypatch)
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
