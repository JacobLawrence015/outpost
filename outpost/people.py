# outpost/people.py
"""People system: the colonists' daily needs (eating, hunger, health).

Implements the "people.py (system)" section of CONTRACTS.md.

propose() reads the start-of-day world and returns Change objects. It never
modifies the world it is given: engine.apply_changes applies the changes,
clamps the results, and marks a colonist dead when their health reaches 0.

Order of the returned changes: colonist by colonist, in world.colonists
order, then the log lines.
- A colonist who eats: food, then hunger.
- A colonist who goes without: hunger, then (if starving) mood, then health.
  Health goes last because apply_changes skips changes to a colonist once
  they are dead, so a fatal health change first would drop the mood change.
- Log lines: the shortage line, then one death line per colonist in colonist
  order, so the player reads the cause before the deaths.

Imports only outpost.models.
"""

import random

from outpost.models import Change, Colonist, Content, World

FOOD_PER_COLONIST = 1  # food one colonist eats in a day
HUNGER_RELIEF = 30  # hunger a meal takes away
HUNGER_GAIN = 20  # hunger a day without food adds
STARVING_HUNGER = 80  # start-of-day hunger at which a missed meal does harm
STARVATION_HEALTH_LOSS = 10  # health a starving colonist loses with no meal
STARVATION_MOOD_LOSS = 5  # mood a starving colonist loses with no meal

_SOURCE = "people"
_SHORTAGE_LINE = "Not enough food for everyone today."


def propose(world: World, content: Content, rng: random.Random) -> list[Change]:
    """Return the changes for today's meals, hunger and starvation.

    Living colonists eat in the order they appear in world.colonists,
    FOOD_PER_COLONIST each, while a full portion is left; there are no
    partial meals. A missing "food" entry counts as 0. Amounts are the
    constants as they stand; clamping is left to apply_changes.

    content and rng are unused in v1: every system takes the same arguments.
    """
    food_left = world.resources.get("food", 0)
    changes: list[Change] = []
    death_lines: list[str] = []
    someone_went_without = False

    for colonist in world.colonists:
        if not colonist.alive:
            continue
        if food_left >= FOOD_PER_COLONIST:
            food_left -= FOOD_PER_COLONIST
            changes.extend(_eat(colonist))
        else:
            someone_went_without = True
            changes.extend(_go_without(colonist))
            if _starves_to_death(colonist):
                death_lines.append(f"{colonist.name} has died of hunger.")

    if someone_went_without:
        changes.append(_log(_SHORTAGE_LINE))
    changes.extend(_log(line) for line in death_lines)
    return changes


def _eat(colonist: Colonist) -> list[Change]:
    """A meal: one portion out of the food store, and hunger down."""
    reason = f"{colonist.name} ate"
    return [
        Change(
            kind="adjust_resource",
            target="food",
            field="",
            amount=-FOOD_PER_COLONIST,
            reason=reason,
            source=_SOURCE,
        ),
        _adjust(colonist, "hunger", -HUNGER_RELIEF, reason),
    ]


def _go_without(colonist: Colonist) -> list[Change]:
    """No meal: hunger up, plus harm if the colonist was already starving."""
    changes = [_adjust(colonist, "hunger", HUNGER_GAIN, f"{colonist.name} had no food")]
    if _is_starving(colonist):
        reason = f"{colonist.name} is starving"
        changes.append(_adjust(colonist, "mood", -STARVATION_MOOD_LOSS, reason))
        # Last, because it may kill (see the module docstring).
        changes.append(_adjust(colonist, "health", -STARVATION_HEALTH_LOSS, reason))
    return changes


def _is_starving(colonist: Colonist) -> bool:
    """True if the colonist's start-of-day hunger is at the starving level."""
    return colonist.hunger >= STARVING_HUNGER


def _starves_to_death(colonist: Colonist) -> bool:
    """True if a missed meal today takes this colonist's health to 0."""
    return _is_starving(colonist) and colonist.health - STARVATION_HEALTH_LOSS <= 0


def _adjust(colonist: Colonist, field: str, amount: int, reason: str) -> Change:
    """An adjust_colonist change from this system."""
    return Change(
        kind="adjust_colonist",
        target=colonist.id,
        field=field,
        amount=amount,
        reason=reason,
        source=_SOURCE,
    )


def _log(text: str) -> Change:
    """A log change from this system; text is shown to the player."""
    return Change(
        kind="log", target="", field="", amount=0, reason=text, source=_SOURCE
    )
