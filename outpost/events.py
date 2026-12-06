# outpost/events.py
"""Events system: proposes the day's random events.

Implements the "events.py, buildings.py, economy.py (systems)" section of
CONTRACTS.md, for events.

v1 is a stub. propose() returns a new, empty list on every call, for any
world. It doesn't read its arguments, check them or draw from rng.

Later: reads content.events, picks events with rng, and returns each event's
effects as changes, plus a "log" change with the event text.

Like every system, this only proposes changes. engine.apply_changes applies
them, and the world passed in is never modified.

Imports from the project: models only.
"""

import random

from outpost.models import Change, Content, World


def propose(world: World, content: Content, rng: random.Random) -> list[Change]:
    """Return the changes events proposes for one day. v1: none.

    The list is new on every call, so the caller may extend it freely.
    """
    return []