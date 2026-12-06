# tests/test_models_changes.py
"""Tests for the changes, orders and results in outpost/models.py.

One of the tests/test_models_*.py files that test CONTRACTS.md section
"models.py: shared types", split by topic. This one covers Change, Order and
DayResult: each can be built and compared for equality, and assigning to any
field raises FrozenInstanceError. The tests also pin every field's name, order,
type and default to the contract, check that every field counts when comparing,
and check that each type is data only, so any drift fails here first.

Each topic file runs the same checks on its own CONTRACT and SAMPLES tables.
When CONTRACTS.md changes one of these types, update the tables below to match.
"""

import dataclasses
import typing
from collections.abc import Callable
from typing import Any

import pytest

from outpost.models import Change, Date, DayResult, Order, World

NO_DEFAULT = dataclasses.MISSING


@dataclasses.dataclass(frozen=True)
class Factory:
    """A default made fresh for each instance: field(default_factory=make)."""

    make: Callable[[], Any]


# Each type's fields as CONTRACTS.md defines them: (name, type, default), in
# order. The default is a value, a Factory or NO_DEFAULT.
CONTRACT: dict[type, list[tuple[str, Any, Any]]] = {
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
}


# --- Sample values ---------------------------------------------------------------
# Each make_* function builds brand-new objects every time it is called, so two
# calls give instances that are equal but separate.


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
        world=World(
            seed=12345,
            date=Date(day=2),
            resources={"food": 27},
            colonists=(),
            buildings=(),
        ),
        applied=(make_change(),),
        log=("Day 1 passed quietly.",),
    )


# For each type: how to build a sample, and a different value for every field.
SAMPLES: dict[type, tuple[Callable[[], Any], dict[str, Any]]] = {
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
}

EACH_TYPE = [pytest.param(cls, id=cls.__name__) for cls in CONTRACT]
EACH_FIELD = [
    pytest.param(cls, name, id=f"{cls.__name__}.{name}")
    for cls, spec in CONTRACT.items()
    for name, _, _ in spec
]


def default_of(f: dataclasses.Field[Any]) -> Any:
    """A field's default as CONTRACT writes it: a value, a Factory or NO_DEFAULT."""
    if f.default_factory is not dataclasses.MISSING:
        return Factory(f.default_factory)
    return f.default


# --- Each type matches the contract ----------------------------------------------


@pytest.mark.parametrize("cls", EACH_TYPE)
def test_fields_match_the_contract(cls: type) -> None:
    fields = dataclasses.fields(cls)
    expected = CONTRACT[cls]
    assert [f.name for f in fields] == [name for name, _, _ in expected]
    assert typing.get_type_hints(cls) == {name: hint for name, hint, _ in expected}
    assert [default_of(f) for f in fields] == [default for _, _, default in expected]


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
