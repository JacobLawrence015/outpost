# Outpost: Contracts

The exact inputs, outputs and rules of every module. This file is the source of truth: code follows it, never the other way round. To change it, follow "Changing a contract" in ARCHITECTURE.md.

Each section describes the code as it is now. Why it is that way, and when it changed, is in LOG.md (the decisions D1 to D41 and the session log; closed items are in LOG_ARCHIVE.md). When a session settles something a section was silent on, the decision goes into that section, in the part it belongs to, replacing any text it contradicts.

Labels: **Stub** means the module returns an empty result and the real behaviour comes later. **Later** means not built yet. **(session N)** marks a contract that session N builds: until then the code doesn't have it, so an earlier session must not build it. **Next time this module is opened** lists small fixes that wait for the module's next session.

---

## models.py: shared types

Data only, with no logic beyond what dataclasses give for free: frozen dataclasses, the error classes and, from session 23, two tuples of names. Collections inside the dataclasses are tuples, except the dicts noted below, which must be treated as read-only.

### Names shared by code and data (session 23)

```python
SEASONS = ("spring", "summer", "autumn", "winter")   # in calendar order
COLONIST_STATS = ("health", "hunger", "mood")        # the Colonist fields a change may adjust
```

Data files name seasons and colonist stats (`events.json`), and `content` may import only `models`, so the names live here (D38). `clock.season_of` returns names from `SEASONS`, replacing clock's private `_SEASONS`, and `apply_changes` takes the fields `adjust_colonist` may change from `COLONIST_STATS`, replacing engine's private `_COLONIST_FIELDS`. Both are the same names in the same order, so neither module's behaviour or messages change. They are tuples, so nothing can change them. The 0 to 100 range of colonist stats stays private to `engine`: systems propose full amounts and never need it (D38).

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
    source: str                       # proposing module: "people", "buildings", ...
```

| kind | target | field | amount | what `apply_changes` does |
|---|---|---|---|---|
| `adjust_resource` | resource id | `""` | signed change | adds `amount` to the resource; a result below 0 raises `ChangeError` |
| `adjust_colonist` | colonist id | `health`, `hunger` or `mood` | signed change | adds `amount`; the result is clamped to 0-100; if health reaches 0 the colonist's `alive` becomes False; changes to a colonist who is not alive are skipped |
| `log` | `""` | `""` | 0 | leaves the world unchanged; `reason` is shown to the player |

An unknown kind, an unknown resource or colonist id, or an unknown field raises `ChangeError` (the engine section has the details). New kinds are added to this table, as a contract change, when a module needs them. Planned for the "Player orders" item: `add_building` and `set_job`.

### Orders (what the player asks for)

```python
@dataclass(frozen=True)
class Order:
    kind: str                         # "end_day", "save" or "quit"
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
class BuildingDef:
    id: str
    name: str
    produces: dict[str, int]          # resource id -> amount made per day
    upkeep: dict[str, int]            # resource id -> amount used per day
    start_count: int                  # how many a new colony starts with

@dataclass(frozen=True)
class EventDef:                       # (session 23)
    id: str
    text: str                         # the log line shown when it happens
    chance: int                       # percent chance on each day of its seasons, 1 to 100
    seasons: tuple[str, ...]          # names from SEASONS, in file order
    who: str                          # "everyone" or "one"
    resources: dict[str, int]         # resource id -> signed change, never 0
    stats: dict[str, int]             # name from COLONIST_STATS -> signed change, never 0

@dataclass(frozen=True)
class Content:
    resources: dict[str, ResourceDef]                                      # keyed by resource id
    buildings: dict[str, BuildingDef] = field(default_factory=dict)       # keyed by building type id
    events: dict[str, EventDef] = field(default_factory=dict)             # keyed by event id (session 23)
```

`Content.buildings` and `Content.events` have defaults, and `events` is last (session 23; until then `buildings` is), so `Content(resources=...)` alone works and gets its own empty dicts. What an event's fields mean is in the content.py and events.py sections.

### Errors

`OutpostError(Exception)` is the base class. Subclasses: `ContentError`, `ChangeError`, `OrderError`, `SaveFileError`.

### Notes for modules that use these types

- The dicts (`World.resources`, `Content.resources`, `Content.buildings`, `Content.events`, `BuildingDef.produces`, `BuildingDef.upkeep`, `EventDef.resources`, `EventDef.stats`) are the only mutable parts. Never write into one; to change amounts, build a new dict (`dict(world.resources)`), because `dataclasses.replace` keeps the same dict object.
- A test that checks a system "does not modify the world" must snapshot with `copy.deepcopy(world)` before calling `propose`, then compare. `before = world` compares the world with itself and always passes.
- Types aren't checked at runtime. A list where a tuple belongs is accepted but compares unequal to the tuple version, so code that builds these types from JSON must turn lists into tuples.
- `World`, `BuildingDef`, `EventDef`, `Content` and `DayResult` can't be hashed (they hold dicts), so don't use them as dict keys or in sets.

**Tests must cover:** each type can be built and compared for equality; assigning to a field raises `dataclasses.FrozenInstanceError`; each error class is a subclass of `OutpostError`; `Content(resources=...)` alone gets empty `buildings` and `events` dicts, new ones each time; `events` is `Content`'s last field; `SEASONS` and `COLONIST_STATS` are exactly the tuples above; `models.py` defines nothing else (the types, the error classes and the two tuples). The `EventDef`, `events` and tuple checks arrive in session 23.
**Tests live in:** `tests/test_models_world.py` (Date, Colonist, Building, World, and from session 23 `SEASONS` and `COLONIST_STATS`), `tests/test_models_changes.py` (Change, Order, DayResult), `tests/test_models_content.py` (ResourceDef, BuildingDef, EventDef, Content) and `tests/test_models_errors.py` (the error classes, and the check that `models.py` defines nothing else). From session 23, checks the split files share are in `tests/models_helpers.py` (D29). When a type or one of the tuples is added or removed, update the `CONTRACT` and `SAMPLES` tables in its file, and the names `tests/test_models_errors.py` allows.
**(session 23) Also, from the old "Next time" list:** the `Building.type_id` comment in `models.py` still says "(later)", and the `Change.source` comment's examples differ from the one above: make both match. The module docstring restates the notes above (read-only dicts, hashing): point it at this section. The split test files repeat the same checks: fold what they share into `tests/models_helpers.py` (D29).

---

## tests/helpers.py: shared test builders

**Public:**
- `make_colonist(id="c1", name="Ava", health=100, hunger=0, mood=70, alive=True) -> Colonist`
- `make_world(seed=1, day=1, resources=None, colonists=None, buildings=()) -> World`: by default `resources={"food": 30}` and three colonists, `c1`, `c2` and `c3`, named Ava, Ben and Cleo, and no buildings.
- `make_content() -> Content`: one resource, `food`, named "Food", start amount 30, and no building types or events (`buildings` and `events` keep their defaults).

**Rule:** helpers build values by hand and never read files.

**Use:** import with `from tests.helpers import make_colonist, make_content, make_world`. In `make_world`, `None` means the default; `resources={}` gives no resources and `colonists=()` gives no colonists. Lists become tuples and `resources` is copied. Tests that need buildings, building types or events build them by hand.

---

## content.py

**Purpose:** load and validate the JSON files in a data folder.
**Public:** `load_content(data_dir: Path) -> Content`
**Reads**, from `data_dir`:
- `resources.json` (required): a list of objects `{"id": str, "name": str, "start_amount": int}`.
- `buildings.json` (optional): a list of objects `{"id": str, "name": str, "produces": {resource id: int}, "upkeep": {resource id: int}, "start_count": int}`. A missing file, or `[]`, means no building types. Only a missing file counts as missing: one that exists but can't be read is an error.
- `events.json` (optional in the same way; session 25): a list of objects `{"id": str, "text": str, "chance": int, "seasons": [str, ...], "who": str, "resources": {resource id: int}, "stats": {stat name: int}}`, described below.

Extra fields are ignored in every file.
**Returns:** a `Content` whose `resources`, `buildings` and (from session 25) `events` are keyed by id, in file order. Each `produces`, `upkeep`, `resources` and `stats` dict keeps file order, and so does each event's `seasons` tuple.

**Rules for every file:**
- **Messages:** every `ContentError` message starts with the file's path. A problem inside an entry then names it as `entry N`, counting from 1 in file order, plus `(id "x")` once the id itself is valid. Example: `data/resources.json: entry 2 (id "water"): missing "start_amount"`. Invalid JSON gives the line and column, worded exactly as persistence's (D33, session 24): `invalid JSON at line L, column C: <reason>`, with L, C and the reason from Python's `JSONDecodeError` (`lineno`, `colno` and `msg`). Until session 24 it is `invalid JSON: ` followed by Python's whole text, which ends with "(char N)". Messages are shown to the player as they are. A message about `buildings.json` or `events.json` never says "resource(s)" for the file's own entries.
- **Types:** a top level that isn't a list, or an entry that isn't an object, counts as wrongly typed. `true`/`false` and decimals such as `30.0` are not whole numbers. Empty strings for `id`, `name` and `text` are allowed.
- **Text** (session 24): every string field (`id`, `name`, and from session 25 an event's `text`) must be text that can be written as UTF-8. A lone surrogate, such as one written with the escape `\ud800`, would crash the game when printed, so it is refused: `"name" must be text that can be written as UTF-8, got "\ud800"`. Every message shows such characters as `\u` escapes, including a bad value of any other field and a key such as an unknown resource id, so writing a message never fails.
- **Encoding:** files are read as UTF-8, and a UTF-8 byte order mark is allowed. Any other encoding, or any other failure to read the file, raises `ContentError`.
- **JSON Python can't read:** very deep nesting or a number over 4,300 digits raises `ContentError` with `Python can't read this JSON: it is nested too deeply` or `Python can't read this JSON: a number in it has more than N digits`, with N from `sys.get_int_max_str_digits()` at the time, not a traceback or "invalid JSON". A bad value nested too deeply to quote back in a message is shown as `[...]` or `{...}` (D28).
- **Ids** must be unique within a file and match exactly: `"Food"` is not `food`, and a building id is never a resource id. Building and event ids may repeat ids from the other files.
- A key repeated inside one JSON object follows Python's `json`: the last one wins, silently.

**resources.json:** `start_amount` is a whole number of 0 or more (a negative one is `"start_amount" must not be negative, got -1`). The file must contain a resource with the id `food`, because `people` depends on it (ARCHITECTURE rule 1): without it, `data/resources.json: no resource with id "food" (the game needs it)`. So an empty list is refused.

**buildings.json:** a top level that isn't a list gives `the file must hold a list [...] of building types`. `produces` and `upkeep` must each be an object (`"produces" must be an object {...}, got ...`), possibly empty. Every key must be a resource id from `resources.json`; an unknown one gives, for example, `data/buildings.json: entry 1 (id "hydroponics"): "upkeep" names unknown resource "power"`. Every amount must be a whole number of at least 1 (`"produces" amount for "food" must be a whole number, got ...` or `... must be at least 1, got 0`). `start_count` is a whole number of 0 or more (`"start_count" must not be negative, got -1`).

**events.json (session 25):** each event can happen on the days of its seasons, and at most one event happens a day (D37); what an event does is in the events.py section. A top level that isn't a list gives `the file must hold a list [...] of events`. After `id`, the fields are checked in this order:
- `text`: a string, under the Text rule above. It is the log line shown when the event happens.
- `chance`: a whole number from 1 to 100, the percent chance of the event on each day of its seasons: `"chance" must be a whole number, got ...` or `"chance" must be from 1 to 100, got 0`.
- `seasons`: a list of at least one season name, each written exactly as in `models.SEASONS` and named at most once. Messages: `"seasons" must be a list [...] of season names, got "winter"`; `"seasons" must name at least one season`; `"seasons" names unknown season "Winter" (expected "spring", "summer", "autumn" or "winter")` for any item that isn't one of the four names, a non-string included; and `"seasons" names "winter" twice`. Items are checked in file order, each for being a name before being a repeat.
- `who`: `"everyone"` (the event affects every living colonist) or `"one"` (one living colonist, picked at random). Anything else gives `"who" must be "everyone" or "one", got "all"`.
- `{colonist}` in `text`, checked once `who` is known: an event whose `who` is `"one"` must use it at least once, because it is replaced by the colonist's name (`"text" must contain {colonist} when "who" is "one"`). An event whose `who` is `"everyone"` must not use it (`"text" can only contain {colonist} when "who" is "one"`). Other braces are ordinary text.
- `resources`: an object, possibly empty, from resource ids in `resources.json` to whole numbers other than 0; a negative amount is a loss. Messages: `"resources" must be an object {...}, got ...`; `"resources" names unknown resource "power"`; `"resources" amount for "food" must be a whole number, got ...`; `"resources" amount for "food" must not be 0`.
- `stats`: an object, possibly empty, from names in `models.COLONIST_STATS` to whole numbers other than 0, with messages worded as for `resources`, except an unknown key: `"stats" names unknown stat "strength" (expected "health", "hunger" or "mood")`.

After every entry passes, the chances are added up for each season, in `SEASONS` order, over the events that can happen in it. Each total must be 100 or less, so one draw can pick at most one event a day (D37). Exactly 100 is fine. For the first season over: `data/events.json: the chances of the events in winter add up to 120; they must add up to 100 or less`.

**Order of checks:** `resources.json` is checked completely (its entries, then `food`) before `buildings.json` is read, and `buildings.json` completely before `events.json` (session 25). Within an entry, fields are checked in the order listed above. Inside `produces`, `upkeep`, `resources` and `stats`, pairs are checked in file order, the key before its amount. A duplicate id is reported after the entry's own fields pass. The first problem found is the one reported.

**Code:** from session 24, the rules every file shares (reading a file, the top-level list, entries and their ids, typed fields and the wording of messages) are in `datafiles.py`, the next section, and `content.py` keeps `load_content`, the `food` rule and each file's own entry checks (D40). Before session 24 they are all in `content.py`.
**Must not:** keep state, or read anything outside `data_dir`.
**Data:** `data/resources.json` holds one resource, `{"id": "food", "name": "Food", "start_amount": 30}`. `data/buildings.json` holds one building type, `{"id": "hydroponics", "name": "Hydroponics bay", "produces": {"food": 2}, "upkeep": {}, "start_count": 1}`. From session 25, `data/events.json` holds these seven events, in this order (their chances add up to 18 in spring, summer and winter, and 14 in autumn):

```json
[
  {"id": "supply_pod", "text": "A supply pod from the orbital station lands near the colony.", "chance": 3, "seasons": ["spring", "summer", "autumn", "winter"], "who": "everyone", "resources": {"food": 6}, "stats": {}},
  {"id": "edible_lichen", "text": "{colonist} finds a patch of edible lichen by the ridge.", "chance": 4, "seasons": ["spring", "summer"], "who": "one", "resources": {"food": 3}, "stats": {"mood": 5}},
  {"id": "clear_skies", "text": "The sky clears, and everyone stays up to watch the stars.", "chance": 5, "seasons": ["spring", "summer"], "who": "everyone", "resources": {}, "stats": {"mood": 5}},
  {"id": "dust_storm", "text": "A dust storm keeps everyone indoors.", "chance": 5, "seasons": ["autumn", "winter"], "who": "everyone", "resources": {}, "stats": {"mood": -5}},
  {"id": "mould", "text": "Mould gets into the food store.", "chance": 3, "seasons": ["spring", "summer", "autumn", "winter"], "who": "everyone", "resources": {"food": -4}, "stats": {}},
  {"id": "twisted_ankle", "text": "{colonist} twists an ankle on the loose rocks.", "chance": 3, "seasons": ["spring", "summer", "autumn", "winter"], "who": "one", "resources": {}, "stats": {"health": -10}},
  {"id": "homesick", "text": "{colonist} is feeling homesick.", "chance": 4, "seasons": ["winter"], "who": "one", "resources": {}, "stats": {"mood": -10}}
]
```

**Tests must cover:** a valid file of each kind; no `buildings.json`; every `ContentError` case above, in each file it applies to; extra fields ignored; file order kept in `resources`, `buildings` and each dict; `food` missing; deep nesting and a huge number in each file. From session 24: the new invalid JSON wording, and text that can't be written as UTF-8, both in a string field and as a bad value quoted in a message. From session 25: no `events.json`, and `[]`; every `events.json` case above; file order kept in `events`, `seasons` and both dicts; the season totals (exactly 100 is fine, 101 isn't, and the first season over is the one reported); a bad `buildings.json` reported before a bad `events.json`; the shared reading rules run for `events.json` as well; the real `data/events.json` loading as listed above. Use `tmp_path` for the test data folders.
**Tests live in:** `tests/test_content_files.py` (reading rules shared by both files, mostly run once per file; 298 lines), `tests/test_content_resources.py` and `tests/test_content_buildings.py`. From session 24, `tests/test_content_files.py` is replaced by `tests/test_content_read.py` (reading a file: missing and unreadable files, encoding and BOM, invalid JSON, JSON Python can't read, deep values) and `tests/test_content_entries.py` (the top level, entries, ids and duplicates, extra fields, file order, text that can't be written as UTF-8), both run once per file, with the code the content test files share in `tests/content_helpers.py` (D29). Session 25 adds `tests/test_content_events.py`, and `events.json` to the files the shared rules run for.

**(session 24) Split and tidy:**
- Move the rules every file shares into `outpost/datafiles.py` (next section), and import them from there. Every message stays word for word as it is, except the two changes below.
- Word invalid JSON as persistence's (Messages, above).
- Refuse text that can't be written as UTF-8, and show such characters as `\u` escapes in messages (Text, above).
- The module docstring points at a "session 14 part" this section no longer has: point it at this section.
- Fold the helpers the three content test files repeat into `tests/content_helpers.py`, and split `tests/test_content_files.py` into the two files named under "Tests live in", then delete it. Tests keep their names when they move. Only the tests of the old invalid JSON wording change what they expect.
- Nothing else changes: the same files give the same `Content`, and the end-to-end saved result doesn't change.

**(session 25) events.json:** read `events.json` as described above, and add `data/events.json`. Messages, checks and data are as above. The events system stays a stub until session 26, so the end-to-end saved result doesn't change.

---

## datafiles.py (session 24)

**Purpose:** the reading and checking rules every file in `data/` shares, moved out of `content.py` so that it stays under 300 lines with `events.json` (D40). It belongs to `content`: only `content.py` imports it, and its rules and messages are the ones in the content.py section. `persistence.py` keeps its own copy (D33).
**Public** (for `content.py` only):
- `read_list(path: Path, holds: str, *, optional: bool = False) -> list[object]`: reads the file and parses it as JSON, with the encoding, read-failure and JSON rules in the content.py section. A missing file raises `ContentError` (`<path>: file not found`), unless `optional` is true, when it gives `[]`. The top level must be a list: otherwise `<path>: the file must hold a list [...] of <holds>, got <value>`.
- `parse_entries(path: Path, entries: list[object], parse_rest: Callable[[dict[str, object], str, str], T]) -> dict[str, T]`: checks that each entry is an object with a string `id`, then calls `parse_rest(entry, id_, where)` for the rest of it, where `where` names the entry for messages (`<path>: entry N (id "x")`), then refuses an id already used (`duplicate id, already used by entry M`). It returns what `parse_rest` built, keyed by id, in file order.
- `get(entry, key, where) -> object`: the value, or `missing "<key>"`.
- `get_str(entry, key, where) -> str`: a string that can be written as UTF-8.
- `get_count(entry, key, where) -> int`: a whole number of 0 or more.
- `is_whole_number(value: object) -> TypeGuard[int]`: an `int` that isn't a `bool`.
- `show(value: object) -> str`: a value as it is written in JSON, for messages: non-ASCII characters as they are, but as `\u` escapes when the text couldn't be written as UTF-8; `[...]` or `{...}` for a value nested too deeply to write (D28); and at most 40 characters, longer text being cut to 37 with `...` added.

Every `ContentError` message they raise starts with the file's path, directly or through `where`.
**Imports:** `models` only.
**Must not:** keep state, or read any file but the one it is given.
**Tests:** its rules are tested through `load_content`, in the content test files. `tests/test_datafiles.py` covers only `show` (the 40-character cut, `\u` escapes, and the `[...]` and `{...}` fallbacks) and the imports.

---

## clock.py

**Purpose:** dates and seasons.
**Public:**
- `DAYS_PER_SEASON = 10`
- `next_date(date: Date) -> Date`: the following day.
- `season_of(date: Date) -> str`: `"spring"`, `"summer"`, `"autumn"` or `"winter"`. Days 1-10 are spring, 11-20 summer, 21-30 autumn, 31-40 winter, then the cycle repeats.

**Raises:** `ValueError` from both `next_date` and `season_of` if `date.day` is below 1. Only the value of `day` is checked, not its type.
**Details:** the season names come from `models.SEASONS`, in its order (session 23; until then they are clock's private `_SEASONS`, the same names in the same order). Nothing else about `clock` changes.
**Tests must cover:** day 1; the first and last day of each season; the wrap from day 40 to day 41 (spring again); a far-future day; the `ValueError` case.
**Next time this module is opened:** the docstring restates the season day ranges and the `ValueError` rule; point it at this section.

---

## people.py (system)

**Purpose:** the colonists' daily needs: eating, hunger, health.
**Public:** `propose(world: World, content: Content, rng: random.Random) -> list[Change]`
**Reads:** `world.colonists` and `world.resources["food"]` (a missing `food` entry counts as 0). `content` and `rng` are unused.
**Returns:** changes only. It never modifies the world it is given.
**Constants:** `FOOD_PER_COLONIST = 1`, `HUNGER_RELIEF = 30`, `HUNGER_GAIN = 20`, `STARVING_HUNGER = 80`, `STARVATION_HEALTH_LOSS = 10`, `STARVATION_MOOD_LOSS = 5`.
**Behaviour:**
- Only living colonists act.
- Food is handed out in the order colonists appear in `world.colonists`, `FOOD_PER_COLONIST` each, until it runs out. A colonist eats only if a full `FOOD_PER_COLONIST` is left; there are no partial meals.
- A colonist who eats: `adjust_resource` on `food` of `-FOOD_PER_COLONIST`, and `adjust_colonist` on `hunger` of `-HUNGER_RELIEF`.
- A colonist who cannot eat: `adjust_colonist` on `hunger` of `+HUNGER_GAIN`. If their hunger in the world `propose` is given (before its own changes) is `STARVING_HUNGER` or more, they also lose `STARVATION_MOOD_LOSS` mood and `STARVATION_HEALTH_LOSS` health.
- If a starving colonist's health would reach 0 today, add a `log` change with the text `"<name> has died of hunger."` (using the colonist's name).
- If anyone could not eat, add one `log` change with the text `"Not enough food for everyone today."`
- Amounts are always the full constants; `apply_changes` clamps colonist stats. Food changes never take food below 0, because only food that exists is handed out.
- Change order: colonist by colonist, in `world.colonists` order. An eater: `food`, then `hunger`. A colonist who goes without: `hunger`, then `mood`, then `health` (health last, so a death doesn't make `apply_changes` skip the mood change). Log changes come last: the shortage line, then death lines in colonist order.

**Tests must cover:** plenty of food; exactly enough; not enough (check who goes without); no food at all; a missing `food` entry; dead colonists ignored; starvation damage; the death log line; no colonists; and the standard system checks in ARCHITECTURE.md.
**Tests live in:** `tests/test_people.py` (297 lines: split it by topic before adding to it).
**Next time this module is opened:** the docstring says `propose` reads "the start-of-day world", which is wrong since D20 (it gets the world after `events` and `buildings`), and it restates the change-order rules. Point it at this section instead.

---

## events.py (system)

**Purpose:** random events: at most one a day, picked at random from `content.events` (D37).
**Public:** `propose(world: World, content: Content, rng: random.Random) -> list[Change]`, the same signature as every system.
**Now (a stub until session 26):** it returns a new empty list on every call, for any world. Its arguments are unused and unchecked, and it never draws from `rng`. Its tests, in `tests/test_events.py`, check an empty list for a default world and for a world with no colonists, a different list object on each call, and the standard system checks in ARCHITECTURE.md.

**(session 26) Real events.** Everything below replaces the stub.
**Reads:** `world.date` (for today's season, with `clock.season_of`), `world.resources`, `world.colonists` and `content.events`.
**Behaviour:**
1. If no colonist is alive, it returns `[]` without drawing.
2. The candidates are the events in `content.events` order whose `seasons` include `clock.season_of(world.date)`. If there are none, it returns `[]` without drawing. A `ValueError` from `clock`, for a hand-made day below 1, isn't caught.
3. One draw decides the day: `roll = rng.random() * 100`. Going through the candidates in order and adding up their `chance`s, the first candidate whose running total is greater than `roll` happens. If `roll` is at least the total of them all, no event happens, and it returns `[]`. So each event happens on `chance` percent of the days of its seasons, and two never happen on one day. A running total equal to `roll` doesn't count. Chances adding up to more than 100, which only hand-made content can have, leave the later events out of reach.
4. Who it affects: for `who` `"one"`, a second draw picks the colonist, `living[int(rng.random() * len(living))]`, where `living` is the living colonists in `world.colonists` order, and every `{colonist}` in the text becomes that colonist's name (plain replacement, never `str.format`). Any other `who` (in practice `"everyone"`) affects every living colonist, and the text is shown as it is.
5. Its changes, in this order, each with source `"events"` and reason `"event <event id>"` (for example `"event mould"`):
    - each pair in the event's `resources`, in order. A gain is `adjust_resource` of the full amount. A loss takes at most what the world holds (D21, D39): `adjust_resource` of minus the smaller of the loss and the amount in `world.resources`. If the world holds 0 or less of that resource, or doesn't have it, the pair gives no change. A gain of a resource the world doesn't hold is still proposed, and `apply_changes` refuses it (`setup` makes this impossible in a real game).
    - for each affected colonist, in `world.colonists` order, each pair in the event's `stats`, in order: `adjust_colonist` of the full amount, which `apply_changes` clamps.
    - a `log` change with the text.
    - if the event's `stats` change `health`: for each affected colonist whose health plus that amount is 0 or less, in `world.colonists` order, a `log` change `"<name> has died."`, with the colonist's name.
6. It never modifies the world it is given, and calls no `rng` method but `random()` (D37): once in step 3, and once more for a `"one"` event that happens.

**Tests must cover:** no events in content, no candidate in today's season, and nobody alive (each `[]`, with nothing drawn); the roll in each candidate's share, either side of a boundary (a running total equal to the roll doesn't count), and past the total; seasons, on the first and last day of a season; `"everyone"` (each living colonist in order, the dead left out); `"one"` (the second draw picking the first and the last living colonist, the dead not counted, and every `{colonist}` replaced); a gain; a loss in full, a loss cut to what's held, and a loss with nothing held or with the resource missing (no change, but the text still logged); full stat amounts; the order of the changes; the death line (health reaching exactly 0, and going below; no line when health stays above 0 or the event adds health); chances adding up to more than 100; `random()` the only method used, at most twice, checked with a fake generator that has nothing but a `random` method returning set values (for boundaries, pick values whose product with 100 is exact in floating point, such as 0.25 or 0.5); and the standard system checks in ARCHITECTURE.md. Tests build `Content` with hand-made `EventDef`s.
**Tests live in:** `tests/test_events.py`, whose stub tests session 26 replaces. If it nears 300 lines, split it by topic, with shared code in `tests/events_helpers.py` (D29), and list the files in the report.
**(session 26) Also:** making events real changes the end-to-end result on purpose, so session 26 regenerates it in the same commit (D17; the new expected result is in the end-to-end section). The docstring names the old heading "events.py, buildings.py, economy.py (systems)" and restates the stub and its "Later" plans: point it at this section.

---

## economy.py (system, stub)

**Public:** `propose(world: World, content: Content, rng: random.Random) -> list[Change]`, the same signature as every system.
**Behaviour (stub):** it returns a new empty list on every call, for any world. Its arguments are unused and unchecked, and it never draws from `rng`.
**Tests must cover:** an empty list for a default world and for a world with no colonists, a different list object on each call, and the standard system checks in ARCHITECTURE.md.
**Tests live in:** `tests/test_economy.py`.
**Later:** trade offers, price changes, supply ship visits. Making it real changes the end-to-end result on purpose (D17), and fails the engine's stub-pinning test on purpose (D41).
**Next time this module is opened:** its docstring names the old heading "events.py, buildings.py, economy.py (systems)" and restates the stub behaviour and the "Later" plans; point it at this section.

---

## buildings.py (system)

**Purpose:** each building's daily upkeep and production.
**Public:** `propose(world: World, content: Content, rng: random.Random) -> list[Change]`
**Reads:** `world.buildings`, `world.resources`, `content.buildings`, and `content.resources` for names in log lines.
**Behaviour:**
- Buildings act one at a time, in `world.buildings` order, against a running store that starts as a copy of `world.resources` (a missing resource counts as 0).
- A building whose `type_id` isn't in `content.buildings` raises `ContentError`: `building 'b2' has unknown type 'mine': not in content.buildings`, with ids quoted as in the engine's messages. It is raised wherever the building sits in the list, and no changes are returned. (`setup.new_world` and `setup.fit_world` make this impossible in a real game.)
- If the running store holds every `upkeep` amount in full (exactly enough counts), the building runs: `adjust_resource` of minus each upkeep amount, in `upkeep` order, then plus each `produces` amount, in `produces` order. The store is updated as it goes, so one building's output can pay a later building's upkeep the same day. A building's own output can't pay its own upkeep, because the check comes before it runs.
- Otherwise the building is idle today: it pays and produces nothing, and adds a `log` change with the text `"<building name> (<building id>) is idle: not enough <resource name>."`, naming the first upkeep resource that is short (its name from `content.resources`, or its id).
- Change reasons are `"<building name> (<building id>) upkeep"` and `"<building name> (<building id>) production"`. Every change's source is `"buildings"`.
- Amounts are trusted, as `setup.new_world` trusts content: one change per `upkeep` and `produces` entry, with no check for zero or negative amounts.
- A produced resource the world doesn't hold is still proposed (the running store counts it from 0), and `apply_changes` refuses it, since a change can never add a resource. `setup` makes this impossible in a real game.
- Change order: every running building's changes, building by building (upkeep, then production), then the idle lines in building order.
- It never draws from `rng`.

**Tests must cover:** production only; upkeep it can pay; upkeep it can't (idle line, no resource changes); two buildings where the first one's output pays the second one's upkeep; a building's own output not paying its own upkeep; two buildings short of the same upkeep resource (the first runs, the second idles); an unknown type; no buildings; never drawing from `rng`; and the standard system checks in ARCHITECTURE.md. Tests build `Content` with hand-made `BuildingDef`s.
**Tests live in:** `tests/test_buildings.py` (296 lines: split it by topic before adding to it).
**Next time this module is opened:** the docstring names the old heading "buildings.py (system, session 18)"; point it at this section.

---

## engine.py

**Purpose:** run one day, apply changes, say when the game is over.
**Public:**
- `make_rng(seed: int, day: int, system_name: str) -> random.Random`: returns `random.Random(f"{seed}:{day}:{system_name}")`.
- `apply_changes(world: World, changes: Sequence[Change]) -> World`: applies the changes one at a time, in order, with the rules in the change table in the models section and the details below. It returns a new world, leaves the input untouched, and does not move the date.
- `run_day(world: World, content: Content, orders: Sequence[Order]) -> DayResult`: runs one day, as in "One day, step by step" in ARCHITECTURE.md and the details below.
- `is_game_over(world: World) -> bool`: `True` when no colonist in `world.colonists` is alive (a world with no colonists counts as over), otherwise `False`. It looks only at each colonist's `alive` flag, never at health (D14). It never raises and never changes the world.

**`apply_changes` details:**
- It checks every column of the change table: `adjust_resource` needs field `""`, `adjust_colonist` a field in `models.COLONIST_STATS` (session 23; until then engine's private `_COLONIST_FIELDS`, the same three names), and `log` needs target `""`, field `""` and amount 0. Anything else raises `ChangeError`. Each change is checked before the dead-colonist skip, so a bad change to a dead colonist still raises.
- "Unknown resource id" means not in `world.resources`, so a change can never add a resource.
- An `adjust_resource` change that leaves the resource below 0 raises `ChangeError`, judged on the running total, with the amounts in the message (`from 3 to -7`). Exactly 0 is fine. This applies even to a resource that was already below 0, which only a hand-made world can have; a negative amount that no change touches is left alone, because `apply_changes` checks changes, not the world.
- Colonist stats clamp to 0-100. A colonist dies when a health change leaves their health at 0; hunger or mood at 0 never kills. The dead stay in `world.colonists`.

**`run_day` details:**
- It checks every order's `kind` before any system runs. Any kind but `end_day` raises `OrderError`. Empty `orders` count as `end_day`; several `end_day` orders still run one day; `target` and `args` on `end_day` are ignored.
- It runs the systems one after another: `events`, `buildings`, `people`, `economy` (D20). Each gets `make_rng(world.seed, world.date.day, name)`, made from the start-of-day date with the module name as `system_name` (D3, D8). Renaming a system's module would change all of its random outcomes, and the end-to-end result. Each system's `propose` gets the world as the systems before it left it, and its changes are applied before the next system runs. Each system's `propose` is looked up on its module when the day runs, so a test replaces a system by patching `propose` on that module (for example `outpost.people.propose`). Patching the module's name inside `engine` does nothing, with no error.
- When a system's changes raise, `run_day` stops there: no later system's `propose` is called, and no world is returned. There is no half-finished day.
- Then it moves the date on with `clock.next_date`.
- `DayResult.applied` is every change handed to `apply_changes`, in system order: log changes, changes clamped to no effect, and changes skipped because their colonist was already dead. `DayResult.log` is the `reason` of each log change, in that order.

**Messages:** `ChangeError` and `OrderError` messages give the position in the list (`index 2`) and, for a change, its `source`. Within `run_day`, a change's index is its position in the failing system's own list, not in the whole day's `applied`.
**Raises:** `ChangeError` (from `apply_changes`); `OrderError` (above); `ValueError` from `clock` for a hand-made world whose day is below 1; and any error a system raises, such as `ContentError` from `buildings` for a building whose type isn't in `content.buildings` (only a hand-made world, since `setup.fit_world` refuses unknown types).
**Must not:** print, read files, or keep state between calls.
**Tests must cover:** `make_rng` gives the same sequence for the same arguments and different sequences for different systems or days; each change kind; colonist clamping at both ends; a resource overdraw raises and landing exactly on 0 doesn't; death at health 0 and skipping changes to dead colonists; every `ChangeError` case; `run_day` advances the date by exactly one day; the same inputs give the same `DayResult`; the input world is untouched; a later system sees an earlier system's changes and an earlier one doesn't see a later one's, using monkeypatched fake systems; each system gets its own generator from the start-of-day date; the order of `applied` and `log` across systems; a failure in a later system gives no partial result; the stub-pinning test from session 7 (with the real systems, helpers' content and a world without buildings, only `people` changes the world; helpers' content has no events, so `events` proposes nothing there and the test pins `economy`, failing on purpose when `economy` gets real behaviour, D41); `is_game_over` (everyone alive, some dead, all dead, no colonists, a real `bool` returned, input untouched).
**Tests live in:** `tests/test_engine_apply_changes.py` (297 lines: split it by topic before adding to it), `tests/test_engine_run_day.py`, `tests/test_engine_systems.py` and `tests/test_engine_game_over.py`.
**Next time this module is opened:** when "Player orders" adds the first new change kind, move `apply_changes` and its checks into their own module. The docstring mentions "decisions included" and the history of session 15; point it at this section. If the stub-pinning test's comments say it pins `events`, make them say `economy` (D41).

---

## persistence.py

**Purpose:** save and load a `World` as JSON.
**Public:**
- `save_world(world: World, path: Path) -> None`
- `load_world(path: Path) -> World`

**File format:** a JSON object `{"format_version": 1, "world": {...}}`. The keys in `world` are the `World` field names: `seed`, `date` (as `{"day": n}`), `resources`, `colonists` (each with `id`, `name`, `health`, `hunger`, `mood`, `alive`) and `buildings` (each with `id`, `type_id`).
**Saving:**
- `save_world` first runs the same checks as `load_world`, and raises `ValueError` before touching any file if the world breaks one (D11). So every save can be loaded.
- It writes UTF-8 with 2-space indentation, non-ASCII characters left as they are, LF line endings and a final newline, so the same world gives the same bytes on every system (D12).
- It writes to a temporary file in the same folder, flushes it to disk, then replaces the real file. A failed or interrupted save leaves any existing save untouched and no temporary file behind.
- If it can't write (for example when the folder doesn't exist; it doesn't create folders) it raises `SaveFileError`.

**Loading:**
- A missing file, invalid JSON, a missing or unknown `format_version`, or a missing or wrongly typed field raises `SaveFileError`, and the message says which.
- It is as strict as `content.py`. Only whole numbers count as numbers (`true`/`false` and `30.0` are not whole numbers, and `format_version` must be the whole number 1). A top level or `world` that isn't an object counts as wrongly typed. Extra fields are ignored. A UTF-8 byte order mark is allowed. Any other failure to read the file, including JSON that Python can't read (a number with more digits than Python allows, very deep nesting), raises `SaveFileError`.
- It also checks the rules the game depends on: `date.day` at least 1, resource amounts at least 0, colonist health, hunger and mood from 0 to 100, `alive` true or false, and colonist ids and building ids each unique. A broken rule raises `SaveFileError`.
- It returns tuples (not lists) for `colonists` and `buildings`, and keeps `resources` in file order.
- It can't check ids against the data, because `persistence` only imports `models`; `setup.fit_world` does that.

**Messages:** every `SaveFileError` message starts with the file's path, then where the problem is, counting from 1 in file order, and ends with the bad value. Places are named `world:`, `date:`, `resource N (id "x")`, `colonist N (id "x")` and `building N (id "x")`, with nothing extra for the top level. Example: `savegame.json: colonist 2 (id "c2"): "health" must be a whole number from 0 to 100, got 150`. Reading the file uses the same messages as `content.py` (D33), so change them in both or neither: `file not found`; `the file is not UTF-8 text; save it with UTF-8 encoding`; `could not read the file (<reason>)`; `Python can't read this JSON: it is nested too deeply` for a `RecursionError`; and `Python can't read this JSON: a number in it has more than N digits` for any other `ValueError` (only Python's digit limit raises one), with N from `sys.get_int_max_str_digits()` at the time. Invalid JSON is the one read failure worded differently from `content`'s: `invalid JSON at line L, column C: <reason>`. A newer save gives `unknown "format_version" 2 (expected 1)`. A bad value nested too deeply for `json.dumps` to write is shown as `{...}` if it is an object and `[...]` otherwise, so writing a message can never crash (D28). Messages are shown to the player as they are.
**Save format changes:** any change to the shape of the saved world (a new field on `World`, `Colonist` or `Building`) bumps `format_version`, and older versions are refused with the `unknown "format_version"` message until the "Save-file version upgrades" item (D25); breaking old saves during Phase 2 is accepted. New resources or building types in `data/` don't change the shape: `setup.fit_world` handles them.
**Tests must cover:** a round trip returns an equal world; every `SaveFileError` case, including both "Python can't read this JSON" messages (the digit one under a limit the test sets, not the default); a deeply nested bad value in a field gives a `SaveFileError`, not a traceback (the depth found at run time); `save_world` refusing a value too deep to quote shows `[...]` or `{...}` (on Python 3.12 and 3.13 only this path reaches the guard); saving over an existing file; a failed save leaving the old file and no temporary file; `save_world` refusing a rule-breaking world; the file contains `format_version` 1; no dict, list or set at module level; `World`, `Date`, `Colonist` and `Building` built with keyword arguments. Use `tmp_path`.
**Tests live in:** `tests/test_persistence_load_file.py` (reading the file, the top level, JSON Python can't read, the deep-value check and the module checks), `tests/test_persistence_load_world.py` (the fields inside "world") and `tests/test_persistence_save.py` (saving; 299 lines, so split it by topic before adding to it).
**Next time this module is opened:** `persistence.py` is 297 lines, so the next addition (for example a new save field) needs a split first. A split adds a module, which is a contract and import-table change, so plan it in that item's contract.

---

## setup.py

**Purpose:** build a new game's first world, and fit a loaded world to the data.
**Constants:** `START_HEALTH = 100`, `START_HUNGER = 0`, `START_MOOD = 70`.
**Public:**
- `new_world(content: Content, seed: int, colonist_names: Sequence[str]) -> World`: the only place a new game's first world is built. The caller (`__main__`) chooses the seed and the names. The new world has:
    - day 1 (`Date(1)`) and the given `seed`;
    - each resource in `content.resources` at its `start_amount`, in content order, with ids taken from the `content.resources` keys;
    - one colonist per name, in order, with ids `c1`, `c2`, ... (`c10` follows `c9`), `START_HEALTH`, `START_HUNGER` and `START_MOOD`, alive. The names may be an empty sequence, and duplicate names are allowed;
    - `start_count` buildings of each type, in `content.buildings` order, with ids `b1`, `b2`, ... carrying on across types (`b10` follows `b9`). Building ids start at `b1` however many colonists there are, and a building's `type_id` is its key in `content.buildings`.

    It trusts `content` to have checked the amounts and `start_count`s.
- `fit_world(world: World, content: Content) -> World`: makes a loaded world match the data.
    - Each resource in `content.resources` that the world lacks is added at 0, after the world's own resources, in content order.
    - A resource in the world that `content` doesn't define raises `SaveFileError`: `the save doesn't match the data: resource "water" isn't in resources.json`.
    - A building whose `type_id` isn't in `content.buildings` raises `SaveFileError`: `the save doesn't match the data: building "b2" has type "greenhouse", which isn't in buildings.json`.
    - Only the first mismatch is reported: unknown resources first, in the world's order, then unknown building types, in the world's order.
    - Nothing else changes (same seed, date, colonists and buildings). It always returns a new `World` with its own `resources` dict, even when nothing was missing, and leaves the input untouched. It checks ids only; amounts and the game's rules stay with `persistence`.

**Imports:** `models` only.
**Must not:** print, read files, keep state, or use randomness.
**Tests must cover:** `new_world`: day 1, the given seed, resources from `start_amount` in content order, colonist ids and starting stats, an empty name list, ids past `c9`, no buildings when `content.buildings` is empty, counts and ids across two building types, a `start_count` of 0, ids past `b9`, buildings numbered afresh on every call. `fit_world`: an exact match (an equal world back), one missing resource (added at 0, at the end), several missing (content order), an unknown resource, an unknown building type, which mismatch is reported first, the input left untouched. Also: `engine` no longer has `new_world` or the `START_*` constants, and `setup` imports only `models` and no randomness.
**Tests live in:** `tests/test_setup_new_world.py` and `tests/test_setup_fit_world.py`.
**Next time this module is opened:** fold the `content_of` helper the two test files repeat into `tests/setup_helpers.py` (D29). The docstring names "setup.py (session 15)" and engine "Decided" lines that no longer exist, and `new_world`'s docstring restates every rule above; point both at this section.

---


## ui.py

**Purpose:** text screens and command parsing. The only module that may `print` or `input`.
**Constants:** `PROMPT = "> "` and `HELP_TEXT = "Commands: Enter or e = end the day, s = save, q = quit"`. `HELP_TEXT` must mention the short form of every command `parse_command` accepts (`e`, `s`, `q`) as a separate word.
**Public:**
- `render(world: World, content: Content, log: Sequence[str]) -> str`: the whole screen as text (below).
- `parse_command(text: str) -> Order | None`: strips surrounding whitespace and compares in lower case. Empty (including a line of spaces), `e`, `end` or `end_day` gives `Order("end_day")`; `s` or `save` gives `Order("save")`; `q` or `quit` gives `Order("quit")`; anything else, such as `"end day"`, gives `None`. Orders have empty `target` and `args`.
- `parse_yes_no(text: str) -> bool`: `strip()` then `lower()`, as `parse_command` does. `True` for `y` or `yes`; `False` for anything else, including a blank line and the `"quit"` that `ask` returns on closed input. `ui` has no yes/no prompt text of its own: whoever asks the question writes it.
- `show(text: str) -> None`: prints the text followed by a newline.
- `ask(prompt: str) -> str`: prints the prompt, reads one line and returns it without the newline. If input has been closed (`EOFError`), it returns `"quit"` straight after the prompt, printing no newline of its own, so the game exits cleanly. Other exceptions, such as Ctrl+C, are not caught.

**The screen:** `render` returns its lines joined with `"\n"`, with no trailing newline, laid out like this:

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

- The header is `Day N (season)`, with the season in lower case from `clock.season_of`. A `ValueError` from `clock` is not caught.
- Resources are listed in `world.resources` order as `  <name>: <amount>`, with the name from `content.resources[id].name`, or the id if `content` doesn't have it. Only the world's resources are listed, and one at 0 still gets its line.
- Buildings get one line per `type_id` in `world.buildings`, in order of first appearance, as `  <name>: <count>`, with the name from `content.buildings[type_id].name`, or the `type_id`. The count is how many entries have that `type_id`; ids aren't looked at, so a repeated id is still counted. Types that share a name keep separate lines, and only the world's types are listed (no `X: 0` lines).
- Colonists are listed in `world.colonists` order as `  <name>: health H, hunger U, mood M`, or `  <name>: dead`. The `alive` flag alone decides "dead" (D14).
- Resources, Buildings and Colonists always appear, and an empty section shows `  (none)`. The Log section appears only if there are log lines, each shown as-is after two spaces.
- `render` shows what it's given without checking it: numbers aren't clamped.

**Tests must cover:** the whole screen; the header and season; resources, including one at 0 and one missing from `content`; the Buildings section with none, one type, two types with counts, and an unknown type shown by its id; living and dead colonists; every log line, and no Log section without log lines; a world with no colonists; every `parse_command` and `parse_yes_no` case; `HELP_TEXT` naming `e`, `s` and `q` as words; `show` and `ask` (including closed input) using pytest's `capsys` and `monkeypatch`.
**Tests live in:** `tests/test_ui_render.py` (whole screen, header, resources, colonists, log; 300 lines, so split it before adding to it), `tests/test_ui_render_buildings.py` (the Buildings section), `tests/test_ui_yes_no.py` (`parse_yes_no`) and `tests/test_ui_commands.py` (`PROMPT`, `HELP_TEXT`, `parse_command`, `show`, `ask`).
**Next time this module is opened:** fold the `_section` helper the two render test files repeat into `tests/ui_helpers.py` (D29). The docstring mentions points "decided before and in the ui session" and "(session 16)"; point it at this section.

---

## `__main__.py`

**Purpose:** wire the modules together and run the game loop. Contains no game rules.
**Constants:** `DATA_DIR = Path("data")`, `SAVE_PATH = Path("savegame.json")`, `COLONIST_NAMES = ("Ava", "Ben", "Cleo")`, `LOAD_PROMPT = "Load saved game? (y/n) "`, `SAVED_TEXT = "Game saved."`, `GAME_OVER_TEXT = "Everyone has died. Game over."`, and the private `_SEED_LIMIT = 2**31`.
**Public:** `main(*, data_dir: Path = DATA_DIR, save_path: Path = SAVE_PATH, seed: int | None = None) -> int`: runs one game and returns the exit code (0 for a normal finish, 1 after an `OutpostError`). The file ends with `if __name__ == "__main__": sys.exit(main())`, so `python -m outpost` runs it and importing the module does not.
**Behaviour:**
1. Load content with `load_content(data_dir)`.
2. If `save_path` exists, ask `LOAD_PROMPT` with `ui.ask`. If `ui.parse_yes_no` says yes, load the save with `load_world`, then fit it to the data with `setup.fit_world(world, content)`. Otherwise, or with no save file, start a new game with `setup.new_world(content, seed, COLONIST_NAMES)`. `seed=None` means a random seed from `random.randrange(_SEED_LIMIT)` (0 to 2,147,483,647, D15). `seed` only affects a new game: a loaded game keeps the seed in its save.
3. Loop. Whenever the world is new, loaded or has just advanced a day, show the screen (`ui.render`, with the log lines of the day just run, or none after a start or load). Then, if `engine.is_game_over(world)`, show `GAME_OVER_TEXT` and stop. Otherwise ask for a command with `ui.PROMPT` and parse it:
    - `end_day`: call `engine.run_day(world, content, (order,))`.
    - `save`: call `save_world(world, save_path)` and show `SAVED_TEXT`. If it raises `SaveFileError`, show that message as it is instead (no `SAVED_TEXT`) and carry on: the game is not lost. Either way the screen is not drawn again.
    - `quit`: stop, without saving.
    - An unknown command, or an order kind `__main__` doesn't handle: show `ui.HELP_TEXT`. The screen is not drawn again, and nothing is sent to the engine.
4. Catch `OutpostError` around the whole run, show its message with `ui.show` and return 1. That covers a missing or bad data folder, and a save that `load_world` or `fit_world` refuses; such a save is left as it is, never silently replaced by a new game, so the player decides what to do with the file. Other exceptions are not caught, including the `ValueError` from `save_world` for a world that breaks the rules.

**Details:**
- `save_world` is caught only around the save itself; nothing else in the loop catches `SaveFileError`.
- `save_path` is in the working directory, which exists, so nothing creates folders. If `SAVE_PATH` ever moves into a subfolder, `__main__` must create it.
- Closed input needs no special code: `ui.ask` returns `"quit"`, which answers the load prompt as no and then quits.

**Tests (scripted input):** tests call `main(data_dir=..., save_path=..., seed=1)` with `tmp_path` and a hand-written `resources.json` (food, 30), replace `input` with `monkeypatch`, and compare the whole printed output with an exact transcript built from the real engine and `ui.render`. They rely on `ui.show` adding one newline and `ui.ask` printing its prompt with no newline (D16). They cover:
- a new game then quit: no load prompt without a save file, day 1 shown, exit code 0;
- one `end_day` then quit: day 2 shown, and the day's log lines appear on the next screen only;
- `save` then `quit`: the file exists, loads, and its seed is the one passed in;
- with a save present, `y` and `yes` resume it and anything else starts a new game;
- a save missing a resource the data has loads with it at 0; a save with a resource the data doesn't have ends with exit code 1 and the message;
- a failed save (its folder missing) shows the message and the game carries on to a later `q`; a `ValueError` on save isn't caught;
- an unknown command shows `HELP_TEXT` and the game carries on;
- a loaded world where everyone is dead shows the screen, then `GAME_OVER_TEXT`, and ends with exit code 0 without asking for a command;
- a corrupt save answered `y` returns 1 and shows the message;
- a missing data folder returns 1 and shows the message;
- closed input exits with code 0.

The failed-save test doesn't predict the message, because a write error can name a temporary file with a random name: it wraps `save_world` in `__main__`'s namespace and compares the output with the message the real one raised. If `__main__` ever calls `persistence.save_world` instead of importing it by name, that wrapper must change.
**Tests live in:** `tests/test_main_start.py` (constants, new game, the load prompt, fitting a loaded save, load and data errors, closed input, `main()`'s defaults) and `tests/test_main_loop.py` (ending the day, saving and failed saves, unknown commands, game over). Code they share (`Game`, `make_game`, `shown`, `PROMPT`, `END_DAY`) is in `tests/main_helpers.py`, which pytest doesn't collect; each test file has its own `game` fixture that calls `make_game` (D29).
**Also check by hand:** run `python -m outpost`, press Enter five times, type `save`, type `quit`, run it again and load the save.
**Next time this module is opened:** the docstring names the "(session 17)" block, which no longer exists; point it at this section.

---

## End-to-end test (tests/test_end_to_end.py)

**Purpose:** prove the real pieces work together over 60 days, and catch any change in game behaviour.
**Run:** load the real data with `load_content(Path(__file__).resolve().parent.parent / "data")`, start with `setup.new_world(content, 1, COLONIST_NAMES)` (`COLONIST_NAMES` imported from `outpost.__main__`), then call `engine.run_day(world, content, ())` 60 times, feeding each result's world into the next call. It keeps going after game over.
**Record:** one entry per day run: `{"day": ..., "resources": {...}, "colonists": [{"id", "health", "hunger", "mood", "alive"}, ...], "log": [...], "game_over": ...}`. `"day"` is the world's `date.day` just before `run_day`, so 1 to 60. The other fields come from `result.world`, `log` from `result.log`, and `game_over` from `engine.is_game_over`. There is no buildings field: it arrives with the "Player orders" item, when the building list can change during a game.
**Expected result:** `tests/expected/end_to_end_seed1.json`, a JSON list of the 60 entries, written as UTF-8 (real characters, not `\u` escapes) with 2-space indentation, LF line endings and a final newline. `tests/expected/.gitattributes` holds `*.json text eol=lf`. With the current data (D35):
- Days 1 to 30: food falls by 1 a day from 29 to 0; all three colonists stay at health 100, hunger 0 and mood 70; logs are empty.
- Day 31: the first `Not enough food for everyone today.` The bay's 2 food feeds Ava and Ben, and Cleo (`c3`) goes without. That line repeats every day until day 44.
- Cleo's hunger goes 20, 40, 60, 80, then stays at 100. From day 35 she is starving: health 90 and mood 65 that day, then 10 less health and 5 less mood each day.
- Day 44: Cleo's health reaches 0 and `alive` becomes false; the log is the shortage line, then `Cleo has died of hunger.`
- Days 45 to 60: Ava and Ben eat the bay's 2 food each day, so food ends every day at 0 and the logs are empty.
- `game_over` is false throughout.

**(session 26) Expected result with events:** making events real, with the seven events in `data/events.json`, changes the run, so session 26 regenerates the file with the reason "events are real" (D17). Worked out by the control from the contracts, the new run is as follows, and this list replaces the one above:
- Six days have an event, and its line is the day's first log line: days 5 and 56, `The sky clears, and everyone stays up to watch the stars.` (every living colonist's mood +5); day 10, `Ben twists an ankle on the loose rocks.` (Ben's health 90 from then on); days 12 and 25, `A supply pod from the orbital station lands near the colony.` (+6 food); day 43, `Cleo finds a patch of edible lichen by the ridge.` (+3 food, and Cleo's mood +5). No other day has an event.
- Food falls by 1 a day from 29 on day 1, except that it ends day 12 at 24, day 25 at 17 and day 43 at 2. It is 0 at the end of day 42, day 45 and every day from 46.
- Day 46: the first `Not enough food for everyone today.` Ava and Ben eat, and Cleo (`c3`) goes without. That line is logged every day until day 59; on day 56 it comes after the event's line.
- Cleo's hunger goes 20, 40, 60, 80, then stays at 100. From day 50 she is starving: health 90 and mood 75 that day, then 10 less health and 5 less mood each day, except that on day 56 the event's +5 mood cancels that day's loss.
- Day 59: Cleo's health reaches 0 and `alive` becomes false; the log is the shortage line, then `Cleo has died of hunger.`
- Day 60: the log is empty. Ava ends at health 100, hunger 0 and mood 80, and Ben at health 90, hunger 0 and mood 80.
- `game_over` is false throughout.

**Compare:** the test compares the record with the file as data: same values, same JSON types (`1`, `1.0` and `true` differ) and same order, including resource order. Whitespace, line endings and a UTF-8 byte order mark in the file don't count. On a mismatch, the failure names the first day and field that differ (`day 2, field colonists[1].hunger: expected 10, got 25`).
**Updating:** with the environment variable `OUTPOST_UPDATE_EXPECTED` set to `1` (surrounding spaces ignored), the test writes the file instead of comparing, creating `tests/expected/` if needed, and passes with a pytest warning saying the file was rewritten (D19). A missing file fails with the PowerShell, Command Prompt and bash commands that create it; a damaged one fails with the `git checkout` command that restores it. Every update is committed together with the change that caused it, and its reason goes into the session's report and then LOG.md (D17); never update it just to make a failure go away.
**Must not:** read or write anything except `data/` and the expected file, or use `ui` or the console. (Nothing checks this; it is a rule for whoever changes the test.)
**Tests:** the 60-day comparison; running the 60 days twice gives identical records; the record has exactly 60 entries; the exact bytes of a written file; the wording of the mismatch message.
**Next time this module is opened:** the module docstring restates the run (seed, day count, comparison rules); point it at this section.

---

## tools/make_prompt.py: one session's prompt in one file

**Purpose:** build one session's prompt as a single file, so the human pastes one thing instead of assembling sections and files by hand. It is a tool for the human, not part of the game. Since session 23, sessions run in Claude Code, which reads the docs itself, so the tool is no longer part of the routine (D36); it stays, with its tests, for a session run in a chat.
**Run:** from the repo root, for example:

```
python tools/make_prompt.py -s content.py -s clock.py -f outpost/content.py -f "tests/test_content_*.py" --note-file note.txt
```

- `-s NAME` (repeatable): a CONTRACTS.md section. It matches the one `## ` heading whose text, with backticks removed, starts with `NAME`, ignoring case (`-s end-to-end`, `-s __main__.py`). Only the start of a heading counts: `-s events.py` gives the events and economy section, and `-s economy` matches nothing. No match is an error that lists every heading; more than one is an error that lists the matching ones.
- `-f PATH` (repeatable): a file to include whole, given relative to the root with `/` or `\` (a leading `./` or `.\` is fine); an absolute path or one containing `..` is an error. A pattern with `*` is expanded by the tool (PowerShell doesn't expand it) to the files it matches, skipping folders, in `sorted()` order of their paths (capitals before lowercase). A path or pattern that matches no file is an error. A file named more than once is included once, where it first appears.
- `-n TEXT` or `--note-file PATH` (not both; the path is relative to the root): the session's closing instruction, added at the end. Optional; a blank note is left out.
- `--root PATH`: the repo root (default: the folder above `tools/`), so tests can point it at a temporary folder.

**Output:** `prompt.md` in the root, replaced on each run, in this order: `docs/PROJECT_BRIEF.md` and `docs/ARCHITECTURE.md` whole; the introduction of `docs/CONTRACTS.md` (all the text above its first `## ` heading, without the blank and `---` lines at its end, and left out if nothing else is there); the `models.py` and `tests/helpers.py` sections; the `-s` sections in the order given (each section once in the whole prompt, so naming one again, or naming one of those two, adds nothing); each `-f` file under a `### File: <path>` heading (relative to the root, with `/`) in a fenced block with no language tag, whose fence is at least three backticks and longer than any run of backticks in the file; then the note. A section runs from its heading up to, but not including, the next line that is exactly `---`, the next line starting with `## `, or the end of the file, whichever comes first. Parts are separated by a `---` line with a blank line either side. Trailing whitespace is trimmed from the docs, the introduction and the sections, and surrounding whitespace from the note; files are shown exactly. Inputs are read as UTF-8, dropping a leading BOM and turning CRLF or CR into LF. The file is UTF-8 with LF line endings and no BOM. The tool prints `Included:`, one line per part (the introduction as `docs/CONTRACTS.md (introduction)`), then `Wrote <path>: N lines`.
**Errors:** a missing doc, a bad `-s`, `-f` or `--note-file`, a file that isn't UTF-8, or a file that exists but can't be read (no permission, locked by another program) prints `error: ...` to stderr, naming the file, and exits with status 1, writing nothing (an old `prompt.md` is left as it was). `-n` with `--note-file` is a usage error (status 2).
**Imports:** the standard library only. Nothing in `outpost/` imports it, and it imports nothing from `outpost/`. `tools/` is not a package, so the tests load the tool from its path.
**Code:** `Part` and any other dataclass are built with keyword arguments, never by position (ARCHITECTURE.md).
**Must not:** change any file except `prompt.md`.
**Tests must cover:** a section cut at its `---`, at the next `## ` heading when it has no `---`, and at the end of the file, but not at lines that only look like these (`----`, ` ---`, ` ## `, `##x`); heading matching (prefix, case, backticks, no match, two matches); the brief, architecture, introduction, models and helpers parts always first and in that order, and the introduction left out when CONTRACTS.md has none; a section named twice included once; files whole, with patterns expanded and sorted and folders skipped; a file named twice included once, and a `\` path; errors for a missing file, a folder, an empty pattern, an absolute or `..` path, a missing doc or note file, a file that isn't UTF-8, and an unreadable file (simulated by making `Path.read_text` raise `PermissionError`), none of which write anything; `-n` with `--note-file` giving status 2; a file containing backtick fences; the note last, optional, from `-n` or `--note-file`; UTF-8 and LF output with no BOM; nothing changed but `prompt.md`; the printed summary; the default root; the imports; no dataclass built by position (checked in the source with `ast`); running as a script. Tests use `--root` with small fake docs in `tmp_path`.
**Tests live in:** `tests/test_make_prompt_sections.py` (the introduction, cutting sections, picking them by name), `tests/test_make_prompt_files.py` (`-f` files, patterns and fences), `tests/test_make_prompt_errors.py` (every error), `tests/test_make_prompt_output.py` (the whole prompt, the note, encoding, the printed summary) and `tests/test_make_prompt_script.py` (default root, imports, the `ast` check, running as a script), with shared code and the `repo` fixture in `tests/make_prompt_helpers.py` (D29).
