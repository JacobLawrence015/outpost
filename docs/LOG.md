# Outpost: Log

Update this after every module. Paste it into a session when the AI needs to know what exists and what was decided.

## Status

Phase 0 (setup) not started. Next up: module 1, `models.py`.

## Roadmap

Tick a box only when the module's tests pass, the whole suite passes, and the work is committed.

### Phase 0: Setup
- [ ] Repo, virtual environment, pytest, `.gitignore`, and the four docs committed

### Phase 1: Walking skeleton (the simplest working version of every piece)
- [ ] 1. `models.py` and `tests/test_models.py`
- [ ] 2. `tests/helpers.py`
- [ ] 3. `content.py`, `data/resources.json` and `tests/test_content.py`
- [ ] 4. `clock.py` and `tests/test_clock.py`
- [ ] 5. `people.py` and `tests/test_people.py`
- [ ] 6. `events.py`, `buildings.py` and `economy.py` as stubs, with tests (one short session)
- [ ] 7. `engine.py` and `tests/test_engine.py`
- [ ] 8. `persistence.py` and `tests/test_persistence.py`
- [ ] 9. `ui.py` and `tests/test_ui.py`
- [ ] 10. `__main__.py`: the first playable day
- [ ] 11. End-to-end test: a seeded 30-day run compared with a saved result

### Phase 2: Deepen (one module per session, in this order)
- [ ] Buildings and production (adds `BuildingDef`, `Content.buildings`, the `add_building` change)
- [ ] Events (adds `EventDef`, `Content.events`)
- [ ] Player orders: build, assign jobs
- [ ] Economy and supply ships
- [ ] Save-file robustness: version upgrades, corrupt files

### Phase 3: Expand
- [ ] Research tree
- [ ] Colonist personalities and relationships
- [ ] Raiders and defence
- [ ] Multiple settlements
- [ ] Scenarios and scoring
- [ ] Web front end

Each Phase 2 and Phase 3 item starts with a contract change, so update CONTRACTS.md first.

## Session log

One row per AI session. "Rounds" is how many times you pasted code or errors back before the tests passed.

| # | Date | Module | Rounds | Tests | Lines | Notes |
|---|------|--------|--------|-------|-------|-------|
|   |      |        |        |       |       |       |

## Decisions

- D1: Python standard library and dataclasses only; pytest is the one extra.
- D2: Systems propose `Change`s; only the engine applies them.
- D3: One seeded random generator per system per day, so modules cannot disturb each other's randomness and any day can be replayed.
- D4: All systems see the same start-of-day world.

## Where it strained (experiment notes)

Record every time the method struggled: a contract drifted from the code, the AI forgot an earlier decision, a bug only appeared when modules interacted, the AI said something worked and it didn't, a file grew too big to paste. Note how big the project was at that moment.

| Date | Size (modules / lines) | What happened | What fixed it |
|------|------------------------|---------------|---------------|
|      |                        |               |               |

## Size checkpoints

| Checkpoint | Date reached | Modules | Code lines | Tests | What changed at this size |
|------------|--------------|---------|------------|-------|---------------------------|
| ~1,000 lines |            |         |            |       |                           |
| ~5,000 lines |            |         |            |       |                           |
| ~15,000 lines |           |         |            |       |                           |
