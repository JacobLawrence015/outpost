# tests/test_ui_render_buildings.py
"""Tests for the Buildings section of ui.render.

Covers the Buildings part of the "(session 16)" block in the "ui.py" section
of CONTRACTS.md. Where the section sits on the screen is tested with the
whole screen in tests/test_ui_render.py.

Every world here gets its buildings, and every Content its building types,
from the builders below, so these tests don't depend on which buildings a
default test world or test content has.
"""

import copy
from dataclasses import replace

from outpost.models import Building, BuildingDef, Content, World
from outpost.ui import render
from tests.helpers import make_content, make_world

# (type id, name) pairs for _content
HYDROPONICS = ("hydroponics", "Hydroponics bay")
SOLAR = ("solar", "Solar array")
MINE = ("mine", "Mine")


def _world(*type_ids: str) -> World:
    """Return a test world with one building per type id given, in that order."""
    buildings = tuple(
        Building(id=f"b{number}", type_id=type_id)
        for number, type_id in enumerate(type_ids, start=1)
    )
    return replace(make_world(), buildings=buildings)


def _content(*building_types: tuple[str, str]) -> Content:
    """Return test content with one building type per (type id, name) pair."""
    return replace(
        make_content(),
        buildings={
            type_id: BuildingDef(
                id=type_id, name=name, produces={}, upkeep={}, start_count=0
            )
            for type_id, name in building_types
        },
    )


def _buildings(world: World, content: Content) -> list[str]:
    """Return the lines under "Buildings" on the screen, up to the next blank line."""
    lines = render(world, content, ()).split("\n")
    start = lines.index("Buildings") + 1
    end = start
    while end < len(lines) and lines[end] != "":
        end += 1
    return lines[start:end]


# --- Counting -----------------------------------------------------------------


def test_render_shows_none_when_the_world_has_no_buildings() -> None:
    # Content has a type, so listing content's types instead would show.
    assert _buildings(_world(), _content(HYDROPONICS)) == ["  (none)"]


def test_render_shows_a_single_building() -> None:
    world = _world("hydroponics")

    assert _buildings(world, _content(HYDROPONICS)) == ["  Hydroponics bay: 1"]


def test_render_counts_the_buildings_of_one_type() -> None:
    world = _world("hydroponics", "hydroponics", "hydroponics")

    assert _buildings(world, _content(HYDROPONICS)) == ["  Hydroponics bay: 3"]


def test_render_shows_two_types_with_their_counts() -> None:
    world = _world("hydroponics", "solar", "hydroponics")

    assert _buildings(world, _content(HYDROPONICS, SOLAR)) == [
        "  Hydroponics bay: 2",
        "  Solar array: 1",
    ]


def test_render_counts_every_building_without_checking_ids() -> None:
    # render shows what it's given: a repeated id is still counted.
    world = replace(
        make_world(),
        buildings=(
            Building(id="b1", type_id="solar"),
            Building(id="b1", type_id="solar"),
        ),
    )

    assert _buildings(world, _content(SOLAR)) == ["  Solar array: 2"]


# --- Order and names ----------------------------------------------------------


def test_render_lists_types_in_order_of_first_appearance() -> None:
    # First appearance is solar, hydroponics, mine. Content order, A-Z order,
    # last appearance and count order are all different from that.
    world = _world("solar", "hydroponics", "mine", "mine", "solar", "mine")

    assert _buildings(world, _content(HYDROPONICS, MINE, SOLAR)) == [
        "  Solar array: 2",
        "  Hydroponics bay: 1",
        "  Mine: 3",
    ]


def test_render_lists_only_the_worlds_building_types() -> None:
    # Content knows two types, but the world has only one of them.
    world = _world("solar")

    assert _buildings(world, _content(HYDROPONICS, SOLAR)) == ["  Solar array: 1"]


def test_render_gives_each_type_its_own_line_even_when_names_match() -> None:
    # One line per type id: two types that share a name aren't added together.
    content = _content(("hydro_a", "Hydroponics bay"), ("hydro_b", "Hydroponics bay"))
    world = _world("hydro_a", "hydro_b", "hydro_a")

    assert _buildings(world, content) == [
        "  Hydroponics bay: 2",
        "  Hydroponics bay: 1",
    ]


def test_render_shows_an_unknown_building_type_by_its_id() -> None:
    world = _world("hydroponics", "workshop", "workshop")

    assert _buildings(world, _content(HYDROPONICS)) == [
        "  Hydroponics bay: 1",
        "  workshop: 2",
    ]


# --- Inputs -------------------------------------------------------------------


def test_render_changes_neither_the_buildings_nor_the_building_types() -> None:
    # Includes a type content lacks, so filling that gap in content would show.
    world = _world("hydroponics", "workshop", "hydroponics")
    content = _content(HYDROPONICS, SOLAR)
    before = copy.deepcopy((world, content))

    render(world, content, ())

    assert (world, content) == before
