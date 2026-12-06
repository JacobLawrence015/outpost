# Outpost: Log

Update this after every module. Paste it into a session when the AI needs to know what exists and what was decided.

## Status

Phase 1 (walking skeleton) in progress. Modules 1 (models.py), 2 (tests/helpers.py), 3 (content.py), 4 (clock.py), 5 (people.py), 6 (the events.py, buildings.py and economy.py stubs), 7 (engine.py), 8 (persistence.py), 9 (ui.py), 9b (engine.is_game_over) and 10 (__main__.py) done. The game is playable. Next up: module 11, the end-to-end test.

## Roadmap

Tick a box only when the module's tests pass, the whole suite passes, and the work is committed.

### Phase 0: Setup
- [x] Repo, virtual environment, pytest, `.gitignore`, and the four docs committed

### Phase 1: Walking skeleton (the simplest working version of every piece)
- [x] 1. `models.py` and `tests/test_models.py`
- [x] 2. `tests/helpers.py`
- [x] 3. `content.py`, `data/resources.json` and `tests/test_content.py`
- [x] 4. `clock.py` and `tests/test_clock.py`
- [x] 5. `people.py` and `tests/test_people.py`
- [x] 6. `events.py`, `buildings.py` and `economy.py` as stubs, with tests (one short session)
- [x] 7. `engine.py` (including `new_world`) and `tests/test_engine.py`
- [x] 8. `persistence.py` and `tests/test_persistence.py`
- [x] 9. `ui.py` and `tests/test_ui.py`
- [x] 9b. `engine.is_game_over` and `tests/test_engine_game_over.py` (reopens module 7 for one small addition)
- [x] 10. `__main__.py`: the first playable day
- [ ] 11. End-to-end test: a seeded 30-day run compared with a saved result

### Phase 2: Deepen (one module per session, in this order)
- [ ] Buildings and production (adds `BuildingDef`, `Content.buildings`, the `add_building` change).  First decide how old saves cope with new resources: a loaded world isn't checked against `content` (see "Where it strained", 2026-10-28).
- [ ] Events (adds `EventDef`, `Content.events`). First settle the same-day interaction problem in "Where it strained" (5 modules, 2026-10-27): people decides meals and deaths from the start-of-day world.
- [ ] Player orders: build, assign jobs
- [ ] Economy and supply ships
- [ ] Save-file version upgrades (bad and corrupt files are already rejected with clear messages, module 8)

### Phase 3: Expand
- [ ] Research tree
- [ ] Colonist personalities and relationships
- [ ] Raiders and defence
- [ ] Multiple settlements
- [ ] Scenarios and scoring (includes moving the starting colonists and their stats into data, replacing `COLONIST_NAMES` and the `START_*` constants)
- [ ] Web front end

Each Phase 2 and Phase 3 item starts with a contract change, so update CONTRACTS.md first.

## Session log

One row per AI session. "Rounds" is how many times you pasted code or errors back before the tests passed.

| # | Date | Module | Rounds | Tests | Lines | Notes |
|---|------|--------|--------|-------|-------|-------|
| 1 | 2026-10-26 | models.py | 0 | 98 | 143 + 295 tests | Shared types and errors per CONTRACTS.md. Tests pin every field's name, order, type and default, plus equality, frozenness, data-only and the error hierarchy. |
| 2 | 2026-10-26 | tests/helpers.py | 0 | 15 | 76 + 181 tests | make_colonist, make_world, make_content built by hand, no file reads. None = default, {} / () = empty; lists become tuples; resources dicts copied. Tests checked against 16 deliberately broken versions; all caught. |
| 3 | 2026-10-27 | content.py | 0 | 43 | 141 + 246 tests | load_content(data_dir) reads resources.json into Content in file order. Every bad-data case raises ContentError starting with the file path, then the entry (counted from 1) and its id once checked. Wrong shape counts as wrong type; true/false and 30.0 are not whole numbers. UTF-8, BOM allowed. Added data/resources.json (food, 30). Tests checked against 19 deliberately broken versions; all caught. |
| 4 | 2026-10-27 | clock.py | 0 | 33 | 44 + 125 tests | DAYS_PER_SEASON = 10; next_date and season_of on a repeating 40-day year (spring, summer, autumn, winter); both raise ValueError for day < 1. Only the value of day is checked, not its type. Season names are private (_SEASONS). Tests check the error type, not the message wording. Tests checked against 6 deliberately broken versions; all caught. |
| 5 | 2026-10-27 | people.py | 0 | 25 | 123 + 297 tests | propose() feeds living colonists in world.colonists order, 1 food each, no partial meals; non-eaters gain 20 hunger; those starting the day at hunger 80+ also lose 5 mood and 10 health. Missing food counts as 0. Change order: colonist by colonist (eater: food, hunger; non-eater: hunger, mood, health last so a death doesn't skip the mood change), then the shortage line, then death lines. Full amounts proposed; apply_changes clamps. content and rng unused. Tests checked against 22 deliberately broken versions; all caught. |
| 6 | 2026-10-27 | events.py, buildings.py, economy.py (stubs) | 0 | 15 | 86 + 192 tests | Each propose(world, content, rng) returns a new empty list for any world; arguments unused, no argument checks, never draws from rng. 5 tests per module: empty for default and no-colonist worlds, new list per call (a shared list would leak), world and content untouched (deepcopy), same seed gives same changes; one call uses keywords to pin the parameter names. Making any stub real will change the end-to-end 30-day result on purpose. Tests checked against 21 deliberately broken versions (7 per module); all caught. |
| 7 | 2026-10-27 | engine.py | 0 | 91 | 239 + 735 tests | new_world, make_rng, apply_changes, run_day. apply_changes enforces every column of the change table (adjust_resource field "", log target/field "" and amount 0), applies one change at a time with clamping in between, kills at health 0, skips dead colonists, and checks a change before skipping it. run_day checks orders first, gives each system its own rng named after its module, and lists every change in `applied`, skipped ones included. Errors give the index and source. 8 silent contract points decided and added to CONTRACTS.md. Tests split into four files to stay under 300 lines; system wiring tested with monkeypatched fakes. The v1 test fails on purpose when a stub gets real behaviour. Passed on Python 3.13 and 3.15b4. Tests checked against 31 deliberately broken versions; all caught. |
| 8 | 2026-10-28 | persistence.py | 0 | 122 | 302 + 699 tests | save_world and load_world, JSON with format_version 1. Saves go through a temporary file in the same folder, flushed to disk, then replace the real file, so a failed or interrupted save (even Ctrl+C) leaves the old save and no temporary file. LF line endings and a final newline, so a save is the same bytes on Windows and Linux. save_world runs load_world's checks first and raises ValueError on a rule-breaking world, so every save can be loaded. load_world is as strict as content.py and also checks the game's rules: day 1 or more, amounts 0 or more, colonist values 0 to 100, alive true/false, unique ids. Every SaveFileError starts with the path, names the place counting from 1, and ends with the bad value. JSON too big for Python to read also raises SaveFileError. Tests split into three files to stay under 300 lines. Passed on Python 3.10, 3.11, 3.12, 3.13 and 3.15b4 (Linux). Tests checked against 27 deliberately broken versions; all caught. |
| 9 | 2026-10-29 | ui.py | 0 | 96 | 127 + 551 tests | render, parse_command, show, ask, PROMPT and HELP_TEXT per contract and the "Decided before" block. render shows what it's given without checking: only the world's resources (content just names them), zero amounts included, log lines as-is after two spaces; `alive` alone decides "dead". parse_command is a fixed match on strip().lower(). ask returns "quit" on closed input and prints nothing extra; Ctrl+C and other errors pass through. The HELP_TEXT test checks e, s and q as separate words, since a plain letter check passes on "Commands" alone. Tests split into tests/test_ui_render.py and tests/test_ui_commands.py to stay under 300 lines. Passed on Python 3.11, 3.12 and 3.13 (Linux); 3.10 syntax checked only. Tests checked against 45 deliberately broken versions; all caught (a 46th couldn't change behaviour). |
| 9b | 2026-11-01 | engine.is_game_over | 0 | 28 | 13 + 179 tests (engine.py now 252) | is_game_over(world): True when no colonist in world.colonists is alive, so a world with no colonists, including a new game with no names, counts as over. Only the alive flag is read, never health (D14); food, date and buildings play no part. Never raises, never changes the world, keeps no state. No other engine function changed; the module docstring's summary line and "Decided here" list updated. 1 silent contract point decided and added to CONTRACTS.md. Passed on Python 3.13 and 3.15b4 (Linux); 3.10 compile-and-call check only (pytest couldn't run there). Tests checked against 10 deliberately broken versions; all caught. |
| 10 | 2026-11-01 | __main__.py | 0 | 21 | 92 + 297 tests | main(*, data_dir, save_path, seed) loads content first, offers the save only if the file exists (y in any case, spaces ignored, loads; anything else starts a new game), then loops: draw the screen (log of the day just run, none after a start or load), stop with GAME_OVER_TEXT if engine.is_game_over, else ask. end_day runs a day; save and unknown commands don't redraw; quit doesn't save. OutpostError shows its message and returns 1; nothing else is caught. A random seed is 0 to 2**31 - 1; `seed` is ignored when a save is loaded. Tests compare the whole output with an exact transcript built from the real engine and ui.render; three tests wrap engine.run_day to add a known log line or kill everyone. Extra tests: constants, logs don't pile up, save after a day saves the current world, death during a day, main() with no arguments. Tested against stand-ins written from the contracts, not the real modules. Passed on Python 3.10, 3.13, 3.14 and 3.15b4 (Linux). Tests checked against 27 deliberately broken versions; all caught. |

## Decisions

- D1: Python standard library and dataclasses only; pytest is the one extra.
- D2: Systems propose `Change`s; only the engine applies them.
- D3: One seeded random generator per system per day, so modules cannot disturb each other's randomness and any day can be replayed.
- D4: All systems see the same start-of-day world.
- D5: Test files import helpers with `from tests.helpers import ...`. It works with or without `tests/__init__.py`; `from helpers import ...` breaks if one exists.
- D6: A new game's first world is built by `engine.new_world`; `__main__` supplies the seed and the colonist names. Chosen over a separate `setup.py`, a world builder in `content.py`, or a new-game function in `persistence.py`, to avoid reopening finished modules. If `engine.py` nears 300 lines, split `new_world` out into `setup.py`.
- D7: Starting colonists are code in v1 (names in `__main__`, stats as `START_*` constants in `engine.py`). They move to data with scenarios.
- D8: Each system's random generator is seeded with its module name (`"events"`, `"buildings"`, `"people"`, `"economy"`). Renaming one changes all of that system's random outcomes and the end-to-end result.
- D9: `DayResult.applied` lists every change handed to `apply_changes`, including log changes, changes clamped to no effect, and changes skipped because the colonist was already dead.
- D10: `apply_changes` treats every column of the change table as a rule, so a malformed change from any system fails loudly rather than being ignored.
- D11: `save_world` refuses a world that `load_world` would reject (`ValueError`, before touching any file), so a bug can never replace a good save with one the game can't load.
- D12: Save files are written as bytes with LF line endings, so the same world gives the same file on every system.
- D13: Game over is `engine.is_game_over(world)` (no living colonists), checked by `__main__` before each command. It lives in the engine so the rule is tested; `run_day` still runs on a finished world and stopping is the caller's job.
- D14: A colonist's `alive` flag alone says whether they're alive: `ui.render` and `engine.is_game_over` never look at health. Only `apply_changes` links the two, setting `alive` to False when a health change leaves health at 0.
- D15: `__main__` picks a new game's seed with `random.randrange(2**31)` (0 to 2,147,483,647, safe for any JSON reader). The `seed` argument only affects new games; a loaded game keeps the seed in its save.
- D16: `__main__`'s tests compare the whole printed output with an exact transcript, so they depend on `ui.show` adding one newline and `ui.ask` printing its prompt with no newline. Changing either means updating tests/test_main.py.

## Where it strained (experiment notes)

Record every time the method struggled: a contract drifted from the code, the AI forgot an earlier decision, a bug only appeared when modules interacted, the AI said something worked and it didn't, a file grew too big to paste. Note how big the project was at that moment.

| Date | Size (modules / lines) | What happened | What fixed it |
|------|------------------------|---------------|---------------|
| 2026-10-26 | 1 module / 438 lines | tests/test_models.py is 295 lines, so adding BuildingDef and EventDef will push it past the ~300-line rule. | Not yet fixed. That session must choose between longer test files and splitting the models tests. |
| 2026-10-26 | 1 module / 438 lines | Facts other modules need (resources dicts are mutable, deepcopy snapshots, list vs tuple) were only in the chat. | Added a "Notes for modules that use these types" block to the models.py section of CONTRACTS.md. |
| 2026-10-26 | 2 modules / 695 lines | The helpers contract didn't say how test files import it, or what an empty argument means. | Added a "Use" line to the tests/helpers.py section of CONTRACTS.md. |
| 2026-10-26 | 2 modules / 695 lines | Every future test file uses the helpers, but the brief only said to paste the models.py section and the module's own section. | Added the tests/helpers.py section to the paste list in PROJECT_BRIEF.md. |
| 2026-10-27 | 3 modules / 1,082 lines | Brief rule 4 (file path as a comment on line 1) can't work for JSON, which has no comments. | Path went in the heading above the block. Add "for JSON files, put the path in the heading above the block instead" to rule 4 in PROJECT_BRIEF.md. |
| 2026-10-27 | 3 modules / 1,082 lines | content.py's validation rules (message format, wrong shape counts as wrong type, empty list / empty strings / zero allowed, UTF-8 with BOM) were assumptions only in the chat. buildings.json and events.json will need the same rules. | Not yet fixed. Copy them into the content.py section of CONTRACTS.md. |
| 2026-10-27 | 3 modules / 1,082 lines | The content.py session saw only the content.py section of CONTRACTS.md, so it reported "no module builds the first World" as a gap. It already exists: engine.new_world(content, seed, colonist_names), module 7. Cost one round trip to the control AI; no code changed. | Added a "Who owns what" table to ARCHITECTURE.md, which every session gets, so ownership is visible without the other modules' sections. |
| 2026-10-27 | 4 modules / 1,251 lines | The clock.py contract's Raises line didn't say which functions raise ValueError. Settled in the chat (both do). | Changed the Raises line in the clock.py section of CONTRACTS.md to name both functions. |
| 2026-10-27 | 4 modules / 1,251 lines | Season names exist only inside clock.py, and content.py may only import models. If a data file ever names a season (e.g. a winter-only event), content.py can't check it. | Not yet fixed. Decide when writing the events contract; the names probably move into models. |
| 2026-10-27 | 5 modules / 1,671 lines | The people.py contract didn't fix the order of the changes, but the order is visible: it sets the order of log lines, and because apply_changes skips changes to dead colonists, it decides which changes a dying colonist gets. Settled in the chat and pinned by the tests. | Added a change-order line and a no-partial-meals line to the people.py section of CONTRACTS.md. |
| 2026-10-27 | 5 modules / 1,671 lines | D4 (all systems see the start-of-day world) means people decides meals and deaths before other systems' changes land. Once events, buildings or economy can change food or health on the same day, a colonist can eat food another system already removed (food clamps at 0, so the meal is free), and "has died of hunger" can be wrong (another system heals them) or missing (another system's damage kills them). | Not yet fixed. Decide when writing the events contract. One option: apply_changes writes the death line when it sets alive to False, and people drops its own. |
| 2026-10-27 | 6 modules / 1,949 lines | The AI said the section's "same signature as `people`" pointed at a section the session didn't have, and told me to fix CONTRACTS.md. The section already spells the signature out after the colon, so nothing was missing. Caught two turns later when asked to explain the steps; no code or docs changed. | Re-read the section before acting on a contract fix the AI proposes. |
| 2026-10-27 | 7 modules / 2,923 lines | The engine contract was silent on 8 points: what `applied` holds, whether unused change fields are checked, check-before-skip, what "unknown resource" means, the death rule, rng names, order details, error message format. All decided in the chat. | Pasted the "Decided in the engine session" block into the engine.py section of CONTRACTS.md. |
| 2026-10-27 | 7 modules / 2,923 lines | engine's tests came to ~970 lines, which broke both "one test file per module" and the ~300-line rule. | Split into tests/test_engine_{new_world,apply_changes,run_day,systems}.py. Added a line to ARCHITECTURE.md's testing conventions allowing tests/test_<module>_<topic>.py when one file would pass 300 lines. |
| 2026-10-27 | 7 modules / 2,923 lines | Two jobs have no owner in "Who owns what": game over (run_day keeps running days after everyone has died) and the end-to-end test (it needs content.py and a format for the saved result). | Added both rows to "Who owns what". Game over → `engine.is_game_over` (roadmap 9b, D13); end-to-end test → roadmap item 11.|
| 2026-10-27 | 7 modules / 2,923 lines | Python only guarantees that `rng.random()` gives the same numbers across versions; `randint`, `choice` and `shuffle` can change after an upgrade, which would shift the saved end-to-end result for no game reason. | Not yet fixed. Mention it in the events contract (prefer `random()`, or note the Python version next to the saved result). |
| 2026-10-28 | 8 modules / 3,924 lines | The persistence contract was silent on a few points even after the "Decided before" block: what save_world does with a rule-breaking world, the exact message wording and place names, line endings, and JSON that Python can't read (huge numbers, deep nesting). All decided in the chat. | Pasted the "Decided in the persistence session" block into the persistence.py section of CONTRACTS.md. |
| 2026-10-28 | 8 modules / 3,924 lines | The AI's environment runs Linux, not Windows, so the tests were never run on the system they're for. Windows words "folder instead of a file" errors differently, so those two tests only check the start of the message. | Run the whole suite on Windows before ticking. |
| 2026-10-28 | 8 modules / 3,924 lines | Two jobs have no owner in "Who owns what": creating a saves folder (save_world doesn't create folders), and checking that a loaded save's resource ids exist in data/ (persistence may only import models). | Saves folder: not needed in v1 (`SAVE_PATH` is in the working directory). Resource-id check: deferred to Phase 2, attached to the buildings item; a mismatch fails loudly with a `ChangeError` meanwhile. Both written into the `__main__.py` section.|
| 2026-10-29 | 9 modules / 4,602 lines | The agreed check "HELP_TEXT must mention e, s and q" would have proved nothing if written the obvious way: the letters e and s are inside "Commands". Caught by the AI before writing the test. | Test matches whole words. Agreed tests that check text need saying how, not just what. |
| 2026-10-29 | 9 modules / 4,602 lines | The AI's environment could no longer download packages or Python versions, so ui ran only on 3.11 to 3.13, where module 8 had also covered 3.10 and 3.15b4. What the AI can test changes from session to session. | Run the whole suite on Windows before ticking (already the rule), and record in each row which versions the AI actually ran. |
| 2026-11-01 | 9 modules / 4,794 lines | The is_game_over bullet didn't say whether "alive" means the alive flag or health above 0. They only disagree in a world the engine didn't make (health 0 but still marked alive). The engine's Purpose line also still listed only its first three jobs. | Decided in the chat: the flag only, as ui's render already does (D14). Added to "Decided in the engine session" in CONTRACTS.md, and "say when the game is over" added to the Purpose line. |
| 2026-11-01 | 9 modules / 4,794 lines | engine.py is 252 lines after adding is_game_over, close to the ~300-line rule. | Not yet fixed. Before the next engine change (probably add_building in Phase 2), split new_world out into setup.py as D6 says. |
| 2026-11-01 | 10 modules / 5,183 lines | The __main__ session didn't have the real engine, ui, persistence or content, only their contract sections, so it tested against stand-ins it wrote from those contracts. A gap between a contract and the real module would only show on the human's machine. | Run the whole suite on Windows before ticking (already the rule). The tests build expected screens from the real ui.render and engine, so most real-module differences can't break them. |
| 2026-11-01 | 10 modules / 5,183 lines | The __main__ contract was silent on the random seed's range, what `seed` does when a save is loaded, and what happens to an order kind main doesn't know. Decided in the chat. | Pasted the "Decided in the __main__ session" block into the __main__.py section of CONTRACTS.md. |
| 2026-11-01 | 10 modules / 5,183 lines | Only `y` loads a save, so a player who types `yes` gets a new game, and a later `save` overwrites the old save without warning. Implemented as the contract says. | Not yet fixed. Consider accepting `yes` too, or asking before overwriting a save (a contract change). |
| 2026-11-01 | 10 modules / 5,183 lines | One of the AI's deliberately broken versions had a syntax error, so it "failed" at collection rather than being caught by a test. Caught by the AI and rerun; no code changed. | Broken-version checks need to fail on a test, not on import. |

## Size checkpoints

| Checkpoint | Date reached | Modules | Code lines | Tests | What changed at this size |
|------------|--------------|---------|------------|-------|---------------------------|
| ~1,000 lines | 2026-10-27 | 3 | 284 code + 798 tests | 156 | Nothing broke yet: every session passed first time. Loose ends were docs, not code (see Where it strained). |
| ~5,000 lines | 2026-11-01 | 10 | 1,310 code + 3,873 tests | 587 | Still first-time passes. The game is now playable end to end. The strain moved from code to context: the AI tests against stand-ins built from contracts, not the real modules, and engine.py (252) and persistence.py (302) are near the 300-line limit. |
| ~15,000 lines |           |         |            |       |                           |
