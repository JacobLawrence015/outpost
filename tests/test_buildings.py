# tests/test_buildings.py
"""Tests for outpost/buildings.py (v1 stub).

Covers the "events.py, buildings.py, economy.py (systems)" section of
CONTRACTS.md for buildings, plus the standard system checks in
ARCHITECTURE.md: (a) the world is not modified, (b) the same world, content
and seed give the same changes, (c) a world with no colonists is handled.

When the real buildings system replaces the stub, the tests that expect an
empty list get new expectations; the standard checks stay.
"""

import copy
import random

from outpost import buildings
from outpost.models import Change
from tests.helpers import make_content, make_world


def test_default_world_gives_empty_list() -> None:
    # Keyword arguments pin the parameter names given in the contract.
    changes = buildings.propose(
        world=make_world(), content=make_content(), rng=random.Random(1)
    )
    assert isinstance(changes, list)
    assert changes == []


def test_world_with_no_colonists_gives_empty_list() -> None:
    world = make_world(colonists=())
    changes = buildings.propose(world, make_content(), random.Random(1))
    assert changes == []


def test_each_call_returns_a_new_list() -> None:
    world = make_world()
    content = make_content()
    first = buildings.propose(world, content, random.Random(1))
    # If propose handed out one shared list, this would leak into the next call.
    first.append(
        Change(kind="log", target="", field="", amount=0, reason="x", source="test")
    )
    second = buildings.propose(world, content, random.Random(1))
    assert second is not first
    assert second == []


def test_does_not_modify_world_or_content() -> None:
    world = make_world()
    content = make_content()
    world_before = copy.deepcopy(world)
    content_before = copy.deepcopy(content)
    buildings.propose(world, content, random.Random(1))
    assert world == world_before
    assert content == content_before


def test_same_world_content_and_seed_give_same_changes() -> None:
    world = make_world()
    content = make_content()
    first = buildings.propose(world, content, random.Random(42))
    second = buildings.propose(world, content, random.Random(42))
    assert first == second