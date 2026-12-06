# outpost/clock.py
"""Dates and seasons for Outpost.

Implements the "clock.py" section of CONTRACTS.md.

A year is four seasons of DAYS_PER_SEASON days each: days 1-10 are spring,
11-20 summer, 21-30 autumn and 31-40 winter. Day 41 starts the cycle again at
spring, and there is no last day.

Both public functions raise ValueError if date.day is below 1.

Imports only models from the project.
"""

from outpost.models import Date

DAYS_PER_SEASON = 10

# In calendar order. Private, because the contract promises only the names
# that season_of returns, not this tuple.
_SEASONS = ("spring", "summer", "autumn", "winter")


def _check_day(date: Date) -> None:
    """Raise ValueError if date.day is below 1."""
    if date.day < 1:
        raise ValueError(f"date.day must be 1 or more, got {date.day}")


def next_date(date: Date) -> Date:
    """Return the day after `date`. Raises ValueError if date.day is below 1."""
    _check_day(date)
    return Date(day=date.day + 1)


def season_of(date: Date) -> str:
    """Return "spring", "summer", "autumn" or "winter" for `date`.

    Raises ValueError if date.day is below 1.
    """
    _check_day(date)
    days_elapsed = date.day - 1  # 0 on day 1, so day 1 is the first day of spring
    seasons_elapsed = days_elapsed // DAYS_PER_SEASON
    return _SEASONS[seasons_elapsed % len(_SEASONS)]