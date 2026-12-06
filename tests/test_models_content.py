# tests/test_models_content.py
"""Tests for the content definitions in outpost/models.py.

One of the tests/test_models_*.py files that test CONTRACTS.md section
"models.py: shared types", split by topic. This one covers ResourceDef,
BuildingDef and Content: each can be built and compared for equality, and
assigning to any field raises FrozenInstanceError. The tests also pin every
field's name, order, type and default to the contract, check that every field
counts when comparing, and check that each type is data only, so any drift
fails here first. Last come the contract's own checks on Content.buildings.

Each topic file runs the same checks on its own CONTRACT and SAMPLES tables.
When CONTRACTS.md changes one of these types, update the tables below to match.
"""

import dataclasses
import typing
from collections.abc import Callable
from typing import Any

import pytest

from outpost.models import BuildingDef, Content, ResourceDef

NO_DEFAULT = dataclasses.MISSING


@dataclasses.dataclass(frozen=True)
class Factory:
    """A default made fresh for each instance: field(default_factory=make)."""

    make: Callable[[], Any]


# Each type's fields as CONTRACTS.md defines them: (name, type, default), in
# order. The default is a value, a Factory or NO_DEFAULT.
CONTRACT: dict[type, list[tuple[str, Any, Any]]] = {
    ResourceDef: [
        ("id", str, NO_DEFAULT),
        ("name", str, NO_DEFAULT),
        ("start_amount", int, NO_DEFAULT),
    ],
    BuildingDef: [
        ("id", str, NO_DEFAULT),
        ("name", str, NO_DEFAULT),
        ("produces", dict[str, int], NO_DEFAULT),
        ("upkeep", dict[str, int], NO_DEFAULT),
        ("start_count", int, NO_DEFAULT),
    ],
    Content: [
        ("resources", dict[str, ResourceDef], NO_DEFAULT),
        ("buildings", dict[str, BuildingDef], Factory(dict)),
    ],
}


# --- Sample values ---------------------------------------------------------------
# Each make_* function builds brand-new objects every time it is called, so two
# calls give instances that are equal but separate.


def make_resource_def() -> ResourceDef:
    return ResourceDef(id="food", name="Food", start_amount=30)


def make_building_def() -> BuildingDef:
    return BuildingDef(
        id="greenhouse",
        name="Greenhouse",
        produces={"food": 4},
        upkeep={"water": 1},
        start_count=1,
    )


def make_content() -> Content:
    return Content(
        resources={"food": make_resource_def()},
        buildings={"greenhouse": make_building_def()},
    )


# For each type: how to build a sample, and a different value for every field.
SAMPLES: dict[type, tuple[Callable[[], Any], dict[str, Any]]] = {
    ResourceDef: (make_resource_def, dict(id="water", name="Water", start_amount=31)),
    BuildingDef: (
        make_building_def,
        dict(
            id="water_pump",
            name="Water pump",
            produces={"food": 5},
            upkeep={"water": 2},
            start_count=2,
        ),
    ),
    Content: (make_content, dict(resources={}, buildings={})),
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


# --- Content.buildings -----------------------------------------------------------


def test_content_built_without_buildings_gets_its_own_empty_dict() -> None:
    first = Content(resources={"food": make_resource_def()})
    second = Content(resources={"food": make_resource_def()})
    assert type(first.buildings) is dict
    assert first.buildings == {}
    assert first.buildings is not second.buildings  # a new dict each time


def test_buildings_is_the_last_field_of_content() -> None:
    # New fields go last, with a default, so Content(resources=...) keeps working.
    assert dataclasses.fields(Content)[-1].name == "buildings"
