# Outpost: Contracts

The exact inputs, outputs and rules of every module. This file is the source of truth: code follows it, never the other way round. To change it, follow "Changing a contract" in ARCHITECTURE.md.

Labels: **v1** is what the walking skeleton needs. **Stub** means v1 returns an empty result and the real behaviour comes later. **Later** means not built yet. **(session N)** marks a contract that session N builds: until then the code doesn't have it, so a session with a lower number must not build it early.

---

## models.py: shared types

Data only, with no logic beyond what dataclasses give for free. All types are frozen dataclasses. Collections inside them are tuples, except the `resources` mappings, which are dicts that must be treated as read-only.


### Time


```python
@dataclass(frozen=True)
class Date:
    day: int                          # day number since landing, starting at 1
```

### The world

```python
@dataclass(frozen=True)
class Colonist:
    id: str                           # unique in the world, e.g. "c1"
    name: str
    health: int                       # 0 to 100
    hunger: int                       # 0 to 100; 0 is full, higher is worse
    mood: int                         # 0 to 100
    alive: bool

@dataclass(frozen=True)
class Building:
    id: str                           # unique in the world, e.g. "b1"
    type_id: str                      # keys into Content.buildings

@dataclass(frozen=True)
class World:
    seed: int
    date: Date
    resources: dict[str, int]         # resource id -> amount, never negative
    colonists: tuple[Colonist, ...]
    buildings: tuple[Building, ...]
```

### Changes (what systems propose)

```python
@dataclass(frozen=True)
class Change:
    kind: str                         # one of the kinds in the table below
    target: str                       # id of the thing changed; "" for log
    field: str                        # attribute changed; "" if unused
    amount: int                       # signed change; 0 if unused
    reason: str                       # why it was proposed; for "log", the text shown to the player
    source: str                       # proposing module: "people", "events", ...
```

| kind | target | field | amount | what `apply_changes` does |
|---|---|---|---|---|
| `adjust_resource` | resource id | `""` | signed change | adds `amount` to the resource; a result below 0 raises `ChangeError` (session 12; until then the result is clamped at 0) |
| `adjust_colonist` | colonist id | `health`, `hunger` or `mood` | signed change | adds `amount`; the result is clamped to 0-100; if health reaches 0 the colonist's `alive` becomes False; changes to a colonist who is not alive are skipped |
| `log` | `""` | `""` | 0 | leaves the world unchanged; `reason` is shown to the player |

An unknown kind, an unknown resource or colonist id, or an unknown field raises `ChangeError`. New kinds are added to this table (a contract change) when a module needs them. Planned for the "Player orders" item: `add_building`, `set_job`. The buildings item adds no new kind: starting buildings come from `new_world`, and production and upkeep use `adjust_resource`.

### Orders (what the player asks for)

```python
@dataclass(frozen=True)
class Order:
    kind: str                         # v1: "end_day", "save", "quit"
    target: str = ""
    args: tuple[str, ...] = ()
```

Only `end_day` ever reaches the engine. `save` and `quit` are handled by `__main__`.

### Results

```python
@dataclass(frozen=True)
class DayResult:
    world: World                      # the world after the day
    applied: tuple[Change, ...]       # every change handed to apply_changes, in order, skipped ones included
    log: tuple[str, ...]              # lines to show the player, in order
```

### Content definitions (loaded from data files)

```python
@dataclass(frozen=True)
class ResourceDef:
    id: str
    name: str
    start_amount: int

@dataclass(frozen=True)
class Content:
    resources: dict[str, ResourceDef] # keyed by resource id
```

**(session 13)** Building types. `BuildingDef` is new; `Content.buildings` is added last, with a default, so every existing `Content(resources=...)` keeps working:

```python
@dataclass(frozen=True)
class BuildingDef:
    id: str
    name: str
    produces: dict[str, int]          # resource id -> amount made per day
    upkeep: dict[str, int]            # resource id -> amount used per day
    start_count: int                  # how many a new colony starts with

@dataclass(frozen=True)
class Content:
    resources: dict[str, ResourceDef]                                      # keyed by resource id
    buildings: dict[str, BuildingDef] = field(default_factory=dict)       # keyed by building type id
```

Later: `EventDef`, with `Content.events` (also last, with a default).

### Errors

`OutpostError(Exception)` is the base class. Subclasses: `ContentError`, `ChangeError`, `OrderError`, `SaveFileError`.

### Notes for modules that use these types

- `resources` dicts (and, from session 13, `BuildingDef.produces`, `BuildingDef.upkeep` and `Content.buildings`) are the only mutable parts. Never write into one; to change amounts, build a new dict (`dict(world.resources)`), because `dataclasses.replace` keeps the same dict object.
- A test that checks a system "does not modify the world" must snapshot with `copy.deepcopy(world)` before calling `propose`, then compare. `before = world` compares the world with itself and always passes.
- Types aren't checked at runtime. A list where a tuple belongs is accepted but compares unequal to the tuple version, so code that builds these types from JSON must turn lists into tuples.
- `World`, `BuildingDef`, `Content` and `DayResult` can't be hashed (they hold dicts), so don't use them as dict keys or in sets.

**Tests must cover:** each type can be built and compared for equality; assigning to a field raises `dataclasses.FrozenInstanceError`; each error class is a subclass of `OutpostError`. From session 13 also: `BuildingDef`; `Content(resources=...)` alone gets an empty `buildings` dict, a new one each time (not shared between instances); `buildings` is the last field.
**Tests live in:** `tests/test_models_world.py` (Date, Colonist, Building, World), `tests/test_models_changes.py` (Change, Order, DayResult), `tests/test_models_content.py` (ResourceDef, BuildingDef, Content) and `tests/test_models_errors.py` (the error classes, and the check that `models.py` defines nothing else). When a type is added or removed, update the `CONTRACT` and `SAMPLES` tables in its file, and `DATA_TYPES` in `tests/test_models_errors.py`.

---

## tests/helpers.py: shared test builders

**Public:**
- `make_colonist(id="c1", name="Ava", health=100, hunger=0, mood=70, alive=True) -> Colonist`
- `make_world(seed=1, day=1, resources=None, colonists=None, buildings=()) -> World`: by default `resources={"food": 30}` and three colonists, `c1`, `c2` and `c3`, named Ava, Ben and Cleo.
- `make_content() -> Content`: one resource, `food`, named "Food", start amount 30.

**Rule:** helpers build values by hand and never read files.

**Use:** import with `from tests.helpers import make_colonist, make_content, make_world`. In `make_world`, `None` means the default; `resources={}` gives no resources and `colonists=()` gives no colonists. Lists become tuples and `resources` is copied. `make_content()` has no building types; tests that need them build `BuildingDef`s by hand.

---

## content.py

**Purpose:** load and validate the JSON files in a data folder.
**Public:** `load_content(data_dir: Path) -> Content`
**Reads:** `resources.json` in `data_dir`: a list of objects `{"id": str, "name": str, "start_amount": int}`. Extra fields are ignored.
**Returns:** a `Content` whose `resources` are keyed by id, in file order.
**Raises:** `ContentError` for a missing file, invalid JSON, a missing or wrongly typed field, a negative `start_amount`, or a duplicate id. The message names the file and the entry.
**Messages:** every `ContentError` message starts with the file's path. A problem inside an entry then names it as `entry N`, counting from 1 in file order, plus `(id "x")` once the id itself is valid. Example: `data/resources.json: entry 2 (id "water"): missing "start_amount"`. Invalid JSON gives the line and column. Messages are shown to the player as they are.
**Types:** a top level that isn't a list, or an entry that isn't an object, counts as wrongly typed. `true`/`false` and decimals such as `30.0` are not whole numbers.
**Allowed:** an empty list (no resources), empty strings for `id` and `name`, and a `start_amount` of 0.
**Encoding:** files are read as UTF-8, and a UTF-8 byte order mark is allowed. Any other encoding, or any other failure to read the file, raises `ContentError`.
**Later files:** `buildings.json` (session 14, below) and `events.json` follow the same rules.
**Must not:** keep state, or read anything outside `data_dir`.
**v1 data:** `data/resources.json` holds one resource: `{"id": "food", "name": "Food", "start_amount": 30}`.
**Tests must cover:** a valid file; every `ContentError` case above; extra fields ignored; file order preserved. Use `tmp_path` for the test data folders.

**(session 14) Building types, the required `food`, and cross-checks:**
- `buildings.json` in `data_dir` is optional: a missing file means no building types. When present it is a list of objects `{"id": str, "name": str, "produces": {resource id: int}, "upkeep": {resource id: int}, "start_count": int}`, read with the same rules as `resources.json` (messages, types, encoding, extra fields ignored). `Content.buildings` is keyed by id in file order, and each `produces` and `upkeep` dict keeps file order.
- In `produces` and `upkeep`, every key must be a resource id from `resources.json` and every amount a whole number of at least 1. Either dict may be empty. `start_count` is a whole number of 0 or more. Building ids must be unique; they may repeat a resource id.
- An unknown resource id is a `ContentError` naming the file, the entry and the field. Example: `data/buildings.json: entry 1 (id "hydroponics"): "upkeep" names unknown resource "power"`.
- `resources.json` must contain a resource with the id `food`, because `people` depends on it (ARCHITECTURE rule 1). Without it: `data/resources.json: no resource with id "food" (the game needs it)`. So an empty `resources.json` is no longer allowed (this replaces "an empty list" in the Allowed line above).
- Later data files (`events.json`) are optional in the same way.
- JSON that Python can't read (very deep nesting, a number over 4,300 digits) raises `ContentError` with a message saying so, as `persistence` does, instead of a traceback or "invalid JSON".
- Messages from the shared reader must not say "resources" when the file is `buildings.json`.
- **v1 data:** add `data/buildings.json` with one building type: `{"id": "hydroponics", "name": "Hydroponics bay", "produces": {"food": 2}, "upkeep": {}, "start_count": 1}`. Nothing uses it until sessions 15 and 18, so the end-to-end result doesn't change.
- **Other files this session may touch:** if `tests/test_end_to_end.py` checks that only `data/resources.json` is opened, widen that check to any file in `data/`, which is what its contract says.
- **Tests must cover:** a valid buildings file; no buildings file; each new `ContentError` case (missing or wrongly typed fields, an amount below 1, a negative `start_count`, a duplicate id, an unknown resource id in `produces` and in `upkeep`); `food` missing; deep nesting and a huge number in each file; file order kept in `buildings` and in each dict.
**Decided in the content session (14):**
- resources.json is checked completely (entries, then `food`) before buildings.json is read. Inside an entry, fields are checked in the order listed (id, name, produces, upkeep, start_count); inside produces and upkeep, pairs in file order, the resource id before its amount. A duplicate id is reported after the entry's own fields pass. The first problem found is the one reported.
- `[]` in buildings.json means no building types, like a missing file. Only a missing file counts as missing: a buildings.json that exists but can't be read is a `ContentError`.
- Ids match exactly: `"Food"` is not `food`, and a building id is never a resource id.
- A key repeated inside one JSON object follows Python's `json`: the last one wins, silently.
- Messages: `Python can't read this JSON: it is nested too deeply` / `...: a number in it has more than 4300 digits`; `"produces" must be an object {...}, got ...`; `"produces" amount for "food" must be a whole number, got ...` / `must be at least 1, got 0`; `"start_count" must not be negative, got -1`; for buildings.json, `the file must hold a list [...] of building types`.
- A bad value nested too deeply to quote back is shown as `[...]` or `{...}` (D28).

---

## clock.py

**Purpose:** dates and seasons.
**Public:**
- `DAYS_PER_SEASON = 10`
- `next_date(date: Date) -> Date`: the following day.
- `season_of(date: Date) -> str`: `"spring"`, `"summer"`, `"autumn"` or `"winter"`. Days 1-10 are spring, 11-20 summer, 21-30 autumn, 31-40 winter, then the cycle repeats.

**Raises:** `ValueError` from both `next_date` and `season_of` if `date.day` is below 1.
**Tests must cover:** day 1; the first and last day of each season; the wrap from day 40 to day 41 (spring again); a far-future day; the `ValueError` case.

---

## people.py (system)

**Purpose:** the colonists' daily needs: eating, hunger, health.
**Public:** `propose(world: World, content: Content, rng: random.Random) -> list[Change]`
**Reads:** `world.colonists` and `world.resources["food"]` (treat a missing `food` entry as 0).
**Returns:** changes only. It never modifies the world it is given.
**Constants:** `FOOD_PER_COLONIST = 1`, `HUNGER_RELIEF = 30`, `HUNGER_GAIN = 20`, `STARVING_HUNGER = 80`, `STARVATION_HEALTH_LOSS = 10`, `STARVATION_MOOD_LOSS = 5`.
**v1 behaviour:**
- Only living colonists act.
- Food is handed out in the order colonists appear in `world.colonists`, `FOOD_PER_COLONIST` each, until it runs out.
- A colonist who eats: `adjust_resource` on `food` of `-FOOD_PER_COLONIST`, and `adjust_colonist` on `hunger` of `-HUNGER_RELIEF`.
- A colonist who cannot eat: `adjust_colonist` on `hunger` of `+HUNGER_GAIN`. If their hunger at the start of the day is `STARVING_HUNGER` or more, they also lose `STARVATION_HEALTH_LOSS` health and `STARVATION_MOOD_LOSS` mood.
- If a starving colonist's health would reach 0 today, add a `log` change with the text `"<name> has died of hunger."` (using the colonist's name).
- If anyone could not eat, add one `log` change with the text `"Not enough food for everyone today."`
- Change order: colonist by colonist, in `world.colonists` order. An eater: `food`, then `hunger`. A colonist who goes without: `hunger`, then `mood`, then `health` (health last, so a death doesn't make `apply_changes` skip the mood change). Log changes come last: the shortage line, then death lines in colonist order.
- A colonist eats only if a full `FOOD_PER_COLONIST` is left; there are no partial meals. Amounts are always the full constants; `apply_changes` does the clamping.

**Tests must cover:** plenty of food; exactly enough; not enough (check who goes without); no food at all; a missing `food` entry; dead colonists ignored; starvation damage; the death log line; no colonists; and the standard system checks in ARCHITECTURE.md.

---

## events.py, buildings.py, economy.py (systems)

All three have the same signature as `people`: `propose(world: World, content: Content, rng: random.Random) -> list[Change]`.

**v1 (stub; buildings only until session 18):** each returns a new empty list on every call, for any world. Each has its own test file (`tests/test_events.py`, `tests/test_buildings.py`, `tests/test_economy.py`). Tests: an empty list for a default world and for a world with no colonists, a different list object on each call, and the standard system checks in ARCHITECTURE.md.

**Later:**
- `events`: reads `content.events` and picks events with `rng`. Returns each event's effects as changes, plus a `log` change with the event text, and logs any death its own changes cause. Before its contract: decide where season names live (content can't import `clock`), which `rng` methods it may use (only `random()` keeps its numbers across Python versions), and where small `Change` builders shared by systems live (LOG.md).
- `buildings`: real from session 18; see the `buildings.py` section below.
- `economy`: trade offers, price changes, supply ship visits.

---

## buildings.py (system, session 18)

**Purpose:** each building's daily upkeep and production.
**Public:** `propose(world: World, content: Content, rng: random.Random) -> list[Change]`, as for the other systems.
**Reads:** `world.buildings`, `world.resources`, `content.buildings`, and `content.resources` for names in log lines.
**v1 behaviour:**
- Buildings act one at a time, in `world.buildings` order, against a running store that starts as `world.resources` (a missing resource counts as 0).
- A building whose `type_id` isn't in `content.buildings` raises `ContentError` naming the building's id and type. (`setup.new_world` and `setup.fit_world` make this impossible in a real game.)
- If the running store holds every `upkeep` amount in full, the building runs: `adjust_resource` of minus each upkeep amount, in `upkeep` order, then plus each `produces` amount, in `produces` order. The store is updated as it goes, so one building's output can pay a later building's upkeep the same day.
- Otherwise the building is idle today: no upkeep, no production, and a `log` change with the text `"<building name> (<building id>) is idle: not enough <resource name>."`, naming the first upkeep resource that is short (its name from `content.resources`, or its id).
- Change order: building by building (upkeep, then production), then the idle lines in building order.
- It never draws from `rng`.
**Tests must cover:** production only; upkeep it can pay; upkeep it can't (idle line, no resource changes); two buildings where the first one's output pays the second one's upkeep; two buildings short of the same upkeep resource (the first runs, the second idles); an unknown type; no buildings; and the standard system checks in ARCHITECTURE.md. Tests build `Content` with hand-made `BuildingDef`s. These replace the stub tests in `tests/test_buildings.py`.
**End-to-end:** this session changes the game on purpose (the starting hydroponics bay makes 2 food a day), so it regenerates `tests/expected/end_to_end_seed1.json` in the same commit and logs the reason (D17).
**Other files this session may touch:** the engine test that pins the v1 stubs, if it fails. It was written to fail when a stub gets real behaviour (LOG session 7); change it to treat `buildings` as real and say so.
**Decided in the buildings session** (the contract was silent on these):
- Upkeep and production changes have the reason `"<building name> (<building id>) upkeep"` or `"<building name> (<building id>) production"`, naming the building as the idle line does. Every change's source is `"buildings"`.
- Holding exactly the upkeep amount counts as "in full": the building runs and the resource lands on 0, which `apply_changes` allows. A building's own output can't pay its own upkeep, because the check comes before it runs.
- Amounts are trusted, as `setup.new_world` trusts content: one change per `upkeep` and `produces` entry, with no check for zero or negative amounts.
- A produced resource the world doesn't hold is still proposed (the running store counts it from 0). `apply_changes` refuses it, since a change can never add a resource; `setup` makes this impossible in a real game.
- The unknown-type message is `building 'b2' has unknown type 'mine': not in content.buildings`, with ids quoted as in the engine's messages. It is raised wherever the building sits in the list, and no changes are returned.

**Tests live in:** `tests/test_buildings.py`.

---

## engine.py

**Purpose:** run one day, apply changes, say when the game is over. (Since session 15, `new_world` and the `START_*` constants live in `setup.py`. The Constants line, the `new_world` bullet and its "Decided" line below still describe them, because the setup.py section points back to them.)
**Constants:** `START_HEALTH = 100`, `START_HUNGER = 0`, `START_MOOD = 70`.
**Public:**
- `new_world(content: Content, seed: int, colonist_names: Sequence[str]) -> World`: the only place a new game's first world is built. The caller (`__main__`) chooses the seed and the names. Day 1 (`Date(1)`); the given `seed`; each resource in `content.resources` at its `start_amount`, in content order; one colonist per name, in order, with ids `c1`, `c2`, ... and `START_HEALTH`, `START_HUNGER`, `START_MOOD`, alive; no buildings. The names may be an empty sequence.
- `make_rng(seed: int, day: int, system_name: str) -> random.Random`: returns `random.Random(f"{seed}:{day}:{system_name}")`.
- `apply_changes(world: World, changes: Sequence[Change]) -> World`: returns a new world and leaves the input untouched. Changes are applied one at a time, in order, with the rules in the table under "Changes" above. It does not move the date.
- `run_day(world: World, content: Content, orders: Sequence[Order]) -> DayResult`: runs the steps in "One day, step by step" in ARCHITECTURE.md.
- `is_game_over(world: World) -> bool`: `True` when no colonist in `world.colonists` is alive (a world with no colonists counts as over), otherwise `False`. It never raises and never changes the world.

**Raises:** `ChangeError` (from `apply_changes`); `OrderError` for any order other than `end_day` (an empty `orders` is treated as `end_day`); `ValueError` from `clock` for a hand-made world whose day is below 1. `run_day` also passes on any error a system raises, such as `ContentError` from `buildings` for a building whose type isn't in `content.buildings` (only a hand-made world, since `setup.fit_world` refuses unknown types).
**Must not:** print, read files, or keep state between calls.
**Tests must cover:** `new_world` (day 1, the given seed, resources from `start_amount` in content order, colonist ids and starting stats, no buildings, an empty name list); `make_rng` gives the same sequence for the same arguments and different sequences for different systems or days; each change kind; clamping at both ends; death at health 0 and skipping changes to dead colonists; every `ChangeError` case; `run_day` advances the date by exactly one day; the same inputs give the same `DayResult`; the input world is untouched; with the stub systems, only `people` changes affect the world; `is_game_over` (everyone alive, some dead, all dead, no colonists, a real `bool` returned, input untouched), in `tests/test_engine_game_over.py`.
**Decided in the engine session** (the contract was silent on these):
- `DayResult.applied` is every change handed to `apply_changes`, in order: log changes, changes clamped to no effect, and changes skipped because their colonist was already dead. (No skip can happen within a v1 day; this matters once events can kill.)
- `apply_changes` checks every column of the change table: `adjust_resource` needs field `""`, and `log` needs target `""`, field `""` and amount 0. Anything else raises `ChangeError`. Each change is checked before the dead-colonist skip, so a bad change to a dead colonist still raises.
- "Unknown resource id" means not in `world.resources`, so a change can never add a resource.
- A colonist dies when a health change leaves their health at 0; hunger or mood at 0 never kills. The dead stay in `world.colonists`.
- `run_day` seeds each system's generator with its module name: `"events"`, `"buildings"`, `"people"`, `"economy"`. Renaming one changes all of that system's random outcomes.
- `run_day` checks only each order's `kind`, all before any system runs. Several `end_day` orders still run one day; `target` and `args` on `end_day` are ignored.
- `new_world` takes resource ids from the `content.resources` keys and trusts `content` to have checked the amounts. Ids carry on `c10`, `c11`, ...; duplicate names are allowed.
- `ChangeError` and `OrderError` messages give the position in the list (`index 2`) and, for a change, its `source`.
- `is_game_over` looks only at each colonist's `alive` flag, never at health: a colonist at health 0 who is still marked alive keeps the game going.
- When a system's changes raise, `run_day` stops there: no later system's `propose` is called (session 12).
- Within `run_day`, a `ChangeError`'s index is the change's position in the failing system's own list (the list handed to `apply_changes`), not in the whole day's `applied`; its `source` names the system (session 12).
- "A result below 0 raises" applies even to a resource that was already below 0, which only a hand-made world can have: any change that leaves it below 0 raises. `apply_changes` checks changes, not the world, so a negative amount no change touches is left alone (session 12).

**(session 12) The sequential day and resource overdraw:**
- `run_day` runs the systems one after another (ARCHITECTURE.md, "One day, step by step"). Each system's `propose` gets the world as the systems before it left it, and its changes are applied before the next system runs. The random generators don't change: each is still made from the start-of-day date and the system's module name (D3, D8).
- `DayResult.applied` is every system's changes joined in system order, as before, and `DayResult.log` is the log lines in that order.
- If any system's changes raise, `run_day` raises and returns no world: there is no half-finished day.
- `apply_changes` raises `ChangeError` when an `adjust_resource` change would take a resource below 0, with the usual index and source. A result of exactly 0 is fine. Colonist stats still clamp to 0-100.
- Trim the module docstring to point at this section, keeping only what the code itself needs explained.
- **The end-to-end saved result must not change in this session.** With the stub systems, and `people` only handing out food that exists, every day comes out the same. If `tests/test_end_to_end.py` fails, the engine change is wrong, not the saved result.
- **Tests must cover:** a later system sees an earlier system's changes, using monkeypatched fake systems like the existing system tests; an earlier system doesn't see a later one's; each system still gets its own generator from the start-of-day date; the order of `applied` and `log` across systems; a resource overdraw raises `ChangeError`, and landing exactly on 0 doesn't; a failure in a later system gives no partial result. Update engine's own tests that expect the old behaviour (every system seeing the start-of-day world; resources clamping at 0).

---

## setup.py (session 15)

**Purpose:** build a new game's first world, and fit a loaded world to the data.
**Constants:** `START_HEALTH = 100`, `START_HUNGER = 0`, `START_MOOD = 70`, moved from `engine.py`.
**Public:**
- `new_world(content: Content, seed: int, colonist_names: Sequence[str]) -> World`: moved from `engine.py`, with everything the engine section and its "Decided" lines say about it. New: after the colonists, it adds `start_count` buildings of each type, in `content.buildings` order, with ids `b1`, `b2`, ... carrying on across types (`b10` follows `b9`).
- `fit_world(world: World, content: Content) -> World`: makes a loaded world match the data. Each resource in `content.resources` that the world lacks is added at 0, after the world's own resources, in content order. A resource in the world that `content` doesn't define, or a building whose `type_id` isn't in `content.buildings`, raises `SaveFileError` naming it. Example: `the save doesn't match the data: resource "water" isn't in resources.json`. Nothing else changes (same seed, date, colonists and buildings). It returns a new world and leaves the input untouched.
**Imports:** `models` only.
**Must not:** print, read files, keep state, or use randomness.
**Moving `new_world`:** `engine.py` loses `new_world` and the `START_*` constants, with no re-export. Every reference to `new_world` or the `START_*` constants through `engine`, in any file (`__main__.py`, `tests/test_end_to_end.py`, `tests/test_main*.py`, other engine tests), switches to `setup`; only those lines change. The `new_world` tests move from `tests/test_engine_new_world.py` to `tests/test_setup.py` (split by topic if long). The end-to-end saved result must not change: the starting hydroponics bay now exists, but `buildings` is still a stub and the record has no buildings field.
**Tests must cover:** everything the old `new_world` tests covered; starting buildings (none when `content.buildings` is empty, counts and ids across two types, a `start_count` of 0, ids past `b9`); `fit_world` with an exact match (an equal world back), one missing resource (added at 0, at the end), several missing (content order), an unknown resource, an unknown building type, and the input left untouched.
**Tests live in:** `tests/test_setup_new_world.py` (the starting stats, `new_world` and starting buildings, plus the checks that `engine` no longer has them and that `setup` imports only `models`) and `tests/test_setup_fit_world.py` (`fit_world`).
**Decided in the setup session** (the contract was silent on these):
- A building's `type_id` is its key in `content.buildings`, as resource ids come from the `content.resources` keys. `new_world` trusts `content` to have checked `start_count`.
- Building ids start at `b1` whatever the number of colonists; colonist and building ids are numbered separately.
- `fit_world` reports only the first mismatch: unknown resources first, in the world's order, then unknown building types, in the world's order.
- The building message names the building's id and type: `the save doesn't match the data: building "b2" has type "greenhouse", which isn't in buildings.json`. The resource message is the example above, word for word.
- `fit_world` always returns a new `World` with its own `resources` dict, even when nothing was missing. It checks ids only; amounts and the game's rules stay with `persistence`.

---

## persistence.py

**Purpose:** save and load a `World` as JSON.
**Public:**
- `save_world(world: World, path: Path) -> None`
- `load_world(path: Path) -> World`

**File format:** a JSON object `{"format_version": 1, "world": {...}}`, where `world` mirrors the fields of `World` (the date as `{"day": n}`, colonists and buildings as lists of objects).
**Raises:** `SaveFileError` for a missing file, invalid JSON, a missing or unknown `format_version`, or a missing or wrongly typed field. The message says which.
**Must not:** leave a half-written save: write to a temporary file in the same folder, then replace the real file.
**Tests must cover:** a round trip returns an equal world (`load_world` after `save_world` gives back the same world); every `SaveFileError` case; saving over an existing file; the file contains `format_version` 1. Use `tmp_path`.
**Decided before the persistence session** (the contract was silent on these):
- The keys in the file are the `World` field names: `seed`, `date` (`{"day": n}`), `resources`, `colonists` (each with `id`, `name`, `health`, `hunger`, `mood`, `alive`) and `buildings` (each with `id`, `type_id`). The file is written as UTF-8 with 2-space indentation and non-ASCII characters left as they are.
- Loading is as strict as `content.py`. Only whole numbers count as numbers (`true`/`false` and `30.0` are not whole numbers, and `format_version` must be the whole number 1). A top level or `world` that isn't an object counts as wrongly typed. Extra fields are ignored. A UTF-8 byte order mark is allowed. Any other failure to read the file raises `SaveFileError`.
- Loading also checks the rules the game depends on: `date.day` at least 1, resource amounts at least 0, colonist health, hunger and mood from 0 to 100, `alive` true or false, and colonist ids and building ids each unique. A broken rule raises `SaveFileError`. It can't check resource ids against `content`, because `persistence` only imports `models`.
- Every `SaveFileError` message starts with the file's path, then where the problem is, counting from 1 in file order. Example: `savegame.json: colonist 2 (id "c2"): "health" must be a whole number from 0 to 100`. Invalid JSON gives the line and column. Messages are shown to the player as they are.
- `save_world` raises `SaveFileError` if it can't write (for example when the folder doesn't exist; it does not create folders). A failed save leaves any existing save file untouched and leaves no temporary file behind.
- `load_world` returns tuples (not lists) for `colonists` and `buildings`, and keeps `resources` in file order.
**Decided in the persistence session:**
- `save_world` runs the same checks as `load_world` first and raises `ValueError`, before touching any file, if the world breaks one.
- Messages end with the bad value (`..., got 150`). Places are named `world:`, `date:`, `resource N (id "x")`, `colonist N (id "x")` and `building N (id "x")`, with nothing extra for the top level. A newer save gives `unknown "format_version" 2 (expected 1)`.
- The file has LF line endings and a final newline. The temporary file is flushed to disk before it replaces the save.
- JSON that Python can't read (a number over 4,300 digits, very deep nesting) raises `SaveFileError`.

**Save format changes:** any change to the shape of the saved world (a new field on `World`, `Colonist` or `Building`) bumps `format_version`, and older versions are refused with the existing `unknown "format_version"` message until the "Save-file version upgrades" item. Breaking old saves during Phase 2 is accepted. New resources or building types in `data/` don't change the shape: `setup.fit_world` handles them.
**Next time this module is opened** (the "Tidy: shared JSON reading" item): build `World` and the other dataclasses with keyword arguments, not by position; make `_DESCRIBED` a tuple of pairs, so there's no module-level dict; and bring the file under 300 lines (it is 302).

---


## ui.py

**Purpose:** text screens and command parsing. The only module that may `print` or `input`.
**Public:**
- `render(world: World, content: Content, log: Sequence[str]) -> str`: the whole screen as text, in this order: a header with the day number and season (from `clock`); one line per resource (name from `content`, falling back to the id, then the amount); one line per colonist (name, then health, hunger and mood, or "dead"); then the log lines.
- `parse_command(text: str) -> Order | None`: case-insensitive, ignoring surrounding spaces. Empty, `e`, `end` or `end_day` gives `Order("end_day")`; `s` or `save` gives `Order("save")`; `q` or `quit` gives `Order("quit")`; anything else gives `None`.
- `show(text: str) -> None`: prints the text.
- `ask(prompt: str) -> str`: reads a line of input.


**Tests must cover:** `render` includes the day, season, each resource, each living colonist's numbers, "dead" for dead colonists, and every log line; `render` with no colonists and no log; every `parse_command` case; `show` and `ask` using pytest's `capsys` and `monkeypatch`.
**Decided before the ui session** (the contract was silent on these):
- Constants: `PROMPT = "> "` and `HELP_TEXT = "Commands: Enter or e = end the day, s = save, q = quit"`. `__main__` shows `HELP_TEXT` for an unknown command and passes `PROMPT` to `ask`. `HELP_TEXT` must mention the short form of every command `parse_command` accepts (`e`, `s`, `q`); a test checks this.
- `render` returns its lines joined with `"\n"`, with no trailing newline, laid out like this:

```
Day 3 (spring)

Resources
  Food: 27

Colonists
  Ava: health 100, hunger 20, mood 70
  Ben: dead

Log
  Not enough food for everyone today.
```

- The header is `Day N (season)`, with the season in lower case from `clock.season_of`. A `ValueError` from `clock` is not caught.
- Resources are listed in `world.resources` order as `  <name>: <amount>`, where the name comes from `content.resources[id].name`, or the id if `content` doesn't have it. Colonists are listed in `world.colonists` order. A dead colonist shows as `  <name>: dead`.
- The Resources and Colonists sections always appear, and an empty one shows `  (none)`. The Log section appears only if there are log lines, one indented line each.
- `parse_command` strips surrounding whitespace (so a line of spaces counts as empty and gives `end_day`), compares in lower case, and returns orders with empty `target` and `args`. `"end day"` and any other unlisted text give `None`.
- `show` prints the text followed by a newline. `ask` prints the prompt, reads one line and returns it without the newline. If input has been closed (`EOFError`), it returns `"quit"` so the game exits cleanly. Other exceptions, such as Ctrl+C, are not caught.
**Decided in the ui session:**
- `render` shows what it's given without checking it. Only `world.resources` are listed (content only supplies names), a resource at 0 still gets its line, numbers aren't clamped, and each log line is printed as-is after two spaces.
- `alive` alone decides "dead": health 0 but alive shows the numbers; `alive=False` shows "dead" whatever the health.
- On closed input, `ask` returns `"quit"` straight after the prompt and prints no newline of its own.
- The `HELP_TEXT` test looks for each short form as a separate word.

**(session 16) Buildings on screen, and yes/no answers:**
- `render` gets a Buildings section between Resources and Colonists. Like those two, it always appears and shows `  (none)` when empty. One line per building type in the world, in order of first appearance in `world.buildings`, as `  <name>: <count>`, with the name from `content.buildings[type_id].name`, or the `type_id` if `content` doesn't have it. This changes the layout above to:

```
Day 3 (spring)

Resources
  Food: 27

Buildings
  Hydroponics bay: 1

Colonists
  Ava: health 100, hunger 20, mood 70
  Ben: dead

Log
  Not enough food for everyone today.
```

- `parse_yes_no(text: str) -> bool`: `True` for `y` or `yes` in any case, ignoring surrounding spaces; `False` for anything else.
- **Tests must cover:** the new layout; the Buildings section with none, one type, two types with counts, and an unknown type shown by its id; every `parse_yes_no` case. `tests/test_main*.py` builds its expected screens from the real `render`, so it should keep passing. If it doesn't, stop and say so rather than editing it.
**Decided in session 16:**
- A type's count is how many entries in `world.buildings` have that `type_id`. Building ids aren't looked at or checked, so a repeated id is still counted (`render` shows what it's given).
- Lines are per `type_id`, never merged by name: two types that share a name each get their own line.
- Only types in `world.buildings` get a line. Content only supplies the names, as it does for resources, so there are no `X: 0` lines.
- `parse_yes_no` uses `strip()` then `lower()`, exactly as `parse_command` does, so any surrounding whitespace is ignored, not only spaces. A blank line is no (unlike `parse_command`, where it ends the day), and so is the `"quit"` that `ask` returns on closed input.
- `ui` has no yes/no prompt text: whoever asks the question writes it. `HELP_TEXT` is unchanged, since `y` and `yes` aren't commands.

**Tests live in:** `tests/test_ui_render.py` (whole screen, header, resources, colonists, log), `tests/test_ui_render_buildings.py` (the Buildings section), `tests/test_ui_yes_no.py` (`parse_yes_no`) and `tests/test_ui_commands.py` (`PROMPT`, `HELP_TEXT`, `parse_command`, `show`, `ask`).

---

## `__main__.py`

**Purpose:** wire the modules together and run the game loop. Contains no game rules.
**Constants:** `DATA_DIR = Path("data")`, `SAVE_PATH = Path("savegame.json")`, `COLONIST_NAMES = ("Ava", "Ben", "Cleo")`, `LOAD_PROMPT = "Load saved game? (y/n) "`, `SAVED_TEXT = "Game saved."`, `GAME_OVER_TEXT = "Everyone has died. Game over."`.
**Public:** `main(*, data_dir: Path = DATA_DIR, save_path: Path = SAVE_PATH, seed: int | None = None) -> int`: runs one game and returns the exit code (0 for a normal finish, 1 after an `OutpostError`). `seed=None` means pick a random seed for a new game. The file ends with `if __name__ == "__main__": sys.exit(main())`, so `python -m outpost` runs it and importing the module does not.
**v1 behaviour:**
1. Load content with `load_content(data_dir)`.
2. If `save_path` exists, ask `LOAD_PROMPT` with `ui.ask`. The answer `y` (any case, surrounding spaces ignored) loads the save with `load_world`. Any other answer, or no save file, starts a new game with `new_world(content, seed, COLONIST_NAMES)`.
3. Loop. Whenever the world is new, loaded or has just advanced a day, show the screen (`ui.render`, with the log lines of the day just run, or none after a start or load). Then, if `engine.is_game_over(world)`, show `GAME_OVER_TEXT` and stop. Otherwise ask for a command with `ui.PROMPT` and parse it:
   - `end_day`: call `engine.run_day(world, content, (order,))`.
   - `save`: call `save_world(world, save_path)` and show `SAVED_TEXT`. The screen is not drawn again.
   - `quit`: stop, without saving.
   - Unknown command: show `ui.HELP_TEXT`. The screen is not drawn again.
4. Catch `OutpostError` around the whole run, show its message with `ui.show` and return 1. Other exceptions (including the `ValueError` from `save_world` for a rule-breaking world) are not caught.
**Decided before the main session:**
- A save that fails to load (`SaveFileError`) ends the run with its message. It is never silently replaced by a new game, so the player decides what to do with the file.
- `save_path` is in the working directory in v1, which exists, so nothing creates folders. If `SAVE_PATH` ever moves into a subfolder, `__main__` must create it.
- A loaded world isn't checked against `content` (for example its resource ids). (Until session 17: `setup.fit_world` now does this straight after loading.)
- Closed input needs no special code: `ui.ask` returns `"quit"`, which answers the load prompt as "not y" and then quits.
**Tests (scripted input):** `tests/test_main.py` until session 17, now split (see "Tests live in" under "Decided in session 17"). Tests call `main(data_dir=..., save_path=..., seed=1)` with `tmp_path` and a hand-written `resources.json` (food, 30), replace `input` with `monkeypatch`, and read the output with `capsys`. They cover:
- a new game then quit: no load prompt without a save file, day 1 shown, exit code 0;
- one `end_day` then quit: day 2 shown, and the day's log lines appear on the next screen;
- `save` then `quit`: the file exists, loads, and its seed is the one passed in;
- with a save present, `y` resumes it and anything else starts a new game;
- an unknown command shows `HELP_TEXT` and the game carries on;
- a loaded world where everyone is dead shows the screen, then `GAME_OVER_TEXT`, and ends with exit code 0 without asking for a command;
- a corrupt save answered `y` returns 1 and shows the message;
- a missing data folder returns 1 and shows the message;
- closed input exits with code 0.
**Also check by hand:** run `python -m outpost`, press Enter five times, type `save`, type `quit`, run it again and load the save.
**Decided in the __main__ session:**
- A new game's random seed is `random.randrange(2**31)`, a whole number from 0 to 2,147,483,647. The limit is a private constant, `_SEED_LIMIT`.
- `seed` only affects a new game. A loaded game keeps the seed stored in its save.
- An order kind `__main__` doesn't handle gets `HELP_TEXT`, like an unknown command, and is never sent to the engine.
- The tests compare the whole output with an exact transcript, so they rely on `ui.show` adding one newline and `ui.ask` printing its prompt with no newline.

**(session 17) Fitting loaded saves, yes/no, and failed saves:**
- `new_world` comes from `setup` (its import switched in session 15).
- The answer to `LOAD_PROMPT` goes through `ui.parse_yes_no`, so `yes` loads too.
- Straight after `load_world`, call `setup.fit_world(world, content)`. Its `SaveFileError` ends the run like any other load error.
- `save`: a `SaveFileError` from `save_world` is caught around the save command only. Show its message and carry on; the screen is not drawn again and the game is not lost. (Before this, a failed save ended the game.)
- Split `tests/test_main.py` by topic (starting and loading; the command loop), since it is near 300 lines.
- **Tests must cover:** `yes` loads; a save missing a resource the data has loads with it at 0; a save with a resource the data doesn't have ends with exit code 1 and the message; a failed save (its folder missing) shows the message and the game carries on to a later `q`.
**Decided in session 17:**
- A failed save's message is shown as `save_world` raised it, with nothing added: no `SAVED_TEXT`, and the screen isn't drawn again. Only `SaveFileError` is caught, and only around `save_world`; the `ValueError` for a world that breaks the rules still ends the run (v1 step 4), and a test checks it.
- A save that `fit_world` refuses is left as it is, like one that fails to load, so the player decides what to do with it.
- The failed-save test doesn't predict the message: it wraps `save_world` in `__main__`'s namespace and compares the output with the message the real one raised, because a write error can name a temporary file with a random name. If `__main__` ever calls `persistence.save_world` instead of importing it by name, that wrapper must change.
- **Tests live in:** `tests/test_main_start.py` (constants, new game, the load prompt, fitting a loaded save, load and data errors, closed input, `main()`'s defaults) and `tests/test_main_loop.py` (ending the day, saving and failed saves, unknown commands, game over). Code they share (`Game`, `make_game`, `shown`, `PROMPT`, `END_DAY`) is in `tests/main_helpers.py`, which pytest doesn't collect; each test file has its own `game` fixture that calls `make_game`.

---

## End-to-end test (tests/test_end_to_end.py)

**Purpose:** prove the real pieces work together over 30 days, and catch any change in game behaviour.
**Run:** load the real data with `load_content(Path(__file__).resolve().parent.parent / "data")`, start with `engine.new_world(content, 1, COLONIST_NAMES)` (`COLONIST_NAMES` imported from `outpost.__main__`), then call `engine.run_day(world, content, ())` 30 times, feeding each result's world into the next call. It keeps going after game over.
**Record:** one entry per day run, taken from the world after that day: `{"day": <the day that was run>, "resources": {...}, "colonists": [{"id", "health", "hunger", "mood", "alive"}, ...], "log": [...], "game_over": <engine.is_game_over>}`.
**Expected result:** `tests/expected/end_to_end_seed1.json`, a JSON list of the 30 entries, written as UTF-8 with 2-space indentation, LF line endings and a final newline.
**Compare:** the test compares the record with the file exactly. On a mismatch, the failure names the first day and field that differ.
**Updating:** with the environment variable `OUTPOST_UPDATE_EXPECTED=1` set, the test writes the file instead of comparing, and passes. If the file is missing, the test fails and says how to create it. Every update is logged in LOG.md with the reason; never update it just to make a failure go away.
**Must not:** read or write anything except `data/` and the expected file, or use `ui` or the console.
**Tests:** the 30-day comparison; running the 30 days twice gives identical records; the record has exactly 30 entries.
**Decided in the end-to-end session** (the contract was silent on these):
- `"day"` is the world's `date.day` just before `run_day`, so 1 to 30. The other fields come from `result.world`, and `log` from `result.log`.
- "Exactly" means the data: same values, JSON types (`1`, `1.0`, `true` differ) and order, including resource order. Whitespace, line endings and a UTF-8 BOM in the file are ignored.
- Update mode is on only when `OUTPOST_UPDATE_EXPECTED` is `1`, ignoring surrounding spaces. It creates `tests/expected/` if missing and raises a pytest warning saying the file was rewritten.
- Non-ASCII text is written as UTF-8 characters, not `\u` escapes.
- A damaged expected file fails with a message naming the `git checkout` command that restores it.
- `tests/expected/.gitattributes` holds `*.json text eol=lf`.

**Phase 2 notes:**
- The file check allows any file in `data/`, as "Must not" says. Session 14 may widen it if it only allows `data/resources.json`.
- From session 15 it gets `new_world` from `setup` (only the lines that name it change).
- Session 18 regenerates the saved result, because the starting hydroponics bay starts making food.
- The record has no buildings field. It gains one with the "Player orders" item, when the building list can change during a game; that is a deliberate update with a logged reason.