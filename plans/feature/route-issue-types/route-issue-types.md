# Issue types from the route file (F16)

## Goal
The owner adds an issue type (command, label, questions, starting band) by editing the route file,
not the code (META-PLAN § F16). A route file with `bug` and `feature` keeps working unchanged.

## Files
- `issue_bot/issue_type.py`: `IssueType` becomes data (`name`, `description`, `starting_band`);
  `DEFAULT_TYPES` is the old pair.
- `issue_bot/config.py`: `[types.<name>]` parsing and limits; labels, questions and Track defaults
  are checked against the file's types; `Config.types`.
- `issue_bot/complexity.py`: `rate` takes the starting band; `STARTING_BAND` is gone.
- `issue_bot/intake.py`, `issue_bot/bot.py`: commands come from `config.types`; the set is logged.
- `example.routes.toml`, README, `docs/COMPLEXITY.md`, `docs/SMOKE-TEST.md`; tests.

## Decisions
All are recommended options built for the owner to confirm.
- **DD-1 One set for the whole file** (META-PLAN open decision a). A server has one command list, so
  a type on one route only would show a command that other channels must refuse. Every route gives
  each type its label and questions. Alternative: each route repeats the set and startup compares
  them. Containers that share a token must declare the same set; nothing can compare them, so each
  logs `report commands: …`.
- **DD-2 The starting band belongs to the type** (open decision b), not the route. Alternative: an
  optional per-route band.
- **DD-3 No `[types]` means `bug` and `feature`; tables are the whole set.** Existing files load
  unchanged, and a type can be dropped too. Forgetting `[types.bug]` can't lose `/bug` silently: the
  route's `bug` label is then refused, naming it. Alternative: tables add to the default pair.
- **DD-4 At most 7 types, descriptions of at most 60 characters.** `/help` lists every type in one
  2000-character message (F14's contract); with the longest names and ten channels this is the most
  that fits. Alternative: split `/help` in two messages and allow more.
- **DD-5 Names are lowercase letters, digits and `-`, up to 32.** Discord also allows `_` and other
  alphabets; `_` can turn the bold summary into italics. `help` is refused.
- **DD-6 The owner writes the description; the form and summary say "New <name>".** Alternative: a
  second key for a display name.

## After a restart
Previews, forms and Retry buttons live in memory under random ids, so none from before a restart can
reach a new type: Discord shows its own failure notice and nothing is filed, as before F16. A
removed type's command disappears at the sync. A test drives discord.py's own lookup for each.

## Steps
1. `IssueType` as data; `rate` by band.
2. Parse and check `[types]`; check each route against it.
3. Commands from `config.types`; the startup line.
4. Tests: every refusal, a third type from command to filed issue, the largest set in `/help`,
   the unchanged payload of an existing file, controls from before a restart.
5. Template and docs.

## Not proven without a live run
That Discord accepts and shows a declared command. The limits used are Discord's documented ones as
discord.py 2.7.1 states them; no call was made.
