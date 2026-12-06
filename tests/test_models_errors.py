# tests/test_models_errors.py
"""Tests for the error classes in outpost/models.py, and for the module as a whole.

One of the tests/test_models_*.py files that test CONTRACTS.md section
"models.py: shared types", split by topic. This one checks that every error
class is an OutpostError and keeps its message, and that models.py defines the
contract's types and nothing else, so a type added or dropped without a
contract change fails here. The other topic files pin each type's fields.

When CONTRACTS.md adds or removes a type or an error class, update DATA_TYPES
or ERRORS below, as well as the topic file for that type.
"""

import inspect

import pytest

from outpost import models
from outpost.models import (
    Building, BuildingDef, Change, ChangeError, Colonist, Content, ContentError,
    Date, DayResult, Order, OrderError, OutpostError, ResourceDef, SaveFileError,
    World,
)

# Every data type CONTRACTS.md defines, by topic file: world types; changes,
# orders and results; content definitions.
DATA_TYPES = [
    Date, Colonist, Building, World,
    Change, Order, DayResult,
    ResourceDef, BuildingDef, Content,
]

ERRORS = [ContentError, ChangeError, OrderError, SaveFileError]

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
        [cls.__name__ for cls in DATA_TYPES]
        + [OutpostError.__name__]
        + [error.__name__ for error in ERRORS]
    )
    assert defined == expected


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
