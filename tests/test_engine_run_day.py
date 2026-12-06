# tests/test_engine_run_day.py
"""Tests for engine.run_day: orders, the date, repeatability, the input world.

Part of the tests for the "engine.py" section of CONTRACTS.md. How run_day
calls the systems is tested in tests/test_engine_systems.py.

The test with "v1" in its name uses the real systems and expects events,
buildings and economy to be stubs; it says so if one stops being a stub.
"""

import copy
import random
from collections.abc import Sequence
from dataclasses import replace

import pytest

from outpost import buildings, economy, engine, events, people
from outpost.models import Change, Content, Date, Order, OrderError, World
from tests.helpers import make_colonist, make_content, make_world

# --- Orders ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "orders",
    [
        [],
        [Order(kind="end_day")],
        (Order(kind="end_day"),),
        [Order(kind="end_day"), Order(kind="end_day")],
        [Order(kind="end_day", target="x", args=("y",))],
    ],
    ids=["no-orders", "end_day", "tuple", "two-end_days", "end_day-with-args"],
)
def test_end_day_orders_run_exactly_one_day(orders: Sequence[Order]) -> None:
    world = make_world(day=5)
    result = engine.run_day(world, make_content(), orders)
    assert result.world.date == Date(6)
    assert result == engine.run_day(world, make_content(), [Order(kind="end_day")])


@pytest.mark.parametrize(
    "orders",
    [
        [Order(kind="save")],
        [Order(kind="quit")],
        [Order(kind="build", target="farm")],
        [Order(kind="end_day"), Order(kind="save")],
        [Order(kind="quit"), Order(kind="end_day")],
    ],
    ids=["save", "quit", "unknown", "end_day-then-save", "quit-then-end_day"],
)
def test_any_other_order_raises_order_error(orders: list[Order]) -> None:
    with pytest.raises(OrderError):
        engine.run_day(make_world(), make_content(), orders)


def test_order_error_says_which_order() -> None:
    orders = [Order(kind="end_day"), Order(kind="save")]
    with pytest.raises(OrderError, match="index 1.*'save'"):
        engine.run_day(make_world(), make_content(), orders)


# --- The date -------------------------------------------------------------------


@pytest.mark.parametrize("day", [1, 10, 40, 1000])
def test_run_day_moves_the_date_on_by_exactly_one_day(day: int) -> None:
    world = make_world(seed=3, day=day)
    result = engine.run_day(world, make_content(), [])
    assert result.world.date == Date(day + 1)
    assert result.world.seed == 3


# --- Same inputs, same result ---------------------------------------------------


def random_spoilage(world: World, content: Content, rng: random.Random) -> list[Change]:
    """A fake events system whose changes depend on its generator."""
    roll = rng.randint(1, 6)
    text = f"{roll} food spoiled ({rng.random():.6f})."
    return [
        Change("adjust_resource", "food", "", -roll, "spoiled", "events"),
        Change("log", "", "", 0, text, "events"),
    ]


def test_same_inputs_give_the_same_day_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(events, "propose", random_spoilage)
    world = make_world(seed=11, day=3)
    first = engine.run_day(world, make_content(), [])
    engine.run_day(make_world(seed=99, day=20), make_content(), [])  # a day between
    again = engine.run_day(copy.deepcopy(world), make_content(), [])
    assert again == first


def test_a_different_seed_changes_the_random_outcome(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(events, "propose", random_spoilage)
    first = engine.run_day(make_world(seed=11, day=3), make_content(), [])
    other = engine.run_day(make_world(seed=12, day=3), make_content(), [])
    assert first.log != other.log


# --- The input world ------------------------------------------------------------


def test_run_day_leaves_the_input_world_untouched() -> None:
    world = make_world(
        resources={"food": 1},
        colonists=[
            make_colonist(id="c1", name="Ava"),
            make_colonist(id="c2", name="Ben", hunger=90, health=10),
        ],
    )
    before = copy.deepcopy(world)
    result = engine.run_day(world, make_content(), [])
    assert world == before
    assert result.world != world
    assert result.world.resources is not world.resources


def test_run_day_copes_with_no_colonists() -> None:
    world = make_world(colonists=())
    result = engine.run_day(world, make_content(), [])
    assert result.world.colonists == ()
    assert result.world.date == Date(2)


# --- v1: the real systems -------------------------------------------------------


def test_v1_with_stub_systems_only_people_changes_affect_the_world() -> None:
    ava = make_colonist(id="c1", name="Ava", hunger=40)
    ben = make_colonist(
        id="c2",
        name="Ben",
        hunger=people.STARVING_HUNGER,
        health=people.STARVATION_HEALTH_LOSS,
    )
    cleo = make_colonist(id="c3", name="Cleo")
    world = make_world(
        seed=5, day=12, resources={"food": 1}, colonists=[ava, ben, cleo]
    )
    content = make_content()
    for stub in (events, buildings, economy):
        assert (
            stub.propose(world, content, random.Random(0)) == []
        ), f"{stub.__name__} is no longer a v1 stub: update this test"
    expected = people.propose(world, content, engine.make_rng(5, 12, "people"))

    result = engine.run_day(world, content, [Order(kind="end_day")])

    assert result.applied == tuple(expected)
    assert result.log == tuple(c.reason for c in expected if c.kind == "log")
    assert result.world == replace(engine.apply_changes(world, expected), date=Date(13))
    # The day really did something: Ava ate the last food and Ben starved to death.
    assert result.world.resources == {"food": 0}
    assert result.world.colonists[1].alive is False
    assert result.log != ()
