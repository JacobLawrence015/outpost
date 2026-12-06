# Outpost: Architecture

Outpost is a text-based colony simulation. A small group of colonists survives on a hostile planet, and the player advances one day at a time, managing supplies, people and buildings. It is written in Python 3.10+ using only the standard library, plus pytest for tests.

It is also an experiment: how large can a project get when an AI writes all the code, one small module at a time, and a human only pastes code, runs tests and does the admin? That is why the structure is strict. Every module is a jigsaw piece with fixed edges, defined in CONTRACTS.md.

## The two rules

1. **Engine in code, content in data.** Resources, buildings and events are defined in JSON files in `data/`. Code interprets them and never hard-codes them, so adding content should not mean changing the engine. (v1 exceptions: the starting colonists are code, not data. Their names are in `__main__` and their starting stats are constants in `engine.py` (`setup.py` from session 15). They move to data with scenarios. And `people` needs a resource with the id `food`, so `content` refuses data without one from session 14.)
2. **Systems propose, the engine applies.** Each system module (`people`, `buildings`, `events`, `economy`) reads the world and returns a list of `Change` objects. A system never creates or modifies a `World`; only `engine.apply_changes` applies changes. (Other modules build worlds from scratch: `new_world` for a new game, `persistence.load_world` from a save, and `run_day` moves the date.)

## Folder layout

```
outpost-project/         repo root
  docs/                  ARCHITECTURE.md, CONTRACTS.md, LOG.md, PROJECT_BRIEF.md
  data/                  resources.json and buildings.json now; events.json later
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
    setup.py             new game's first world; fitting a loaded world to the data (from session 15)
    persistence.py       save and load
    ui.py                text screens, command parsing, and the only print/input
  tests/                 test files per module (split by topic when long), helpers.py,
                         main_helpers.py (shared by the __main__ tests), test_end_to_end.py,
                         and expected/ (the end-to-end saved result)
```

Run the game with `python -m outpost` and the tests with `python -m pytest`, both from the repo root.

## Who owns what

Every session gets this file but only some contract sections: the `models.py` and `tests/helpers.py` sections, its own, and those of the modules it uses. If a job isn't in this table, assume nobody owns it yet: stop and ask me.

| Job | Owner |
|---|---|
| Load and validate data files, including cross-checks between them | `content` |
| Create the first `World` for a new game, including starting buildings | `engine.new_world`; from session 15, `setup.new_world` (`__main__` supplies the seed and the colonist names) |
| Fit a loaded world to the data (add missing resources, refuse unknown ids) | `setup.fit_world` (from session 15), called by `__main__` straight after loading (from session 17) |
| Run one day and apply changes | `engine.run_day`, `engine.apply_changes` |
| Dates and seasons | `clock` |
| Colonist needs (food, hunger, health) | `people` |
| Random events; production and upkeep; trade | `events`; `buildings`; `economy` |
| Log a colonist's death | the system whose changes cause it |
| Save and load | `persistence` |
| Screens, command and yes/no parsing, all print and input | `ui` |
| Wiring, seed choice, main loop, the starting crew's names | `__main__` |
| Decide whether the game is over (no living colonists) | `engine.is_game_over`; `__main__` checks it before each command and stops |
| The end-to-end 30-day test | its own session (roadmap item 11); with `content`, the only tests that read the real `data/` files |

## One day, step by step

`engine.run_day(world, content, orders)` does this, in order:

1. Check the orders. In v1 the only order the engine accepts is `end_day`.
2. Run the systems one after another, in this fixed order: `events`, `buildings`, `people`, `economy`. For each one: make its random generator with `make_rng(world.seed, world.date.day, system_name)` (the start-of-day date), call its `propose(current, content, rng)`, and apply its changes at once with `apply_changes`. Each system plans from the world the systems before it left, so food a building used up is gone before `people` hands out meals. (From session 12. Before that, every system saw the start-of-day world and one combined list was applied; see D4 and D20 in LOG.md.)
3. Move the date on with `clock.next_date`.
4. Return a `DayResult`: the new world, every change handed to `apply_changes` in order (including changes skipped because their colonist was already dead), and the log lines for the player (the text of the `log` changes).

## Who may import what

| Module | May import from the project |
|---|---|
| `models` | nothing |
| `content`, `clock`, `persistence`, `setup` | `models` |
| `ui` | `models`, `clock` |
| `people`, `buildings`, `events`, `economy` | `models`, `clock` |
| `engine` | `models`, `clock`, the four system modules |
| `__main__` | everything |

No system imports another system. Nothing but `__main__` imports `engine`. If a module seems to need something from a sibling, that data belongs in `models` or in the `World`, so raise it as a contract change.

## Coding conventions

- Type hints on every function. Data types are `@dataclass(frozen=True)`, with tuples rather than lists inside them.
- No global mutable state. No `print` or `input` outside `ui.py`. No file access outside `content.py`, `persistence.py` and the save-file check in `__main__.py`.
- Randomness comes only from a `random.Random` instance passed in; never call module-level `random` functions. The one exception: `__main__` picks the seed for a new game.
- Each file except the empty `outpost/__init__.py` starts with a docstring saying what it is for and which CONTRACTS.md section it implements. Docstrings point at the contract rather than restating it, and explain only what the code itself needs explaining, so a contract change has one place to update.
- A new field on a shared dataclass goes last, with a default (`field(default_factory=dict)`, `()` and so on), so existing code and tests keep working until their own session. Build dataclasses from data with keyword arguments, never by position.
- Keep files under about 300 lines. If a module needs more, propose a split instead of writing a longer file.
- Data problems (bad JSON, bad save file, bad change) raise the exceptions defined in `models.py`, with a message saying what was wrong and where. Wrong arguments from our own code raise `ValueError`.

## Testing conventions

- One test file per module (`tests/test_<module>.py`). Run everything with `python -m pytest` from the repo root.
- A test file that would pass about 300 lines may be split by topic as `tests/test_<module>_<topic>.py` (for example `tests/test_engine_apply_changes.py`).
- Tests build worlds by hand with `tests/helpers.py`. They do not read the real `data/` files, except the tests for `content.py` and the end-to-end test.
- Every system module's tests must check that it (a) does not modify the world it is given, (b) gives the same changes for the same world, content and seed, and (c) copes with a world that has no colonists.
- End-to-end test (once `engine` exists): a seeded 30-day run compared with a saved result. If the result changes on purpose, update the saved result and say why in LOG.md.
- Code shared by a module's split test files goes in `tests/<module>_helpers.py` (not collected by pytest), never in another test file (D29).

## Changing a contract

1. Edit CONTRACTS.md first.
2. List every affected module in LOG.md, as a run of sessions that each leave the whole suite passing.
3. Update those modules one at a time, one session each, with their tests.

Code never gets ahead of CONTRACTS.md. A session may also touch other files only where its own change forces it: import lines and references to names it moves, test data folders and fixtures, and the end-to-end saved result (D17). It never changes another module's behaviour or another module's test expectations, and it lists every such file in its summary.

## A module is done when

- Its tests pass and the whole test suite still passes.
- `python -m outpost` still runs (once it exists).
- It follows the import rules and conventions above.
- It is committed and LOG.md is updated.
- The "Who owns what" table is still accurate.
