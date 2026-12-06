# tests/test_helpers.py
"""Tests for tests/helpers.py, the shared test builders.

Covers the "tests/helpers.py: shared test builders" section of CONTRACTS.md.
That section has no "Tests must cover" list, so these tests check: every
default; every argument, by name and by position; that None means "default"
but empty means empty; that lists become tuples; that no two values share a
resources dict; and that the helpers never open files.

Expected values are built with the models.py constructors directly, never
with the helpers being tested.
"""

import builtins
import io
import pathlib
from typing import NoReturn

import pytest

from outpost.models import Building, Colonist, Content, Date, ResourceDef, World
from tests.helpers import make_colonist, make_content, make_world

# The three colonists make_world gives by default, built by hand.
DEFAULT_COLONISTS = (
    Colonist(id="c1", name="Ava", health=100, hunger=0, mood=70, alive=True),
    Colonist(id="c2", name="Ben", health=100, hunger=0, mood=70, alive=True),
    Colonist(id="c3", name="Cleo", health=100, hunger=0, mood=70, alive=True),
)

# Every number differs, so arguments given in the wrong order can't match.
ZED = Colonist(id="c9", name="Zed", health=40, hunger=85, mood=10, alive=False)
FARM = Building(id="b1", type_id="farm")


# --- make_colonist ------------------------------------------------------------


def test_make_colonist_defaults() -> None:
    assert make_colonist() == Colonist(
        id="c1", name="Ava", health=100, hunger=0, mood=70, alive=True
    )


def test_make_colonist_sets_every_field_by_name() -> None:
    colonist = make_colonist(
        id="c9", name="Zed", health=40, hunger=85, mood=10, alive=False
    )
    assert colonist == ZED


def test_make_colonist_takes_arguments_by_position_in_contract_order() -> None:
    assert make_colonist("c9", "Zed", 40, 85, 10, False) == ZED


def test_make_colonist_keeps_the_defaults_it_is_not_given() -> None:
    assert make_colonist(id="c2", name="Ben", hunger=80) == Colonist(
        id="c2", name="Ben", health=100, hunger=80, mood=70, alive=True
    )


# --- make_world ---------------------------------------------------------------


def test_make_world_defaults() -> None:
    assert make_world() == World(
        seed=1,
        date=Date(day=1),
        resources={"food": 30},
        colonists=DEFAULT_COLONISTS,
        buildings=(),
    )


def test_make_world_sets_every_argument_by_name() -> None:
    world = make_world(
        seed=42,
        day=17,
        resources={"food": 3, "metal": 8},
        colonists=(ZED,),
        buildings=(FARM,),
    )
    assert world == World(
        seed=42,
        date=Date(day=17),
        resources={"food": 3, "metal": 8},
        colonists=(ZED,),
        buildings=(FARM,),
    )


def test_make_world_takes_arguments_by_position_in_contract_order() -> None:
    world = make_world(42, 17, {"food": 3}, (), (FARM,))
    assert world == World(
        seed=42,
        date=Date(day=17),
        resources={"food": 3},
        colonists=(),
        buildings=(FARM,),
    )


def test_make_world_empty_resources_means_no_resources() -> None:
    # Needed for tests of a world with no "food" entry at all.
    assert make_world(resources={}) == World(
        seed=1,
        date=Date(day=1),
        resources={},
        colonists=DEFAULT_COLONISTS,
        buildings=(),
    )


def test_make_world_empty_colonists_means_no_colonists() -> None:
    # Needed for every system's standard "copes with no colonists" check.
    assert make_world(colonists=()) == World(
        seed=1,
        date=Date(day=1),
        resources={"food": 30},
        colonists=(),
        buildings=(),
    )


def test_make_world_turns_lists_into_tuples() -> None:
    world = make_world(colonists=[ZED], buildings=[FARM])
    assert isinstance(world.colonists, tuple)
    assert isinstance(world.buildings, tuple)
    assert world.colonists == (ZED,)
    assert world.buildings == (FARM,)


def test_make_world_copies_the_resources_it_is_given() -> None:
    given = {"food": 5}
    world = make_world(resources=given)
    assert world.resources is not given
    given["food"] = 99  # changing the caller's dict afterwards...
    assert world.resources == {"food": 5}  # ...leaves the world alone


def test_make_world_gives_every_world_its_own_resources_dict() -> None:
    first = make_world()
    second = make_world()
    assert first == second
    assert first.resources is not second.resources


# --- make_content -------------------------------------------------------------


def test_make_content() -> None:
    assert make_content() == Content(
        resources={"food": ResourceDef(id="food", name="Food", start_amount=30)}
    )


def test_make_content_gives_every_content_its_own_resources_dict() -> None:
    first = make_content()
    second = make_content()
    assert first == second
    assert first.resources is not second.resources


# --- the "never read files" rule ----------------------------------------------


def test_helpers_never_open_files(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> NoReturn:
        pytest.fail(f"a helper tried to open a file: {args!r}")

    # Files are blocked only while the helpers run, so pytest can still read
    # files when it reports the result. The test passes if nothing is opened.
    # Path.open is blocked too: on Python 3.10, pathlib skips io.open.
    with monkeypatch.context() as patch:
        patch.setattr(builtins, "open", refuse)
        patch.setattr(io, "open", refuse)
        patch.setattr(pathlib.Path, "open", refuse)
        make_colonist()
        make_world()
        make_content()