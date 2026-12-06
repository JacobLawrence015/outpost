# tests/test_clock.py
"""Tests for outpost/clock.py, against the "clock.py" section of CONTRACTS.md.

Expected seasons are written out by hand rather than worked out with the
module's own formula, so a wrong formula can't pass by agreeing with itself.
"""

import copy
from collections.abc import Callable

import pytest

from outpost.clock import DAYS_PER_SEASON, next_date, season_of
from outpost.models import Date

# One full year written out by hand: ten days of each season, in order.
ONE_YEAR = ("spring",) * 10 + ("summer",) * 10 + ("autumn",) * 10 + ("winter",) * 10


def test_days_per_season_is_10() -> None:
    assert DAYS_PER_SEASON == 10


# --- Day 1 --------------------------------------------------------------------


def test_day_1_is_spring() -> None:
    assert season_of(Date(day=1)) == "spring"


def test_day_after_day_1_is_day_2() -> None:
    assert next_date(Date(day=1)) == Date(day=2)


# --- First and last day of each season ----------------------------------------


@pytest.mark.parametrize(
    ("day", "season"),
    [
        (1, "spring"),
        (10, "spring"),
        (11, "summer"),
        (20, "summer"),
        (21, "autumn"),
        (30, "autumn"),
        (31, "winter"),
        (40, "winter"),
    ],
)
def test_first_and_last_day_of_each_season(day: int, season: str) -> None:
    assert season_of(Date(day=day)) == season


def test_every_day_of_the_first_year() -> None:
    assert tuple(season_of(Date(day=day)) for day in range(1, 41)) == ONE_YEAR


# --- The wrap from day 40 to day 41 -------------------------------------------


def test_wrap_from_day_40_to_day_41() -> None:
    day_40 = Date(day=40)
    day_41 = next_date(day_40)
    assert season_of(day_40) == "winter"
    assert day_41 == Date(day=41)
    assert season_of(day_41) == "spring"


@pytest.mark.parametrize("first_day", [41, 81, 401])
def test_later_years_repeat_the_same_seasons(first_day: int) -> None:
    year = tuple(season_of(Date(day=first_day + offset)) for offset in range(40))
    assert year == ONE_YEAR


# --- Far-future days ----------------------------------------------------------


# A year is 40 days, so a multiple of 40 is the last day of winter, and any
# day's season can be worked out by hand from how far past a multiple of 40
# it is.
@pytest.mark.parametrize(
    ("day", "season"),
    [
        (10_000, "winter"),  # 250 * 40: the last day of a year
        (10_001, "spring"),  # 1 past a multiple of 40
        (1_000_015, "summer"),  # 15 past 25_000 * 40
        (10**12 + 25, "autumn"),  # 25 past 10**12, which is 25_000_000_000 * 40
    ],
)
def test_far_future_days(day: int, season: str) -> None:
    assert season_of(Date(day=day)) == season


def test_next_date_far_in_the_future() -> None:
    assert next_date(Date(day=10**12)) == Date(day=10**12 + 1)


# --- next_date in general -----------------------------------------------------


@pytest.mark.parametrize("day", [5, 10, 11, 39, 12_345])
def test_next_date_adds_exactly_one_day(day: int) -> None:
    assert next_date(Date(day=day)) == Date(day=day + 1)


def test_next_date_leaves_the_given_date_unchanged() -> None:
    date = Date(day=7)
    before = copy.deepcopy(date)
    next_date(date)
    assert date == before


# --- Days below 1 -------------------------------------------------------------


@pytest.mark.parametrize(
    "function", [next_date, season_of], ids=["next_date", "season_of"]
)
@pytest.mark.parametrize("day", [0, -1, -40])
def test_day_below_1_raises_value_error(
    function: Callable[[Date], object], day: int
) -> None:
    with pytest.raises(ValueError):
        function(Date(day=day))