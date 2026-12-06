# tests/test_engine_game_over.py
"""Tests for engine.is_game_over: is anyone in the colony still alive?

Covers the is_game_over items under "Tests must cover" in the engine.py
section of CONTRACTS.md: everyone alive, some dead, all dead, no colonists,
a real bool returned, and the input world untouched. Also checks that only
the alive flag counts, that odd worlds get an answer rather than an error,
that no state is kept between calls, and that the answer agrees with how
new_world and apply_changes create and kill colonists.
"""

import copy
from dataclasses import replace
from typing import Any

import pytest

from outpost.engine import apply_changes, is_game_over
from outpost.setup import new_world
from outpost.models import Building, Change, Colonist
from tests.helpers import make_colonist, make_content, make_world

AVA = make_colonist(id="c1", name="Ava")
BEN = make_colonist(id="c2", name="Ben")
CLEO = make_colonist(id="c3", name="Cleo")


def dead(colonist: Colonist) -> Colonist:
    """The colonist as the engine leaves them after dying: health 0, not alive."""
    return replace(colonist, health=0, alive=False)


def kill(colonist_id: str) -> Change:
    """A change that takes away all of a colonist's health."""
    return Change(
        kind="adjust_colonist",
        target=colonist_id,
        field="health",
        amount=-100,
        reason="test",
        source="test",
    )


# The four kinds of colony the contract names. Colonists are frozen, so these
# tuples are safe to share; every test builds its own World from them.
EVERYONE_ALIVE = (AVA, BEN, CLEO)
SOME_DEAD = (dead(AVA), BEN, dead(CLEO))
ALL_DEAD = (dead(AVA), dead(BEN), dead(CLEO))
NO_COLONISTS: tuple[Colonist, ...] = ()

SHAPES = [
    pytest.param(EVERYONE_ALIVE, id="everyone-alive"),
    pytest.param(SOME_DEAD, id="some-dead"),
    pytest.param(ALL_DEAD, id="all-dead"),
    pytest.param(NO_COLONISTS, id="no-colonists"),
]


# --- The answer ---------------------------------------------------------------


def test_not_over_while_everyone_is_alive() -> None:
    assert is_game_over(make_world(colonists=EVERYONE_ALIVE)) is False


@pytest.mark.parametrize(
    "colonists",
    [
        pytest.param((AVA, dead(BEN), dead(CLEO)), id="only-the-first-alive"),
        pytest.param((dead(AVA), BEN, dead(CLEO)), id="only-the-middle-alive"),
        pytest.param((dead(AVA), dead(BEN), CLEO), id="only-the-last-alive"),
        pytest.param((AVA, BEN, dead(CLEO)), id="one-dead"),
    ],
)
def test_not_over_while_anyone_is_still_alive(colonists: tuple[Colonist, ...]) -> None:
    assert is_game_over(make_world(colonists=colonists)) is False


@pytest.mark.parametrize(
    "colonists",
    [
        pytest.param(ALL_DEAD, id="all-three-dead"),
        pytest.param((dead(AVA),), id="the-only-colonist-dead"),
    ],
)
def test_over_when_everyone_is_dead(colonists: tuple[Colonist, ...]) -> None:
    assert is_game_over(make_world(colonists=colonists)) is True


def test_a_world_with_no_colonists_counts_as_over() -> None:
    assert is_game_over(make_world(colonists=NO_COLONISTS)) is True


@pytest.mark.parametrize(
    "colonist, expected",
    [
        pytest.param(
            make_colonist(health=0, alive=True), False, id="health-0-but-alive"
        ),
        pytest.param(
            make_colonist(health=100, alive=False), True, id="dead-at-full-health"
        ),
    ],
)
def test_only_the_alive_flag_counts(colonist: Colonist, expected: bool) -> None:
    # The engine never makes either colonist, but a hand-built world can.
    assert is_game_over(make_world(colonists=[colonist])) is expected


# --- What it promises ---------------------------------------------------------


@pytest.mark.parametrize("colonists", SHAPES)
def test_returns_a_real_bool(colonists: tuple[Colonist, ...]) -> None:
    assert type(is_game_over(make_world(colonists=colonists))) is bool


@pytest.mark.parametrize("colonists", SHAPES)
def test_leaves_the_world_untouched(colonists: tuple[Colonist, ...]) -> None:
    world = make_world(colonists=colonists)
    before = copy.deepcopy(world)
    is_game_over(world)
    assert world == before


@pytest.mark.parametrize(
    "world_args",
    [
        pytest.param({"resources": {}}, id="no-resources-at-all"),
        pytest.param({"resources": {"food": 0}}, id="out-of-food"),
        pytest.param({"seed": -7, "day": 0}, id="day-0"),
        pytest.param({"colonists": [AVA, dead(AVA)]}, id="duplicate-ids"),
        pytest.param(
            {"buildings": [Building(id="b1", type_id="hut")]}, id="a-building"
        ),
    ],
)
def test_odd_worlds_get_an_answer_not_an_error(world_args: dict[str, Any]) -> None:
    # Each world still has a living colonist, and nothing else counts.
    assert is_game_over(make_world(**world_args)) is False


def test_keeps_no_state_between_calls() -> None:
    over = make_world(colonists=ALL_DEAD)
    not_over = make_world(colonists=EVERYONE_ALIVE)
    answers = [is_game_over(world) for world in (over, not_over, over, not_over, over)]
    assert answers == [True, False, True, False, True]


# --- With the rest of the engine ----------------------------------------------


@pytest.mark.parametrize(
    "names, expected",
    [
        pytest.param(["Ava", "Ben", "Cleo"], False, id="with-a-crew"),
        pytest.param([], True, id="with-no-crew"),
    ],
)
def test_a_new_game_is_over_only_if_it_has_no_crew(
    names: list[str], expected: bool
) -> None:
    world = new_world(make_content(), seed=1, colonist_names=names)
    assert is_game_over(world) is expected


@pytest.mark.parametrize(
    "killed, expected",
    [
        pytest.param(["c1"], False, id="one-of-two-killed"),
        pytest.param(["c1", "c2"], True, id="both-killed"),
    ],
)
def test_agrees_with_deaths_from_apply_changes(
    killed: list[str], expected: bool
) -> None:
    start = make_world(colonists=[AVA, BEN])
    world = apply_changes(start, [kill(colonist_id) for colonist_id in killed])
    assert is_game_over(world) is expected
