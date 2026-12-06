# Outpost: Architecture

Outpost is a text-based colony simulation. A small group of colonists survives on a hostile planet, and the player advances one day at a time, managing supplies, people and buildings. It is written in Python 3.10+ using only the standard library, plus pytest for tests.

It is also an experiment: how large can a project get when an AI writes all the code, one small module at a time, and a human only pastes code, runs tests and does the admin? That is why the structure is strict. Every module is a jigsaw piece with fixed edges, defined in CONTRACTS.md.

## The two rules

1. **Engine in code, content in data.** Resources, buildings and events are defined in JSON files in `data/`. Code interprets them and never hard-codes them, so adding content should not mean changing the engine. (v1 exception: the starting colonists are code, not data. Their names are in `__main__` and their starting stats are constants in `engine.py`. They move to data with scenarios.)
2. **Systems propose, the engine applies.** Each system module (`people`, `buildings`, `events`, `economy`) reads the world and returns a list of `Change` objects. Only `engine.apply_changes` creates a new `World`. A system never modifies the world it is given.

## Folder layout

```
outpost-project/         repo root
  docs/                  ARCHITECTURE.md, CONTRACTS.md, LOG.md, PROJECT_BRIEF.md
  data/                  resources.json now; buildings.json and events.json later
  outpost/               the Python package
    __init__.py          empty
    __main__.py          composition root and main loop; no game rules
    models.py            shared data types (the jigsaw edges)
    content.py           loads and validates data/*.json
    clock.py             dates and seasons
    people.py            system: colonist needs
    buildings.py         system: production and upkeep
    events.py            system: random events
    economy.py           system: trade and prices
    engine.py            runs one day; applies changes
    persistence.py       save and load
    ui.py                text screens, command parsing, and the only print/input
  tests/                 one test file per module, plus helpers.py
```

Run the game with `python -m outpost` and the tests with `python -m pytest`, both from the repo root.

## Who owns what

Every session gets this file but only its own contract section. If a job isn't in this table, assume nobody owns it yet: stop and ask me.

| Job | Owner |
|---|---|
| Load and validate data files | `content` |
| Create the first `World` for a new game | `engine.new_world` (`__main__` supplies the seed and the colonist names) |
| Run one day and apply changes | `engine.run_day`, `engine.apply_changes` |
| Dates and seasons | `clock` |
| Colonist needs (food, hunger, health) | `people` |
| Random events; production and upkeep; trade | `events`; `buildings`; `economy` |
| Save and load | `persistence` |
| Screens, command parsing, all print and input | `ui` |
| Wiring, seed choice, main loop, the starting crew's names | `__main__` |
| Decide whether the game is over (no living colonists) | `engine.is_game_over`; `__main__` checks it before each command and stops |
| The end-to-end 30-day test | its own session (roadmap item 11); with `content`, the only tests that read the real `data/` files |

## One day, step by step

`engine.run_day(world, content, orders)` does this, in order:

1. Check the orders. In v1 the only order the engine accepts is `end_day`.
2. Make one random generator per system with `make_rng(world.seed, world.date.day, system_name)`.
3. Call each system's `propose(world, content, rng)` in this fixed order: `events`, `buildings`, `people`, `economy`. Every system sees the same start-of-day world, never another system's changes.
4. Join all proposed changes into one list, in that order, and apply them with `apply_changes`.
5. Move the date on with `clock.next_date`.
6. Return a `DayResult`: the new world, the changes applied, and the log lines for the player (the text of the `log` changes).

## Who may import what

| Module | May import from the project |
|---|---|
| `models` | nothing |
| `content`, `clock`, `persistence` | `models` |
| `ui` | `models`, `clock` |
| `people`, `buildings`, `events`, `economy` | `models`, `clock` |
| `engine` | `models`, `clock`, the four system modules |
| `__main__` | everything |

No system imports another system. Nothing but `__main__` imports `engine`. If a module seems to need something from a sibling, that data belongs in `models` or in the `World`, so raise it as a contract change.

## Coding conventions

- Type hints on every function. Data types are `@dataclass(frozen=True)`, with tuples rather than lists inside them.
- No global mutable state. No `print` or `input` outside `ui.py`. No file access outside `content.py`, `persistence.py` and the save-file check in `__main__.py`.
- Randomness comes only from a `random.Random` instance passed in; never call module-level `random` functions. The one exception: `__main__` picks the seed for a new game.
- Each file starts with a docstring saying what it is for and which CONTRACTS.md section it implements.
- Keep files under about 300 lines. If a module needs more, propose a split instead of writing a longer file.
- Data problems (bad JSON, bad save file, bad change) raise the exceptions defined in `models.py`, with a message saying what was wrong and where. Wrong arguments from our own code raise `ValueError`.

## Testing conventions

- One test file per module (`tests/test_<module>.py`). Run everything with `python -m pytest` from the repo root.
- A test file that would pass about 300 lines may be split by topic as `tests/test_<module>_<topic>.py` (for example `tests/test_engine_apply_changes.py`).
- Tests build worlds by hand with `tests/helpers.py`. They do not read the real `data/` files, except the tests for `content.py` and the end-to-end test.
- Every system module's tests must check that it (a) does not modify the world it is given, (b) gives the same changes for the same world, content and seed, and (c) copes with a world that has no colonists.
- End-to-end test (once `engine` exists): a seeded 30-day run compared with a saved result. If the result changes on purpose, update the saved result and say why in LOG.md.

## Changing a contract

1. Edit CONTRACTS.md first.
2. List every affected module in LOG.md.
3. Update those modules one at a time, one session each, with their tests.

Code never gets ahead of CONTRACTS.md.

## A module is done when

- Its tests pass and the whole test suite still passes.
- `python -m outpost` still runs (once it exists).
- It follows the import rules and conventions above.
- It is committed and LOG.md is updated.
- The "Who owns what" table is still accurate.
