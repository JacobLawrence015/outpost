# tests/test_models.py
"""Tests for outpost/models.py (CONTRACTS.md section "models.py: shared types").

Covers what the contract asks for: every type can be built and compared for
equality, assigning to any field raises FrozenInstanceError, and every error
class is an OutpostError. It also pins every field's name, order, type and
default to the contract, checks that every field counts when comparing, and
checks that models.py defines nothing else, so any drift fails here first.

When CONTRACTS.md changes a type, update CONTRACT and SAMPLES below to match.
"""

import dataclasses
import inspect
import typing
from collections.abc import Callable
from typing import Any

import pytest

from outpost import models
from outpost.models import (
    Building, Change, ChangeError, Colonist, Content, ContentError, Date,
    DayResult, Order, OrderError, OutpostError, ResourceDef, SaveFileError, World,
)

NO_DEFAULT = dataclasses.MISSING

# Each type's fields as CONTRACTS.md defines them: (name, type, default), in order.
CONTRACT: dict[type, list[tuple[str, Any, Any]]] = {
    Date: [("day", int, NO_DEFAULT)],
    Colonist: [
        ("id", str, NO_DEFAULT),
        ("name", str, NO_DEFAULT),
        ("health", int, NO_DEFAULT),
        ("hunger", int, NO_DEFAULT),
        ("mood", int, NO_DEFAULT),
        ("alive", bool, NO_DEFAULT),
    ],
    Building: [("id", str, NO_DEFAULT), ("type_id", str, NO_DEFAULT)],
    World: [
        ("seed", int, NO_DEFAULT),
        ("date", Date, NO_DEFAULT),
        ("resources", dict[str, int], NO_DEFAULT),
        ("colonists", tuple[Colonist, ...], NO_DEFAULT),
        ("buildings", tuple[Building, ...], NO_DEFAULT),
    ],
    Change: [
        ("kind", str, NO_DEFAULT),
        ("target", str, NO_DEFAULT),
        ("field", str, NO_DEFAULT),
        ("amount", int, NO_DEFAULT),
        ("reason", str, NO_DEFAULT),
        ("source", str, NO_DEFAULT),
    ],
    Order: [
        ("kind", str, NO_DEFAULT),
        ("target", str, ""),
        ("args", tuple[str, ...], ()),
    ],
    DayResult: [
        ("world", World, NO_DEFAULT),
        ("applied", tuple[Change, ...], NO_DEFAULT),
        ("log", tuple[str, ...], NO_DEFAULT),
    ],
    ResourceDef: [
        ("id", str, NO_DEFAULT),
        ("name", str, NO_DEFAULT),
        ("start_amount", int, NO_DEFAULT),
    ],
    Content: [("resources", dict[str, ResourceDef], NO_DEFAULT)],
}

ERRORS = [ContentError, ChangeError, OrderError, SaveFileError]


# --- Sample values ---------------------------------------------------------------
# Each make_* function builds brand-new objects every time it is called, so two
# calls give instances that are equal but separate.


def make_date() -> Date:
    return Date(day=1)


def make_colonist() -> Colonist:
    return Colonist(id="c1", name="Ada", health=90, hunger=20, mood=70, alive=True)


def make_building() -> Building:
    return Building(id="b1", type_id="greenhouse")


def make_world() -> World:
    return World(
        seed=12345,
        date=make_date(),
        resources={"food": 30, "water": 20},
        colonists=(make_colonist(),),
        buildings=(make_building(),),
    )


def make_change() -> Change:
    return Change(
        kind="adjust_resource",
        target="food",
        field="",
        amount=-3,
        reason="The colonists ate.",
        source="people",
    )


def make_order() -> Order:
    return Order(kind="end_day", target="", args=())


def make_day_result() -> DayResult:
    return DayResult(
        world=make_world(),
        applied=(make_change(),),
        log=("Day 1 passed quietly.",),
    )


def make_resource_def() -> ResourceDef:
    return ResourceDef(id="food", name="Food", start_amount=30)


def make_content() -> Content:
    return Content(resources={"food": make_resource_def()})


# For each type: how to build a sample, and a different value for every field.
SAMPLES: dict[type, tuple[Callable[[], Any], dict[str, Any]]] = {
    Date: (make_date, dict(day=2)),
    Colonist: (
        make_colonist,
        dict(id="c2", name="Bo", health=89, hunger=21, mood=71, alive=False),
    ),
    Building: (make_building, dict(id="b2", type_id="water_pump")),
    World: (
        make_world,
        dict(
            seed=54321,
            date=Date(day=2),
            resources={"food": 29, "water": 20},
            colonists=(),
            buildings=(),
        ),
    ),
    Change: (
        make_change,
        dict(
            kind="log",
            target="water",
            field="health",
            amount=3,
            reason="It rained.",
            source="events",
        ),
    ),
    Order: (make_order, dict(kind="quit", target="c1", args=("now",))),
    DayResult: (
        make_day_result,
        dict(
            world=World(
                seed=1, date=Date(day=2), resources={}, colonists=(), buildings=()
            ),
            applied=(),
            log=(),
        ),
    ),
    ResourceDef: (make_resource_def, dict(id="water", name="Water", start_amount=31)),
    Content: (make_content, dict(resources={})),
}

EACH_TYPE = [pytest.param(cls, id=cls.__name__) for cls in CONTRACT]
EACH_FIELD = [
    pytest.param(cls, name, id=f"{cls.__name__}.{name}")
    for cls, spec in CONTRACT.items()
    for name, _, _ in spec
]
EACH_ERROR = [pytest.param(error, id=error.__name__) for error in ERRORS]


# --- The module as a whole -------------------------------------------------------


def test_models_defines_the_contract_types_and_nothing_else() -> None:
    defined = sorted(
        obj.__name__
        for obj in vars(models).values()
        if (inspect.isclass(obj) or inspect.isfunction(obj))
        and obj.__module__ == models.__name__
    )
    expected = sorted(
        [cls.__name__ for cls in CONTRACT]
        + [OutpostError.__name__]
        + [error.__name__ for error in ERRORS]
    )
    assert defined == expected


# --- Each type matches the contract ----------------------------------------------


@pytest.mark.parametrize("cls", EACH_TYPE)
def test_fields_match_the_contract(cls: type) -> None:
    fields = dataclasses.fields(cls)
    expected = CONTRACT[cls]
    assert [f.name for f in fields] == [name for name, _, _ in expected]
    assert typing.get_type_hints(cls) == {name: hint for name, hint, _ in expected}
    assert [f.default for f in fields] == [default for _, _, default in expected]
    assert all(f.default_factory is dataclasses.MISSING for f in fields)


@pytest.mark.parametrize("cls", EACH_TYPE)
def test_type_is_data_only(cls: type) -> None:
    # Only what @dataclass generates: no methods, properties or __post_init__.
    field_names = {f.name for f in dataclasses.fields(cls)}
    extras = [
        name
        for name in vars(cls)
        if not name.startswith("__") and name not in field_names
    ]
    assert extras == []
    assert "__post_init__" not in vars(cls)


# --- Building and comparing ------------------------------------------------------


@pytest.mark.parametrize("cls", EACH_TYPE)
def test_can_be_built_and_compared_for_equality(cls: type) -> None:
    build, _ = SAMPLES[cls]
    first, second = build(), build()
    assert type(first) is cls
    assert first is not second
    assert first == second


@pytest.mark.parametrize(("cls", "name"), EACH_FIELD)
def test_a_different_value_in_any_field_makes_it_unequal(
    cls: type, name: str
) -> None:
    build, other_values = SAMPLES[cls]
    original = build()
    changed = dataclasses.replace(original, **{name: other_values[name]})
    assert changed != original


def test_order_target_and_args_default_to_empty() -> None:
    assert Order(kind="end_day") == Order(kind="end_day", target="", args=())


# --- Frozen ----------------------------------------------------------------------


@pytest.mark.parametrize(("cls", "name"), EACH_FIELD)
def test_assigning_to_a_field_raises_frozen_instance_error(
    cls: type, name: str
) -> None:
    build, other_values = SAMPLES[cls]
    instance = build()
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(instance, name, other_values[name])
    assert instance == build()


# --- Errors ----------------------------------------------------------------------


def test_outpost_error_derives_directly_from_exception() -> None:
    # Not from ValueError: our own bad arguments raise ValueError, and an
    # "except ValueError" must never swallow a data error.
    assert OutpostError.__bases__ == (Exception,)


@pytest.mark.parametrize("error", EACH_ERROR)
def test_error_class_is_an_outpost_error(error: type[OutpostError]) -> None:
    assert issubclass(error, OutpostError)
    assert error.__bases__ == (OutpostError,)


@pytest.mark.parametrize("error", EACH_ERROR)
def test_error_keeps_its_message_and_is_caught_as_outpost_error(
    error: type[OutpostError],
) -> None:
    message = "data/resources.json: resource 'food' has no name"
    with pytest.raises(OutpostError) as caught:
        raise error(message)
    assert type(caught.value) is error
    assert str(caught.value) == message
