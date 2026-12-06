# tests/test_ui_render.py
"""Tests for ui.render: the screen layout.

Covers the render part of the "ui.py" section of CONTRACTS.md, as changed in
session 16; the Buildings rules are in tests/test_ui_render_buildings.py.
Whole-screen tests set their own buildings instead of using make_world's.
"""

import copy
from collections.abc import Sequence
from dataclasses import replace

import pytest

from outpost import clock
from outpost.models import Building, BuildingDef, Content, Date, ResourceDef
from outpost.ui import render
from tests.helpers import make_colonist, make_content, make_world


def _section(screen: str, title: str) -> list[str]:
    """Return the lines under `title`, up to the next blank line or the end."""
    lines = screen.split("\n")
    start = lines.index(title) + 1
    end = start
    while end < len(lines) and lines[end] != "":
        end += 1
    return lines[start:end]


def _content(*resources: tuple[str, str]) -> Content:
    """Return Content with one resource per (id, name) pair, in that order."""
    return Content(
        resources={
            resource_id: ResourceDef(id=resource_id, name=name, start_amount=0)
            for resource_id, name in resources
        }
    )


# --- The whole screen ---------------------------------------------------------


def test_render_matches_the_agreed_layout() -> None:
    world = make_world(
        day=3,
        resources={"food": 27},
        colonists=[
            make_colonist(id="c1", name="Ava", health=100, hunger=20, mood=70),
            make_colonist(id="c2", name="Ben", health=0, alive=False),
        ],
    )
    world = replace(world, buildings=(Building(id="b1", type_id="hydroponics"),))
    hydroponics = BuildingDef(
        id="hydroponics", name="Hydroponics bay", produces={}, upkeep={}, start_count=0
    )
    content = replace(make_content(), buildings={"hydroponics": hydroponics})
    log = ("Not enough food for everyone today.",)

    assert render(world, content, log) == "\n".join(
        [
            "Day 3 (spring)",
            "",
            "Resources",
            "  Food: 27",
            "",
            "Buildings",
            "  Hydroponics bay: 1",
            "",
            "Colonists",
            "  Ava: health 100, hunger 20, mood 70",
            "  Ben: dead",
            "",
            "Log",
            "  Not enough food for everyone today.",
        ]
    )


def test_render_with_no_colonists_and_no_log() -> None:
    world = replace(make_world(colonists=()), buildings=())

    assert render(world, make_content(), ()) == "\n".join(
        [
            "Day 1 (spring)",
            "",
            "Resources",
            "  Food: 30",
            "",
            "Buildings",
            "  (none)",
            "",
            "Colonists",
            "  (none)",
        ]
    )


def test_render_with_no_resources_no_colonists_and_no_log() -> None:
    world = replace(make_world(resources={}, colonists=()), buildings=())

    assert render(world, make_content(), ()) == "\n".join(
        [
            "Day 1 (spring)",
            "",
            "Resources",
            "  (none)",
            "",
            "Buildings",
            "  (none)",
            "",
            "Colonists",
            "  (none)",
        ]
    )


@pytest.mark.parametrize("log", [(), ("Something happened.",)], ids=["no log", "log"])
def test_render_has_no_newline_at_either_end(log: tuple[str, ...]) -> None:
    screen = render(make_world(), make_content(), log)

    assert not screen.startswith("\n")
    assert not screen.endswith("\n")


def test_render_changes_nothing_and_prints_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    world = make_world(resources={"food": 30, "ore": 2})
    content = make_content()
    log = ["Hello."]
    before = copy.deepcopy((world, content, log))

    first = render(world, content, log)
    second = render(world, content, log)

    assert (world, content, log) == before
    assert first == second
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


# --- Header -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("day", "header"),
    [
        (1, "Day 1 (spring)"),
        (10, "Day 10 (spring)"),
        (11, "Day 11 (summer)"),
        (25, "Day 25 (autumn)"),
        (40, "Day 40 (winter)"),
        (41, "Day 41 (spring)"),
    ],
)
def test_render_header_shows_the_day_and_season(day: int, header: str) -> None:
    screen = render(make_world(day=day), make_content(), ())

    assert screen.split("\n")[0] == header


@pytest.mark.parametrize("day", [0, -5])
def test_render_lets_the_clock_error_through_unchanged(day: int) -> None:
    with pytest.raises(ValueError) as from_clock:
        clock.season_of(Date(day=day))
    with pytest.raises(ValueError) as from_render:
        render(make_world(day=day), make_content(), ())

    assert str(from_render.value) == str(from_clock.value)


# --- Resources ----------------------------------------------------------------


def test_render_names_resources_from_content() -> None:
    content = _content(("food", "Food"), ("ore", "Iron ore"))
    world = make_world(resources={"food": 12, "ore": 4})

    assert _section(render(world, content, ()), "Resources") == [
        "  Food: 12",
        "  Iron ore: 4",
    ]


def test_render_falls_back_to_the_id_for_a_resource_content_lacks() -> None:
    world = make_world(resources={"food": 30, "ore": 5})

    assert _section(render(world, make_content(), ()), "Resources") == [
        "  Food: 30",
        "  ore: 5",
    ]


def test_render_lists_resources_in_world_order() -> None:
    content = _content(("air", "Air"), ("food", "Food"), ("water", "Water"))
    world = make_world(resources={"water": 4, "food": 30, "air": 9})

    assert _section(render(world, content, ()), "Resources") == [
        "  Water: 4",
        "  Food: 30",
        "  Air: 9",
    ]


def test_render_lists_only_the_worlds_resources() -> None:
    content = _content(("food", "Food"), ("air", "Air"))
    world = make_world(resources={"food": 30})

    assert _section(render(world, content, ()), "Resources") == ["  Food: 30"]


def test_render_shows_a_resource_at_zero() -> None:
    world = make_world(resources={"food": 0})

    assert _section(render(world, make_content(), ()), "Resources") == ["  Food: 0"]


# --- Colonists ----------------------------------------------------------------


def test_render_shows_each_living_colonists_numbers() -> None:
    # Different numbers in every field, so a swapped field would show.
    world = make_world(
        colonists=[
            make_colonist(id="c1", name="Ava", health=91, hunger=12, mood=64),
            make_colonist(id="c2", name="Ben", health=40, hunger=75, mood=5),
        ]
    )

    assert _section(render(world, make_content(), ()), "Colonists") == [
        "  Ava: health 91, hunger 12, mood 64",
        "  Ben: health 40, hunger 75, mood 5",
    ]


def test_render_shows_dead_colonists_as_dead() -> None:
    world = make_world(
        colonists=[
            make_colonist(id="c1", name="Ava", health=0, alive=False),
            make_colonist(id="c2", name="Ben"),
        ]
    )

    assert _section(render(world, make_content(), ()), "Colonists") == [
        "  Ava: dead",
        "  Ben: health 100, hunger 0, mood 70",
    ]


def test_render_goes_by_alive_not_health() -> None:
    # Odd cases on purpose: health 0 but still alive, and dead with health left.
    world = make_world(
        colonists=[
            make_colonist(id="c1", name="Ava", health=0, alive=True),
            make_colonist(id="c2", name="Ben", health=80, alive=False),
        ]
    )

    assert _section(render(world, make_content(), ()), "Colonists") == [
        "  Ava: health 0, hunger 0, mood 70",
        "  Ben: dead",
    ]


def test_render_lists_colonists_in_world_order() -> None:
    world = make_world(
        colonists=[
            make_colonist(id="c3", name="Cleo"),
            make_colonist(id="c1", name="Ava"),
            make_colonist(id="c2", name="Ben", alive=False),
        ]
    )
    lines = _section(render(world, make_content(), ()), "Colonists")

    assert [line.split(":")[0] for line in lines] == ["  Cleo", "  Ava", "  Ben"]


# --- Log ----------------------------------------------------------------------


def test_render_shows_every_log_line_in_order() -> None:
    log = ["Ben found ore.", "A dust storm is coming.", "Food is low."]

    assert _section(render(make_world(), make_content(), log), "Log") == [
        "  Ben found ore.",
        "  A dust storm is coming.",
        "  Food is low.",
    ]


@pytest.mark.parametrize("log", [(), []], ids=["empty tuple", "empty list"])
def test_render_leaves_out_the_log_section_when_there_is_no_log(
    log: Sequence[str],
) -> None:
    lines = render(make_world(), make_content(), log).split("\n")

    assert "Log" not in lines
    assert lines[-1] == "  Cleo: health 100, hunger 0, mood 70"
