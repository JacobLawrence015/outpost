# Outpost: Architecture

Outpost is a text-based colony simulation. A small group of colonists survives on a hostile planet, and the player advances one day at a time, managing supplies, people and buildings. It is written in Python 3.10+ using only the standard library, plus pytest for tests.

It is also an experiment: how large can a project get when an AI writes all the code, one small module at a time, and a human only does the admin? Until session 22 the human pasted code and test results between a chat and the files; from session 23 Claude Code writes the files and runs the tests itself, and the human checks and commits (D36). That is why the structure is strict. Every module is a jigsaw piece with fixed edges, defined in CONTRACTS.md.

## The two rules

1. **Engine in code, content in data.** Resources, buildings and events are defined in JSON files in `data/`. Code interprets them and never hard-codes them, so adding content should not mean changing the engine. (v1 exceptions: the starting colonists are code, not data. Their names are in `__main__` and their starting stats are constants in `setup.py`. They move to data with scenarios. And `people` needs a resource with the id `food`, so `content` refuses data without one.)
2. **Systems propose, the engine applies.** Each system module (`people`, `buildings`, `events`, `economy`) reads the world and returns a list of `Change` objects. A system never creates or modifies a `World`; only `engine.apply_changes` applies changes. (Other modules build worlds from scratch: `new_world` for a new game, `persistence.load_world` from a save, and `run_day` moves the date.)

## Folder layout

```
outpost-project/         repo root
  CLAUDE.md              the standing instructions Claude Code reads every session (D36)
  .claude/settings.json  Claude Code's permissions: docs/, notes/ and CLAUDE.md locked
  docs/                  ARCHITECTURE.md, CONTRACTS.md, LOG.md, LOG_ARCHIVE.md, PROJECT_BRIEF.md
  notes/                 one note per session (NN.txt), written by the control chat
  reports/               one report per session (NN.md), written by Claude Code
  data/                  resources.json and buildings.json, and events.json from session 25
  outpost/               the Python package
    __init__.py          empty
    __main__.py          composition root and main loop; no game rules
    models.py            shared data types and names (the jigsaw edges)
    content.py           loads and validates data/*.json
    datafiles.py         the rules every data file shares, used only by content (session 24)
    clock.py             dates and seasons
    people.py            system: colonist needs
    buildings.py         system: production and upkeep
    events.py            system: random events
    economy.py           system: trade and prices
    engine.py            runs one day; applies changes
    setup.py             new game's first world; fitting a loaded world to the data
    persistence.py       save and load
    ui.py                text screens, command parsing, and the only print/input
  tests/                 test files per module (split by topic when long), helpers.py,
                         <module>_helpers.py files shared by a module's split tests (D29),
                         test_end_to_end.py, and expected/ (the end-to-end saved result)
  tools/                 make_prompt.py: builds one session's prompt to paste (session 19;
                         not needed when sessions run in Claude Code)
```

Run the game with `python -m outpost` and the tests with `python -m pytest`, both from the repo root.

## Who owns what

Every session reads this file but only some contract sections: the `models.py` and `tests/helpers.py` sections, its own, and those of the modules it uses. If a job isn't in this table, assume nobody owns it yet: stop and ask (in Claude Code, stop and say so in the report).

| Job | Owner |
|---|---|
| Load and validate data files, including cross-checks between them | `content` (with `datafiles` for the rules every file shares, from session 24) |
| Create the first `World` for a new game, including starting buildings | `setup.new_world` (`__main__` supplies the seed and the colonist names) |
| Fit a loaded world to the data (add missing resources, refuse unknown ids) | `setup.fit_world`, called by `__main__` straight after loading |
| Run one day and apply changes | `engine.run_day`, `engine.apply_changes` |
| Dates and seasons | `clock` |
| Colonist needs (food, hunger, health) | `people` |
| Random events; production and upkeep; trade | `events`; `buildings`; `economy` |
| Log a colonist's death | the system whose changes cause it |
| Save and load | `persistence` |
| Screens, command and yes/no parsing, all print and input | `ui` |
| Wiring, seed choice, main loop, the starting crew's names | `__main__` |
| Decide whether the game is over (no living colonists) | `engine.is_game_over`; `__main__` checks it before each command and stops |
| The end-to-end 60-day test | `tests/test_end_to_end.py`; with the `content` tests, the only tests that read the real `data/` files |
| Build a session's prompt from the docs and files | `tools/make_prompt.py` (session 19) |

## One day, step by step

`engine.run_day(world, content, orders)` does this, in order:

1. Check the orders. In v1 the only order the engine accepts is `end_day`.
2. Run the systems one after another, in this fixed order: `events`, `buildings`, `people`, `economy`. For each one: make its random generator with `make_rng(world.seed, world.date.day, system_name)` (the start-of-day date), call its `propose(current, content, rng)`, and apply its changes at once with `apply_changes`. Each system plans from the world the systems before it left, so food a building used up is gone before `people` hands out meals. (D20)
3. Move the date on with `clock.next_date`.
4. Return a `DayResult`: the new world, every change handed to `apply_changes` in order (including changes skipped because their colonist was already dead), and the log lines for the player (the text of the `log` changes).

## Who may import what

| Module | May import from the project |
|---|---|
| `models` | nothing |
| `clock`, `persistence`, `setup`, `datafiles` (session 24) | `models` |
| `content` | `models`, `datafiles` (from session 24; `models` only before) |
| `ui` | `models`, `clock` |
| `people`, `buildings`, `events`, `economy` | `models`, `clock` |
| `engine` | `models`, `clock`, the four system modules |
| `__main__` | everything |
| `tools/make_prompt.py` | nothing (standard library only; not part of the game) |

No system imports another system. Nothing but `__main__` imports `engine`, and nothing but `content` imports `datafiles`. If a module seems to need something from a sibling, that data belongs in `models` or in the `World`, so raise it as a contract change.

## Coding conventions

- Type hints on every function. Data types are `@dataclass(frozen=True)`, with tuples rather than lists inside them.
- No global mutable state. In the game package, no `print` or `input` outside `ui.py`, and no file access outside `content.py` and `datafiles.py`, `persistence.py` and the save-file check in `__main__.py`. Scripts in `tools/` read files and print as their contracts say.
- Randomness comes only from a `random.Random` instance passed in; never call module-level `random` functions. The one exception: `__main__` picks the seed for a new game. Systems use only the generator's `random()` method, because Python keeps its numbers the same across versions while `randint`, `choice`, `shuffle` and the rest may change (D37).
- Each file except the empty `outpost/__init__.py` starts with a docstring saying what it is for and which CONTRACTS.md section it implements. Docstrings point at the contract rather than restating it, and explain only what the code itself needs explaining, so a contract change has one place to update.
- A new field on a shared dataclass goes last, with a default (`field(default_factory=dict)`, `()` and so on), so existing code and tests keep working until their own session. Build dataclasses from data with keyword arguments, never by position.
- A yes/no question's "no" must be the safe way out, because closed input answers no (`ui.ask` returns `"quit"`, which `ui.parse_yes_no` reads as no). A question like "Really quit?" whose no goes back to the prompt would loop forever.
- Files use LF line endings. The root `.gitattributes` (`* text=auto`) makes Git store every text file with LF whatever the working copy has, so a delivered file never needs to match the line endings of the one it replaces.
- Keep files under about 300 lines. If a module needs more, propose a split instead of writing a longer file.
- Data problems (bad JSON, bad save file, bad change) raise the exceptions defined in `models.py`, with a message saying what was wrong and where. Wrong arguments from our own code raise `ValueError`.

## Testing conventions

- One test file per module (`tests/test_<module>.py`). Run everything with `python -m pytest` from the repo root.
- A test file that would pass about 300 lines may be split by topic as `tests/test_<module>_<topic>.py` (for example `tests/test_engine_apply_changes.py`).
- Tests build worlds by hand with `tests/helpers.py`. They do not read the real `data/` files, except the tests for `content.py` and the end-to-end test.
- Every system module's tests must check that it (a) does not modify the world it is given, (b) gives the same changes for the same world, content and seed, and (c) copes with a world that has no colonists.
- End-to-end test (once `engine` exists): a seeded 60-day run compared with a saved result. If the result changes on purpose, update the saved result and say why in the session's report, which goes into LOG.md.
- Code shared by a module's split test files goes in `tests/<module>_helpers.py` (not collected by pytest), never in another test file (D29).

## Changing a contract

1. Edit CONTRACTS.md first.
2. List every affected module in LOG.md, as a run of sessions that each leave the whole suite passing.
3. Update those modules one at a time, one session each, with their tests.

Each CONTRACTS.md section describes the code as it is now; the history stays in LOG.md. A decision goes into the part of the section it belongs to and replaces any text it contradicts. Don't add it as a new block after the old text (D30).

Code never gets ahead of CONTRACTS.md. A session may also touch other files only where its own change forces it: import lines and references to names it moves, test data folders and fixtures, and the end-to-end saved result (D17). It never changes another module's behaviour or another module's test expectations, and it lists every such file in its summary.

## A module is done when

- Its tests pass and the whole test suite still passes.
- `python -m outpost` still runs (once it exists).
- It follows the import rules and conventions above.
- It is committed, and its session is in LOG.md (from session 23, through its report in `reports/`, which the control folds into LOG.md, D36).
- The "Who owns what" table is still accurate.
