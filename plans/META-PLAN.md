# META-PLAN — discord-github-issue-bot feature rollout

> **What this file is.** The execution manifest: F-IDs, order, ★FOCUS, status, the
> code-level Baseline, Standing invariants, per-feature contracts and couplings. Each
> feature runs as its own session via `/run-feature`; features enter only via
> `/new-feature`. The git repository, not conversation memory, carries state between
> sessions.
>
> **What it does not own.** End state, capabilities and phases: [`ROADMAP.md`](ROADMAP.md)
> (rows cite a phase; this file never restates the vision). Implementation steps: each
> feature's plan file. Run/test commands: `README.md`.

---

## Project facts

<!-- Per-project values the global workflow skills read instead of hardcoding. Keep the
Fact names exactly as written; use `none` for an optional fact that does not apply.
Machine-local values go in `.claude/skill-config.md`.
Every row ships with a value, never bare template text. Merge strategy, Worktree prefix,
Install command and Port caveats default to the common small-project values below; change
one only when the project differs (`merge`/`rebase`/`n/a` with no PRs; a prefix when features
run in sibling worktrees, which then usually need an Install command and Port caveats).
Verification is stack-specific, e.g. Python venv `cd backend && .venv/bin/pytest`, Node
`npm test`, both `cd backend && .venv/bin/pytest && cd .. && npm test`. Until a test runner
exists, write `pending — set by F<n>` (or `pending — set by the first feature with tests`);
/run-feature stops on a `pending` Verification exactly as on a missing one.
With `Merge strategy` `n/a` (no PRs), `/run-feature` runs its no-PR mode and also requires
`Branch`, `Merge gate` and `Push`, and reads an optional `Backup before edit` (unset means git
is the backup). Add those rows (prose instructions, followed as written); `PR link form`,
`Worktree prefix` and `Port caveats` are then unused. -->

| Fact | Value |
|---|---|
| Verification | `.venv/bin/pytest` |
| PR link form | `[#N](https://github.com/4IRL/discord-github-issue-bot/pull/N)` |
| Merge strategy | `squash` |
| Worktree prefix | `none` |
| Install command | `none` |
| Port caveats | `none` |

---

## Where the work stands

**★FOCUS: `F11` — Deploy on `c4i`** (blocked on homelab#P3; branch `feature/deploy-c4i`).

Phases 1 through 3 are complete on `main`; in Phase 4, each report is filed at most once (F12),
failures are retried, with a Retry button on a filing error (F13), `/help` explains how to
report (F14), and the preview names likely duplicates (F15). F11's live deploy waits on homelab's
`c4i` Docker stage (homelab Phase 3); F16 is runnable now. Phase 5 (self-service registration: F18, then F19) is
queued after Phase 4.

<!-- Two or three sentences at most: what is runnable today, what is gated and on what.
Shipped work is git's record (`gh pr list --state merged`), not this file's. -->

### Shortest path to the focus feature

F11 has one unmet prerequisite outside this repo.

1. **homelab Phase 3** (homelab#P3): `c4i`'s Docker stage, which places the token and key files
   F11 mounts. Repo-side F11 work (image, compose file, health signal, `--clear-commands`) can be
   planned before it lands (ROADMAP *Sequencing rationale*).
2. **Run F11** (`/run-feature F11`, effort M): the bot runs unattended on `c4i` as a container,
   deployed by one documented command over `ssh c4i`.

A live run needs the bot invited with the `bot` and `applications.commands` scopes and View
Channel, Read Message History, Send Messages, Create Public Threads and Send Messages in Threads
on each route's intake channel, plus F5's GitHub App (README § Discord setup and § GitHub App setup; runbook
`docs/SMOKE-TEST.md`, which uses a separate test server).

---

## Feature list (intake record)

> Written only by `/new-feature`; `/run-feature` removes a line at fold-back.

**Next F-ID:** `F20`

- [ ] **F11** (added 2026-10-28): Phase 4: deploy on `c4i` (the Pi 4) as a container with automatic restart, a memory limit, a health check and readable logs, deployed by one documented command over `ssh c4i`; folds in the deferred `--clear-commands` follow-up.
- [ ] **F16** (added 2026-10-28): Phase 4 quality of life: more issue types, declared in the route file rather than in code.
- [ ] **F18** (added 2026-11-17): Add a `/register` command to the Discord bot that pulls up a modal and prompts the user for a github repo link. We will need to reconfigure the way an app ID is stored and recalled (currently in `.env`). If the repo is already linked, relay that to the user. If not, register it and check if the GitHub App is installed for that repo. If not, prompt the user to navigate GitHub to install it.
- [ ] **F19** (added 2026-11-17): Create a configurability to the bot, allowing the user to have a bot instance listen to all Discord channels and map to any number of GitHub repos. Rather than carry hardcoded values in the `.env`, the bot could be invoked in any channel within the Discord guild/server. The issue/feature modal will have a drop-down that corresponds with the registered repos.

---

## Backlog summary (remaining work only)

| Order | Feature | Effort | Depends on | Phase |
|---|---|---|---|---|
| ★ 1 | **F11** — Deploy on `c4i` **[FOCUS]** | M | homelab#P3 (c4i Docker stage) | 4 |
| 2 | **F16** — Issue types from the route file | L | soft: F6, F17; couples: F4, F8, F14 | 4 |
| 3 | **F18** — Repo registry and `/register` | XL | couples: F11, F16 | 5 |
| 4 | **F19** — Any-channel intake with a repo dropdown | L | F18; couples: F14, F15, F16 | 5 |

<!-- *Depends on* holds dependency edges in the grammar of
/home/rmila/Code/_STRONGHOLD/plans/roadmap.md §3.1 *Dependency edges and `NEXT.md`*, which is
the authority. Address: `<repo>#F<n>` or `<repo>#P<n>`. `<repo>` is the directory name under
`/home/rmila/Code` (`stronghold` for the stronghold); a bare `F<n>`/`P<n>` means this repo;
`P2.5` addresses an inserted phase. `P<n>` exists only for a repo whose ROADMAP has
`### Phase N:` headings (or, with no ROADMAP, a `STATUS.md` with `## Phase N` headings), never
for `stronghold`. Kinds: a bare ref blocks; `soft:` enables (never gates); `couples:` marks a
shared contract (never gates); `cond: <text>` is a manual gate with no address yet; `—` means
none. Parse rules: split the cell on `;` into groups, outside parentheses; a kind prefix at the
start of a group applies to every `,`-separated ref in that group (a prefix anywhere else is
not in the grammar); a `cond:` group is never split on `,`: its whole text, to the next `;`
outside parentheses or the cell end, is one gate; a `(note)` after a ref is ignored by readers
and never split (an IDEAS id goes in a note, e.g. `soft: meals4irl#F3 (X-004)`). Prefixes are
lowercase and exact, never bolded; an unbalanced `(` is reported, not guessed. A ref to a
shipped (folded-back) F-ID stays valid; whether it is done follows the §3.1 done rule. Only the
waiting feature declares an edge. `/new-feature` writes and checks refs.
A legacy `external:` or `**external:**` at the start of a `;` group reads as `cond:`
for that group until backfilled (`F3, F4; external: canary repo` = hard F3, F4 plus a manual
gate), unsplit like `cond:`; any other text not in the grammar is reported, never guessed. A
superseded row (Feature cell struck through with `~~`, *Depends on* starting `**superseded`)
holds its supersession note, not edges; readers skip it. -->

**Effort tally (remaining).** 13 pts (S=1 / M=2 / L=3 / XL=5): Phase 4 5 (F11, F16),
Phase 5 8 (F18, F19).

**Shipped (Phase 4):** 3 pts since 2026-12-27, last F15.

---

## Status ledger

> Maintained by `/run-feature` (`pending` → `in-progress` → `in-review`; a verified-merged
> row is deleted at fold-back). Never hand-delete a row. Git wins any conflict.

| Feature | Status | Branch | PR |
|---|---|---|---|
| **F11 — Deploy on `c4i`** ★FOCUS | pending | `feature/deploy-c4i` | — |
| **F16 — Issue types from the route file** | pending | `feature/route-issue-types` | — |
| **F18 — Repo registry and `/register`** | pending | `feature/repo-registry` | — |
| **F19 — Any-channel intake with a repo dropdown** | pending | `feature/any-channel-intake` | — |

---

## Baseline: the codebase as it exists today (`main` at PR #34, `6802241`)

> The Assumed starting state for every remaining feature unless its section says
> otherwise. Describe what *is*, never what changed.

**Repo.** `4IRL/discord-github-issue-bot`, checked out at
`~/Code/discord-github-issue-bot`. `.claude/settings.json`'s sandbox `allowWrite` still also
lists the pre-rename folder path.

**Stack.** Python 3.12 + discord.py (Gateway client), aiohttp for the GitHub REST API and
PyJWT + cryptography for GitHub App auth, packaged as a Docker image. Clarifying questions are
per-route, per-type data in the route file; triage is documented rules in code
(`issue_bot/complexity.py`, members' copy `docs/COMPLEXITY.md`).

**Domain model.** `issue_bot/issue_type.py`: `IssueType` (`bug`, `feature`), a leaf module;
each type is one slash command and one target label. `issue_bot/complexity.py` (pure, imports
only `issue_type`): `Complexity` StrEnum `S`, `M`, `L`, `XL` in that order;
`rate(issue_type, answers)` starts at `STARTING_BAND` (bug S, feature M) and raises one step at
`RAISE_ONE_AT` (800) and two at `RAISE_TWO_AT` (2000) total stripped answer characters, capped at
XL; `complexity_label(band)` is `complexity:<band>`. `issue_bot/handler.py`: frozen
`IssueCandidate` (type, title, `answers`, `complexity`, author id/name, message id/url, target, track),
built only by `candidate_from_submission(issue_type, title, answers, complexity, reporter,
message, target, track=None)` with the bot's summary message as `message`; `IssueCandidate.track` (the Track
option to set, not member text) stays in repr. `answers` is a tuple of
`(question label, answer)` pairs in question order, blanks included. Member text and names are `repr=False`. Adding or changing a
type's questions is route-file data; a new issue type still needs an `IssueType` member (it is a
slash command and a required label).

**Interfaces.** `issue_bot/config.py`: `Config.from_env(env)` reads, in order, `DISCORD_TOKEN`,
`DISCORD_GUILD_ID`, `UNROUTED_COMMANDS` (`UnroutedCommands` `refuse`/`ignore`), `GITHUB_ORG`
(an owner name), `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, `GITHUB_APP_PRIVATE_KEY_PATH`
(an `RSAPrivateKey` loaded from that PEM file) and `ROUTES_PATH`; the token and key are
`repr=False`. `Config.routes` is a read-only `Mapping[int, TargetConfig]` keyed by channel id in
file order (frozen again in `__post_init__`), built by `load_routes(path, org)`: a TOML file of
`[routes.<name>]` tables (name `[a-z0-9][a-z0-9_-]*`), each with the `ROUTE_KEYS`
`channel_id`, `channel_name`, `category`, `repo` (`owner/name`, owner equal to `GITHUB_ORG`
case-insensitively), `repo_id`, a `labels` table mapping `bug` and `feature`, `questions`:
one `[[routes.<name>.questions.<type>]]` array per type, each with 1–4 (`MAX_QUESTIONS`) tables of
exactly `label` (1–45 characters, unique within the type), `style` (`short`/`paragraph`) and
`required` (a TOML boolean), and the one optional key `project`: a `[routes.<name>.project]` table
of exactly the `PROJECT_KEYS` `number` (positive int, the Project's number in the repo owner's
org), `status_field`, `status` (the Status option new items get) and `effort_field` (names, not
ids; read by `_route_project`, which returns `None` when the table is absent), plus the optional
`track_field` (the Track single-select's name) and `[routes.<name>.project.track_default]` (`bug`
and/or `feature` → an option name; only with `track_field`, else `… needs track_field`; parsed by
`_route_track_defaults`, names stripped). It rejects an
empty file, unknown keys, non-positive or non-int ids, blank strings and a `channel_id` two routes
share. `TargetConfig` is `name`, `channel_id`, `channel_name`, `category`, `github_repo`,
`github_repo_id`, `labels` (one per `IssueType`, checked in `__post_init__` and read-only),
`questions` (`Mapping[IssueType, tuple[Question, ...]]`, frozen `Question(label, style: QuestionStyle,
required)`, one entry per type, read-only) and `project` (frozen `ProjectConfig(number,
status_field, status, effort_field, track_field=None, track_defaults=())` or `None`, where
`track_defaults` is a tuple of `(IssueType, str)` pairs in `IssueType` order; no code default,
checked in `__post_init__`).
Every `ConfigError` names the key (env key or `routes.<name>.<key>`), never the value; an
unreadable file or a TOML syntax error is `ROUTES_PATH must name a readable TOML route file`
(no parser text). The 4irl/chores4irl values appear outside tests only in `example.env`
(`GITHUB_ORG=4IRL`) and `example.routes.toml` (one `[routes.c4i]` route, placeholder ids 0, with
a `[routes.c4i.project]` table for Project #2 with `track_field = "Track"` and a `bug = "A · Bugs"`
default); both are pinned by drift tests in
`tests/test_config.py` (`test_example_routes_shape` also runs `_route_project` and checks the Track
values). chores4irl's `bug` and `enhancement` labels
exist (checked by F5, 2026-10-18). `DISCORD_GUILD_ID` is also the one guild the slash commands are
synced to.

**Key modules / UI.** Slash-command intake lives in `issue_bot/intake.py`.
`intake_command(issue_type, routes, unrouted, on_candidate, filing_check=None, track_lookup=None,
report_search=None)` builds one guild command per `IssueType` (`/bug`, `/feature`) and looks the route up with
`routes.get(interaction.channel_id)` at call time (a thread's own id is unrouted). With no route it
sends the private `INTAKE_REFUSAL` (logged `refused …`), or with `UnroutedCommands.IGNORE` returns
without responding (logged `ignored <type> outside this instance's routes interaction_id=…
channel_id=…`). Otherwise it runs `filing_check(target)` within
`FILING_CHECK_TIMEOUT` (2 s): on a `GitHubError`, a timeout or any other error it sends the
private `FILING_UNAVAILABLE_REPLY` and opens no modal. Then it opens `IntakeModal(issue_type,
target, on_candidate, draft=None, preview=None, track_lookup=None,
report_search=None)`: a required Title (`ui.Label`-wrapped
`TextInput`, max 100 = `THREAD_NAME_LIMIT`), then one `TextInput` per
`target.questions[issue_type]` (`answer_inputs`, max `ANSWER_MAX_LENGTH` 4000), prefilled from a
`Draft(title, answers, suggested, complexity, overridden, track=None, hints=())` when one is given, and a 30-minute
timeout. `on_submit` rates the answers (`suggested`); the band is the previous draft's when that
draft was `overridden` (an override sticks across Edit), else `suggested`. A fresh `on_submit`
defers privately (`thinking=True`), normalizes the title (no letter or digit gets
`BLANK_TITLE_REPLY`) and sends a private preview (`PREVIEW_REPLY`, an embed from
`preview_embed(draft, author_name)`, its description cut past 4096 characters with
`PREVIEW_SHORTENED_NOTE`, plus a `COMPLEXITY_FIELD` field reading `COMPLEXITY_CHOSEN` when
overridden, else `COMPLEXITY_SUGGESTED`, and with `track_row=True` a `TRACK_FIELD` field reading the
pick or `TRACK_NONE`) with a `PreviewView`; nothing is posted or filed (logged
`previewed <type> interaction_id=…`). On a fresh submit for a route whose project has a
`track_field`, `_track_choices` awaits `track_lookup(target)` (`TrackLookup`, wired to
`GitHubClient.track_options`) within `FILING_CHECK_TIMEOUT`; a failure logs WARNING `could not read
track options for <type> interaction_id=…: <type> stage=… status=…` (`: timeout`, or type only)
and shows no row. The type's `track_defaults` name is pre-selected only when it is among the
first `TRACK_OPTION_LIMIT` (25) options (else silently none). An Edit reuses the old preview's
options and pick (a cleared pick stays cleared) and never re-queries. Together with that lookup
(`asyncio.gather`, so the preview still waits 2 s at most), `_duplicate_hints` awaits
`report_search(target)` (`ReportSearch`, wired to `GitHubClient.open_issues`) and keeps the open
issues this App filed from a report in the route's channel; matching ones go in `Draft.hints` and
show in a last `HINT_FIELD` field ("Already reported?"). A member without Read Message History gets
none. A read logs counts only (`earlier reports for <type> interaction_id=…: read … open issues, …
by this bot, … from this channel, … shown`); a failure is a WARNING `could not read earlier reports
for <type> interaction_id=…: …` and shows none. An Edit compares its new title with
`PreviewView.earlier_reports` and never re-queries. `PreviewView` (fixed `PREVIEW_TIMEOUT` 600 s deadline from
the submit; each button press trims the view's timeout back to it) has S/M/L/XL buttons on row 0
(the current band `primary`, set by `_paint`), File and Edit on row 1 and, when it has
`track_options`, a `discord.ui.Select` on row 2 (`TRACK_PLACEHOLDER`, `min_values=0`,
`max_values=1`, `required=False`, values are indexes, labels cut to `TRACK_LABEL_LIMIT` 100, the
pick `default`):
- **S/M/L/XL** (`_choose`) sets the band and `overridden=True` before any `await`, then edits the
  preview in place (embed and view only); it logs nothing, and a closed view ignores it;
- the **Track** select (`_pick_track`) works the same way, setting `Draft.track` (or `None`);
- **File** sets its close guard and the shared `Report.filed` latch before any `await` (when the
  latch is already set it answers `ALREADY_FILED_REPLY` instead, logged `refused second file
  <type> interaction_id=…`), acks with `FILING_REPLY` (buttons and hint field removed, rest of the
  embed kept), then runs
  `_post_and_file`: post the public summary `**New <type>** from <@id>:
  <escaped title>` with `AllowedMentions.none()` and `suppress_embeds=True` (a missing channel or
  Discord error gets `SUMMARY_FAILED_REPLY` and files nothing), hand `(summary, candidate)` to
  `on_candidate`, confirm privately with `SUBMITTED_REPLY` and the summary link;
- **Edit** reopens the modal prefilled (`preview=` set). That submit answers with
  `response.edit_message` (a new preview and view in place, its own deadline, even after the old
  one expired, sharing the old view's `Report`); a blank title gets `BLANK_TITLE_EDIT_REPLY`; an
  Edit submitted after the report was filed gets `ALREADY_FILED_REPLY` (logged `refused edit of
  filed <type> interaction_id=…`); the old view closes only after the edit lands;
- expiry edits the preview to `PREVIEW_EXPIRED_REPLY`, buttons and hint field removed and the
  rest of the embed kept, and files nothing (logged `preview expired <type>
  interaction_id=…`); it does nothing once a sibling preview filed the report.

`Report` (a dataclass with one `filed: bool`) is one intake session: a fresh submit starts one,
and every preview its Edits open shares it, so the session files once (F12). `filed` marks the
File press, not a successful filing: a File whose summary post then fails still ends the session.
The guard is in-process only.

`issue_bot/hints.py` (pure, never logs) holds the hint rules: `channel_reports(issues, channel_id)`
keeps issues whose author line (`issues.reported_link`) links a message in that channel;
`similar_reports(title, reports)` returns at most `HINT_LIMIT` (3), closest first, scored on shared
word stems (`MATCH_SCORE`, `MATCH_SHARE`; English only; `tests/title_pairs.py` holds the scored
examples); `clean_title` makes a title safe inside a code span. A hint links the earlier Discord
post, not GitHub, and shows the title as filed, never a later rename.

`IntakeModal.on_error`, `PreviewView.on_error` and `bot.RetryView.on_error` share `report_error`: type, issue type,
`modal`/`preview`/`retry`, interaction id, status and code (`discord_error_fields`), never `exc_info`,
and a private `INTAKE_ERROR_REPLY`. Every reply failure is caught and logged.

`issue_bot/bot.py`: `IssueBot(discord.Client)` with the guilds intent only (no message
intents, no `on_message`). `IssueBot(config, on_candidate=open_issue_thread,
filing_check=None, project_check=None, track_lookup=None, report_search=None)` registers the two report commands and
`/help` (each with `config.routes` and `config.unrouted`) on `IntakeTree` (a `CommandTree` whose
`on_error` logs type, command, interaction id, status and code) with `guild=` always set. `setup_hook`
runs once per process. It syncs the commands to the configured guild (`synced N commands to
guild …`; a failure is logged and the bot keeps running), then runs the startup GitHub check for
each route in file order, one after another (`github access ok for repo_id=…` or
`github access check failed …`; a failure moves on to the next route). After a route's access
check passes and when it has a `project`, `project_check(route)` (`ProjectCheck`, wired to
`GitHubClient.project_fields`) logs `github project ok for repo_id=… project=…` or ERROR
`github project check failed for repo_id=… project=…: <type> stage=… status=…` (type only for a
non-`GitHubError`), and a WARNING `github project track field has N options; only the first 25
can be picked repo_id=… project=…` past `TRACK_OPTION_LIMIT`; `ProjectCheck` returns
`ProjectFields`. It never stops the bot. `on_ready` sanity-checks
every route's channel once per process (Gateway reconnects refire it) with
`channel_problems(channel, route, guild_id)`: a missing channel logs at ERROR, a guild, name or
category mismatch at WARNING (`channel <id> name is …, expected …`); neither stops the bot.
`on_error` logs the exception type and event name only.

`issue_bot/help.py`: `help_command(commands, routes, unrouted)` builds `/help` from the report
`Command` objects `IssueBot` registers; it replies with one private plain message (`help_text`, no
embed, `NO_MENTIONS`) and never calls GitHub. In a routed channel the text opens with `HELP_HERE`,
plus the `HELP_TRACK` line when the route's project has a `track_field`. Elsewhere it names the
intake channels the asker can view (`_elsewhere`, at most `HELP_CHANNEL_LIMIT` 10; `HELP_NO_CHANNEL`
when there are none), or with `UnroutedCommands.IGNORE` sends nothing (logged `ignored help outside
this instance's routes interaction_id=… channel_id=…`). Command names and descriptions, the bands
and the preview's minutes are read from the code that defines them.

Thread helpers live in `issue_bot/threads.py`: `thread_name` (title cut to 100 characters with
`…`) and `open_thread(message, name)`. `open_thread` reuses `message.thread`, else calls
`create_thread(name=…)` (channel-default auto-archive), recovers a 160004 "already created"
with `message.fetch_thread()`, and logs any other `HTTPException` by type, status and code,
returning `None`. `filed_reply(issue, title, complexity, roadmap)` formats the link message,
`Filed as GitHub issue #<number> (complexity <band>): <escaped title>` with the `html_url` on the
next line (`FILED_REPLY`), plus a third line when `roadmap` is `True` (`ROADMAP_ADDED_NOTE`,
"Added to the roadmap.") or `False` (`ROADMAP_FAILED_NOTE`, "Couldn't finish adding it to the
roadmap; the owner can fix it by hand."); `None` (no Project) adds nothing.

The bot needs the `bot` and `applications.commands` invite scopes and View Channel, Read
Message History, Send Messages, Create Public Threads and Send Messages in Threads on each
route's intake channel. Read Message History also covers replying to the summary message. Guild commands persist on Discord after the bot stops; a redeploy re-syncs
them.

GitHub filing: `issue_bot/github.py` `GitHubClient(app_id, installation_id, private_key, *,
transport=None, clock=time.time, sleep=asyncio.sleep)` mints an App JWT, then an installation token scoped to the target's repo id with
`issues: write`, plus `organization_projects: write` only when the route has a `project`, cached
per `(repo id, has project)` until 5 minutes before expiry (dropped on a 401).
`create_issue(target, title, body, labels)` POSTs to `repos/<target.github_repo>/issues` and
returns `FiledIssue(number, html_url, node_id)`, or raises `GitHubError(stage, status)` (`stage` is
`token`, `label`, `issue`, `lookup`, `open-issues`, `project`, `project-item`,
`project-field` or `project-track`; `status` is None on a
transport failure, 200 for a GraphQL `errors` body or a lookup mismatch).
Every request goes through `_request(stage, url, headers, payload, method="POST", *,
idempotent=True)`; the injectable `Transport` returns `(status, data, headers)` (header keys
lowercased). It tries up to `MAX_ATTEMPTS` (3): a rate limit (any 429, a 403 with `retry-after` or
`x-ratelimit-remaining: 0`, or a GraphQL 200 whose `errors` include `RATE_LIMITED`) waits what
`retry-after` (else `x-ratelimit-reset` minus `clock()`) asks, for every request, and raises at
once when that wait is unknown, ≤ 0 or over `MAX_RETRY_WAIT` (60 s); a transport error or
500/502/503/504 backs off `BACKOFF_BASE` (1 s) doubling to `BACKOFF_CAP` (8 s), only when
`idempotent` (`create_issue` passes `False`, so a POST that may have landed is never re-sent).
Out of attempts it raises `GitHubError(stage, status, rate_limited=…)`, always `from None`
outside the except block; `GitHubError.transient` is a status of None, 500/502/503/504 or
`rate_limited`. Sleeps go through the injected `sleep` (tests never sleep for real).
`find_issue(target, matches)` GETs the repo's `LOOKUP_PAGE_SIZE` (100) newest issues and PRs
(`state=all`, newest first) and returns the newest issue (PRs skipped) whose body `matches`, else
`None`; any failure is `GitHubError` stage `lookup` (`token` when no token can be had; a 401 drops
the cached token; a matching item with a malformed number, URL or node id is `lookup` with status
200).
`open_issues(target)` (GraphQL `OPEN_ISSUES_QUERY`, stage `open-issues`) reads the
`OPEN_ISSUES_LIMIT` (100) newest open issues and returns `OpenIssues(read, own)`: the count, and an
`OwnIssue(number, filed_title, body)` for each one this App wrote (`viewerDidAuthor`), with its
title from before any rename; transferred issues are left out.
`project_fields(target)` (GraphQL `PROJECT_FIELDS_QUERY` on `GRAPHQL_URL`) resolves the
route's Project node id, Status field and option and Effort field and one option per
`Complexity` band by name into a frozen `ProjectFields`, plus, when the route names a
`track_field`, `track_field_id` and the read-only `track_option_ids` (name → id, Project order;
a missing or malformed Track field leaves them `None`/empty, never a mismatch), cached per
`(owner, ProjectConfig)` for the process (never cached on failure; `ValueError` for a route with
no project). `track_options(target)` returns the option names (`()` with no project or Track
field, without a lookup); `set_track(target, item_id, track)` runs `SET_TRACK_MUTATION` (one
`track` alias) under stage `project-track` (an unknown option or field raises before any request).
`add_to_project(target, issue, band)` runs `ADD_ITEM_MUTATION` (`addProjectV2ItemById`), then
`SET_FIELDS_MUTATION` (two aliased `updateProjectV2ItemFieldValue`, option ids as GraphQL
`String`) and returns the item id; a `project-item` or `project-field` failure there, like a
`project-track` failure in `set_track`, drops that route's cached ids (`_drop_project`) before
re-raising.
`ensure_label(target, name)` POSTs `repos/<repo>/labels` (`LABEL_COLOR` `c5def5`); a 201 or any
422 counts as "exists" and is cached per (repo id, name) for the process; a 401 drops the cached
token. `check_access(target)` mints (or reuses) the target's token and raises `GitHubError` on
failure; it is the `filing_check`. The module never logs, and the
HTTP transport is injectable (tests pass a fake). `issue_bot/issues.py` builds the issue:
`issue_title` (cut to 256 characters with `…`), `issue_body` (the only body formatter: an
author line ``` Reported by `<author>` in Discord: <summary message url> ```, `---`, then one
`### <label>` section per non-blank answer, or `_No description given._`, with every `@` defanged
by a zero-width space in labels and answers; it calls `render_body(author_name, link, answers)`,
which the preview calls with `PREVIEW_LINK` in place of the URL; the author line joins author
and link with `AUTHOR_LINK_SEPARATOR`), `reports_link(body, link)` (whether the body's first
line, a trailing `\r` stripped, ends with that separator and link), `issue_labels` (the target's
label for the type, then `complexity:<band>`) and `file_candidate(github, candidate, *,
refiling=False)`, which first
calls `find_issue` with `reports_link` on the candidate's summary URL and returns a match (INFO
`found existing issue for <type> message_id=… issue=…`) without creating one; a `GitHubError`
there is a WARNING (`could not look up an existing issue for <type> message_id=…: <exc type>
stage=… status=…`) and filing goes on, except on a re-filing (`refiling=True`), which re-raises
it instead of creating (F13 DD-4). It then calls `ensure_label` and, on a `GitHubError` there,
logs a WARNING (`could not create complexity label for <type> message_id=…: <exc type> stage=…
status=…`) and files with the type label only. `place_on_roadmap(github, candidate, issue)` returns `None` for a route with no
project, else awaits `add_to_project` and, when `candidate.track` is set, `set_track` with the
returned item id, and returns `True` (INFO `added <type> message_id=… to the roadmap issue=…`)
or, on any exception, `False` with a WARNING (`could not add <type> message_id=… to the roadmap
issue=…: <exc type> stage=… status=…`, type only for a non-`GitHubError`, ending with
`track='<option>'` when the candidate carries a pick). issues.py's log lines carry no member or response text. `bot.filing_hook(github)` is the
production `on_candidate` (`filing_hook(github, *, sleep=asyncio.sleep)`): it opens the issue's
thread, files the issue even if no thread opened, and on success logs `filed … issue=<html_url>`,
runs `place_on_roadmap` and then posts `filed_reply(…, roadmap)`; a roadmap failure never undoes
or blocks filing. A transient `GitHubError` (`transient`, rate limits included) logs WARNING
`retrying filing <type> message_id=… after <exc type> stage=… status=…` and, after
`FILING_RETRY_DELAY` (2 s), re-runs `file_candidate` once as a re-filing (`FILING_ATTEMPTS` 2).
A final `GitHubError` logs type, stage and status and posts the fixed
`threads.FILING_ERROR_REPLY` ("Press **Retry** to try again; if the button no longer works, check
the repo before running the command again.") with a `RetryView`: an in-memory view
(`RETRY_TIMEOUT` one day, no `custom_id`, dead after a restart) with one **Retry** button that any
member may press once. The press sets `pressed` and `stop()`s before any `await`, acks with
`edit_message(content=RETRYING_REPLY, view=None)` ("Retrying…") and re-runs filing as a
re-filing; a failed re-filing posts a new error with a new view. A press dispatched while one runs
gets the private `RETRY_ALREADY_REPLY`; a press after `stop()` gets no reply. `on_timeout` removes
the button from the stored message. A roadmap failure gets no button. Every outcome post goes
through `bot._post_outcome(message, thread, text, what, *, view=None, sleep=…)`: in the thread,
or as a reply to the summary message when no thread opened, always with
`AllowedMentions.none()` and `suppress_embeds=True`; it retries `discord.DiscordServerError`,
`aiohttp.ClientError` and `TimeoutError` up to `POST_ATTEMPTS` (3) with `POST_BACKOFF` (1 s)
doubling, returns the sent message (or `None`), and logs a final failure as `could not send
<issue link|filing error> …` by type, status, code and ids. Any other exception reaches
`PreviewView.on_error`. `issue_bot/__main__.py` builds the client, wires `filing_hook` and
`filing_check=github.check_access`, `project_check=github.project_fields`,
`track_lookup=github.track_options` and `report_search=github.open_issues`, and
runs at INFO with `log_handler=None` (discord loggers never at DEBUG).

**Tests & CI.** `.venv/bin/pytest` from the repo root (`pyproject.toml`): 657 tests across
`tests/test_{handler,config,bot,intake,threads,github,issues,complexity,smoke,help,hints}.py`
(`test_complexity.py` also pins `docs/COMPLEXITY.md`'s thresholds and starting bands, and
`test_help.py` checks the controls `/help` names against the real `PreviewView` and `RetryView`),
with Discord interactions and the GitHub transport fully mocked (`make_interaction`, `make_candidate`,
`make_message` fixtures, plus `routes_file`, `route`, `two_route_config` and `write_routes` with
`ONE_ROUTE_TOML`/`TWO_ROUTE_TOML`, both with question sets and no project, and the `PROJECT`
constant with `project_route`/`project_config` fixtures, in `tests/conftest.py`; `fake_github`
has `find_issue` (returning `None`), `create_issue`, `ensure_label`, `add_to_project` and `set_track`). Button tests
call a view's button `.callback(...)` directly; select tests set `Select._values` (discord.py
2.7.1) before awaiting its callback; `make_interaction` carries `data={}`,
`permissions` with Read Message History, `response.edit_message` and `edit_original_response`. No CI workflow.

**Deployment.** `Dockerfile` (`python:3.12.11-slim`, non-root uid 10001, `STOPSIGNAL SIGINT`,
`python -m issue_bot`), built and run as image `discord-github-issue-bot` (README). The env comes from `.env` (gitignored; `example.env` is the template).
The App private key is mounted read-only at `GITHUB_APP_PRIVATE_KEY_PATH`
(`/run/secrets/github-app-key.pem` in the container) and the route file at `ROUTES_PATH`
(`/run/config/routes.toml`), read once at startup (restart after an edit). README § Run several
instances documents several containers from one image on one bot token, each with its own route
file and `UNROUTED_COMMANDS=ignore`. README's *Upgrading from single-target config* maps the
old `.env` target keys to route fields, and *Upgrading to per-type questions* says existing route
files must add `questions` tables (or the bot exits 2), and *Adding a roadmap Project* gives the
order (grant the App's Organization permission **Projects: Read and write** first, then add the
table) and the revert. The `4irl-issue-bot` App has that permission (F6, 2026-10-29). The owner's live smoke-test runbook is
`docs/SMOKE-TEST.md` (it uses a separate test server, never the live one). The owner's smoke
run of F10 passed before PR #13 merged (2026-10-21). The owner confirmed F7 works on its branch
before PR #15 merged (2026-10-21), F8 before PR #17 merged (2026-10-25), F3 before PR #19
merged (2026-10-26), F4 before PR #21 merged (2026-10-28), F6 before PR #24 merged
(2026-10-29), F17 before PR #26 merged (2026-10-29; mocked tests only, no live Track check,
by the owner's choice) and F13 before PR #31 merged (2026-11-17). Before PR #9 merged, the owner's
run filed issues #1 and #2 in a private scratch repo, torn down on 2026-10-18 (recorded in PR
#9's description).
Not deployed anywhere yet; the target host is `c4i`, the Pi 4 (ROADMAP Phase 4).

### Standing invariants (must not regress)

<!-- Number once, never renumber; strike through a retired one and say where it went. -->

1. No target identifier is a code default:
   `grep -rnE '1137236302358659185|969373970|chores4irl|c4i-github-issues' --include='*.py' issue_bot`
   prints nothing (F1).
2. Logs and `repr`s never carry member message text or names; modal text and interaction
   payloads are member text too. Logs carry the type, ids (guild, channel, message, thread,
   interaction) and message URL only. A caught Discord API error is logged by exception type,
   HTTP status and Discord error code, never its text (F2, PR #7). `on_error` logs the exception
   type and event name only; the command, modal, preview-view and Retry-view error handlers log type,
   command, modal or view name, interaction id, status and code, never `exc_info` or an
   interaction's repr (F10, PR #13; preview view F3, PR #19; Retry view F13, PR #31; CLAUDE.md rule). A GitHub API error is logged by exception type, request stage and
   HTTP status, never its response text; tokens, JWTs and the App private key are never logged
   (F5, PR #9). The filed issue's URL may be logged, and a failed roadmap step's WARNING may
   name the reporter's Track pick as `track='<option>'` (a Project option name, not member text;
   F17, PR #26; CLAUDE.md rule).
3. Every config key, in the environment and the route file, is required and validated at startup, except the optional `[routes.<name>.project]` table, whose `number`, `status_field`, `status` and `effort_field` are then required (F6) and whose `track_field` and `track_default` stay optional (F17, PR #26); a bad config exits with code 2 before connecting (F1; route file F8, PR #17).

### Assumptions to revisit at planning time

1. ~~`!bug` → `bug`, `!feature` → `enhancement`~~ verified by F5 (PR #9); now in Baseline.
2. ~~The roadmap is the existing org Project #2 "chores4irl fold"~~ verified by F6 (PR #24):
   linked to `4IRL/chores4irl`, `Status` has `Todo`, `In Progress`, `Done`, `Effort` has `S`,
   `M`, `L`, `XL`; now in Baseline (`example.routes.toml`'s `[routes.c4i.project]`). The bot
   still leaves `ID`, `Order`, `Lane`, `Start date`, `Target date` and `Days` blank.
3. ~~Project #2 has a `Track` single-select~~ verified by F17 (PR #26): six options `A · Bugs`,
   `B · Form & feedback`, `S · Status & sort`, `C · List UX`, `D · Sync & recovery`, `E · Ops`;
   now in Baseline (`example.routes.toml`'s `track_field` and `bug` default).

---

## Per-feature session contract

Run `/run-feature <F-ID>`; it owns the contract (cold survey → plan → review → implement
→ commit → verify → PR → fold-back). With `Merge strategy` `n/a`, run the same skills by
hand: `/plan-creator`, `/plan-reviewer`, `/run-plan`, `/git-commit`, then verify.
Parallel features: `/worktree <F-ID>...`.

---

# COMPLETED-FEATURE CONTRACTS STILL IN FORCE

> Only a merged feature's contract that a **remaining** feature builds on, edits or must
> remove.

## F1 — Channel listener and tag parsing · merged (#2)

*Kept because F19 files into the picked repo through it.*
- `IssueBot(config, on_candidate=...)`: the `on_candidate(message, candidate)` hook is the
  single seam for candidates; F5's `filing_hook`, with F7's link post, plugs in there.
  Don't add a second candidate dispatch path. F3's File button feeds it (`_post_and_file`) with
  the bot's summary message as `message`.
- `IssueCandidate` carries the `TargetConfig` (route) it came from. Filing reads the repo, repo
  id and labels from `candidate.target`, never from a constant.

## F5 — File the issue in 4IRL/chores4irl · merged (#9)

*Kept because F18 replaces its single-installation auth.*
- `issue_bot/issues.py` is the only place an issue body and its labels are formatted
  (`render_body`, which `issue_body` and the preview share; `issue_labels`); later features
  extend it rather than formatting a second body.
- `GitHubClient.create_issue` returns `FiledIssue(number, html_url, node_id)`; the posted link is that
  `html_url`, never a URL built from config. Failures surface only as
  `GitHubError(stage, status)`, which callers log by type, stage and status. Inside
  `file_candidate`, F12's `find_issue` lookup runs first, then F4's `ensure_label` before `create_issue`; its `GitHubError` is caught
  there (a WARNING, then filing with the type label only) and never reaches `filing_hook`.
- `filing_hook(github)` is the one production `on_candidate`: it opens the thread first and
  files even when no thread opened. It runs only after the preview's File press; F6's roadmap
  placement (`place_on_roadmap`) runs after filing, inside this hook, and F13's re-filing and
  Retry button re-enter it.
- Auth is one GitHub App installation (instance-wide `GITHUB_APP_*` config); each token is
  scoped to one route's repo id with `issues: write` (plus F6's `organization_projects: write`
  on a Project route) and cached per `(repo id, has project)`. Every route's repo joins that one
  installation (which is why each must be in `GITHUB_ORG`).

## F4 — Complexity triage (S/M/L/XL) · merged (#21)

*Kept because F16 must move its per-type `STARTING_BAND` into the route file.*
- `issue_bot.complexity.Complexity` (`S`, `M`, `L`, `XL`) is the one home of the band names.
  F6 sets the Project's `Effort` single-select to the option named `str(band)`, never a second list.
- The band to file is `IssueCandidate.complexity` (the reporter's override if they pressed one,
  else the rules' rating); F6 reads it inside `filing_hook`, never re-rates.
- The label is `complexity_label(band)` (`complexity:<band>`), created on demand by
  `GitHubClient.ensure_label`; a failed label create is non-fatal.
- The thread's link message shows the band and F6's roadmap line
  (`filed_reply(issue, title, complexity, roadmap)`), posted via `_post_outcome`.

## F8 — Multi-target routes and multi-instance deployment · merged (#17)

*Kept because F16 adds route keys, F11 must keep commands route-agnostic, and F19
retires its channel-keyed lookup and shared-token multi-instance mode.*
- A route is a `TargetConfig` whose first field is `name`, its `[routes.<name>]` table name.
  Per-route settings are keys under `[routes.<name>]`, added by extending `ROUTE_KEYS` and
  `load_routes` (as F3's `questions` and F6's `project` did), never a second config file or
  per-route env keys. Every `ROUTE_KEYS` key is required except F6's optional `project` table
  (`_route_project` returns `None` when absent; F17's `track_field`/`track_default` sit inside it); `test_example_routes_shape` checks each example
  route for exactly `ROUTE_KEYS` (the example's one route has a `project` table), so another
  optional key changes both.
- `Config.routes` (channel id → route, read-only, file order) is the only route lookup, and
  `intake_command(issue_type, routes, unrouted, on_candidate, filing_check=None)` is the
  registration seam: the route is looked up by `interaction.channel_id` at call time, and
  outside the routes the command refuses or, with `UnroutedCommands.IGNORE`, returns without
  responding (in shared-token mode every container receives every command, so a reply would
  race the right container).
- Command payloads stay route-agnostic: every container on one token syncs the same guild
  command set, and the last sync wins. Commands sync only with `guild=`.

## F6 — Add the issue to the roadmap Project · merged (#24)

*Kept because F16 adds route keys beside its `project` table, and F18's token minting must keep
its `organization_projects` scope rule.*
- A route's Project is its optional `[routes.<name>.project]` table → `TargetConfig.project`
  (`ProjectConfig(number, status_field, status, effort_field, track_field=None,
  track_defaults=())`): names, never ids; the owner is
  the route repo's owner. Ids are looked up by `GitHubClient.project_fields(target)` →
  `ProjectFields` and cached per `(owner, ProjectConfig)`, so **`ProjectConfig` must stay
  hashable** (F17's `track_defaults` is a tuple of `(IssueType, str)` pairs; never a dict).
- `GitHubClient.add_to_project(target, issue, band)` adds the item and sets Status and Effort,
  and returns the item id, which F17's `set_track` uses; a `project-item`/`project-field` failure
  (or `set_track`'s `project-track`) drops the route's cached ids before re-raising.
- The failed-write policy: `issues.place_on_roadmap` runs after the `filed …` log inside
  `filing_hook`, catches every exception (WARNING with type, stage and status, or type only,
  plus `track='<option>'` when the reporter picked a Track)
  and returns `False`, so a Project failure never undoes or blocks filing; the link message then
  ends with `ROADMAP_FAILED_NOTE`. A route without a Project gets no roadmap line and its token
  never asks for `organization_projects`.
- Startup: `IssueBot(project_check=…)` checks each Project route once after its access check
  and never stops the bot.

## F17 — Track dropdown in the private preview · merged (#26)

*Kept because F16 reshapes the `IssueType` its per-type defaults key on, and F19 must look
Track options up for the repo picked in the modal.*
- The Track row is a `discord.ui.Select` on `PreviewView` row 2, present only when the route's
  project names a `track_field` and the lookup returned options; its pick is `Draft.track`,
  carried across Edit like the band override and into `IssueCandidate.track`. A new preview
  element takes rows 3–4, never row 2.
- Options come only from the Project (`GitHubClient.track_options`, from the cached
  `project_fields`), never a hardcoded list; an Edit reuses them without re-querying.
- The write is `GitHubClient.set_track` after `add_to_project`, inside `place_on_roadmap`'s
  never-raise policy (stage `project-track`); a re-filing re-runs it on the reused issue, which
  `addProjectV2ItemById` returns as the existing item, so Track is never set on two items.
- Per-type defaults are `ProjectConfig.track_defaults`, `(IssueType, str)` pairs; F16 must keep
  them keyed by whatever replaces `IssueType`.

## F12 — Never file a report twice · merged (#28)

*Kept because F19's modal repo pick must keep one `Report` per intake session.*
- Two layers, no persisted state. In-process: one `Report` per intake session (a fresh submit
  plus every preview its Edits open); `PreviewView.file_button` checks and sets `report.filed`
  with no `await` between, so one File per session; a second File or a later Edit submit gets
  `ALREADY_FILED_REPLY`. On GitHub: `file_candidate` calls `GitHubClient.find_issue` with
  `reports_link` on the summary message URL (one summary per File press) and returns a match
  instead of creating; a re-filing re-runs `place_on_roadmap` on the reused issue.
- The lookup is check-then-create, not atomic: it dedups a retry that starts after the earlier
  attempt finished, never two overlapping filings of one candidate. F13 keeps the retries of
  one report sequential (its re-run finishes before the Retry button is posted, and each button
  files once) and re-files only through `file_candidate`.
- A failed lookup is a WARNING and filing proceeds on a first attempt (DD-3); a re-filing fails
  closed (F13 DD-4). The lookup trusts the author line alone (F12 pass2-DD-1, kept by F13 DD-5) and
  sees only the 100 newest issues and PRs.
- Any new GitHub read goes through `_request` (REST with `method="GET"`) or `_graphql` under its
  own stage; `GitHubError` stays
  the only failure surface.

## F13 — Retry and rate limits · merged (#31)

*Kept because F18's per-installation token minting runs through `_request`.*
- Every GitHub request goes through `GitHubClient._request` (Baseline *GitHub filing*): rate
  limits are honored for every request, transport errors and 5xx are retried only when
  `idempotent`; a new non-idempotent write passes `idempotent=False`. A new read or search adds
  its own stage and needs no retry code of its own. `GitHubError(stage, status, rate_limited=…)`
  stays the only failure surface, and `github.py` never logs.
- Waits use the client's injected `sleep`; tests pass a recording mock and never sleep for real.
- `filing_hook` re-runs filing once on a transient error, then posts `FILING_ERROR_REPLY` with an
  in-memory `RetryView` through `_post_outcome` (the one outcome send path, which now retries
  escaped Discord failures, takes `view=` and returns the sent message). Re-filings pass
  `refiling=True` and fail closed on a lookup error.

## F14 — Help command · merged (#33)

*Kept because F16 changes the command list `/help` prints, and F19 retires the channel routing its
opening line describes.*
- `/help` lists whatever report commands `IssueBot` passes to `help_command`, by their own name and
  description; it has no list of its own. F16 must refuse a type named `help`, keep the reply under
  Discord's 2000 characters with its largest allowed type set (extend
  `test_help_fits_discord_limits`; about 600 are free with 10 channels named) and, if types become
  per-route, pass the route's own list.
- Its payload is the same for every route file (F8's contract), and it follows
  `UNROUTED_COMMANDS`: silent with `ignore`, since another container may own the channel.
- Outside the routes it names only intake channels the asker can see and never hints at others.
  Once every channel takes reports (F19), the `HELP_HERE` / `HELP_ELSEWHERE` / `HELP_NO_CHANNEL`
  lines and the `routes` and `unrouted` arguments go.
- A change to a preview or Retry button or field name must keep the help text true;
  `tests/test_help.py` fails when the preview and Retry buttons and the ones it names differ, but it
  can't see a new field that isn't a button.

## F15 — Duplicate hints in the private preview · merged (#34)

*Kept because F19 breaks its assumption that the route's channel is where the report is posted.*
- A hint may name only an open issue this App filed from a report posted in the channel the member
  is in, and only to a member who can read that channel's history: the rest of a repo may be
  private. Today that channel is `target.channel_id`; once any channel can file into any registered
  repo (F19), filter by the channel the command was run in, never by repo alone.
- Show and match only the title as filed (`OwnIssue.filed_title`): matching a renamed title would
  let a member guess its new words.
- `PreviewView.earlier_reports` belongs to the repo read at the fresh submit; an Edit that changes
  the repo (F19) must read again or show no hints. An Edit submit isn't deferred today, so a read
  there must fit Discord's 3 s with the other submit-time lookups, or defer first.
- Hints find reports by the author line `render_body` writes, so changing that line's format loses
  every earlier report.

## Deferred follow-ups (confirmed, unscheduled, no F-ID yet)

<!-- Promote an item with `/new-feature`. -->

- **F9 push-review polish.** The unticked minor to-dos in
  `plans/chore/rename-repo/reviews/push-review-chore-rename-repo.md`, Review 1: restore
  `.claude/settings.json`'s trailing newline (owner edit), stricter zero-count and `ok`
  wording in the plan's Owner checks and a ROADMAP Sequencing reflow (the CLAUDE.md intro
  item was done by F10, PR #13). The "rename F9's title" item was resolved by this
  fold-back. None blocks a remaining feature.
- **F2 push-review polish.** The unticked minor to-dos in
  `plans/feature/issue-thread/reviews/push-review-feature-issue-thread.md`, Review 1: one
  shared API-error log helper with distinct create/fetch/send wording, `format_hint` split
  under 100 columns, a distinct log line when no thread opened, a decision on posting the hint
  into a human-started thread, two test tightenings (101-character name, no false "format
  hint" line after a failed send) and a one-line `candidate_from_message` docstring summary.
  The META-PLAN and PR-description items were resolved by this fold-back and PR #7. None
  blocks a remaining feature. The `format_hint`, hint-posting, human-started-thread, false-hint
  test and `candidate_from_message` items lapsed when F10 removed the tags (PR #13).
- **F2 accepted risk: emoji thread names.** `thread_name` counts Python code points; if a
  `could not open thread … code=50035` ERROR ever appears, count as Discord does.
- **F5 push-review polish.** The unticked minor to-dos in
  `plans/feature/file-issue/reviews/push-review-feature-file-issue.md`, Reviews 1–4: an
  owner decision on replying to unexpected (non-`GitHubError`) filing errors, which a test
  currently pins as reaching `on_error`; title-boundary (256/257) and non-201 2xx tests; a `Literal` stage type and a
  named token-cache entry; whether to keep the redundant `from None` and the `issue_labels`
  wrapper; an empty-author placeholder and a separator assertion in
  `issue_body`'s tests; `example.env`, `FILING_ERROR_REPLY` and `.dockerignore` tidies; and
  `docs/SMOKE-TEST.md` / README runbook tidies (one home for the container-key command, more
  troubleshooting rows). The plan's § Manual checks can be cut to a link to the runbook. None
  blocks a remaining feature. The message-reply fallback with no thread was done by F7
  (PR #15).
- **F7 push-review polish.** The two unticked minor to-dos in
  `plans/feature/post-issue-link/reviews/push-review-feature-post-issue-link.md`, Review 1:
  a `filing_hook` test with a mention/URL title, and a test of the link post on the
  `fetch_thread` (160004) recovery path. Neither blocks a remaining feature.
- **F10 push-review polish.** The unticked minor to-dos in
  `plans/feature/slash-command-intake/reviews/push-review-feature-slash-command-intake.md`,
  Reviews 1–2, include:
  - reuse `discord_error_fields` and collapse the repeated except tails;
  - an on_ready-does-not-sync test;
  - drop the `DD-n` ids from source comments;
  - shorten over-long docstrings and constants;
  - README notes on the Message Content intent and on a slow-GitHub refusal;
  - a private reply from `IntakeTree.on_error`;
  - shield the pre-modal token mint, and give the startup check its own timeout;
  - briefly cache a failed access check;
  - a few test tightenings.

  None blocks a remaining feature.
- **F8 push-review polish.** The unticked minor to-dos in
  `plans/feature/multi-target/reviews/push-review-feature-multi-target.md`, Review 1: drop
  `load_routes`' redundant `seen` map; log the unrouted refuse/ignore line once; name the route in
  the startup access-check log lines; decide whether to split the route-file error into
  "cannot be read" and "is not valid TOML"; and decide whether `Config.__post_init__` checks that
  routes is non-empty and keyed by each route's `channel_id`. None blocks a remaining feature.
- **F3 push-review polish.** The unticked minor to-dos in
  `plans/feature/clarifying-questions/reviews/push-review-feature-clarifying-questions.md`,
  Review 1, include:
  - a `PreviewView.close()` method so `IntakeModal` stops touching `_closed`;
  - splitting `on_submit` into fresh and edit helpers, and one shared "could not send" log helper;
  - a private reply when the first preview send fails, and logging `previewed` only after it lands;
  - answering (or logging) a click on a closed preview;
  - a test that the superseded preview's File does nothing after an Edit submit;
  - deciding where `Question`'s invariants live (loader only, or `__post_init__` too);
  - two small tidies (a single-letter test variable, a precomputed style set).

  None blocks a remaining feature.
- **F3 accepted limits.** Recorded in README *Known limits*: a bot restart leaves an open
  preview's buttons dead (run the command again). (The two-client File-while-Edit duplicate was
  closed by F12, PR #28.) Question labels with control characters are rejected by Discord at modal send, not at startup;
  label uniqueness is case-sensitive (dd-261026-042, -043, -045).
- **F4 push-review polish.** The unticked minor to-dos in
  `plans/feature/complexity-triage/reviews/push-review-feature-complexity-triage.md`, Review 1:
  - name the labels in `file_candidate` instead of indexing `labels[1]` / `labels[:1]`;
  - an end-to-end override → Edit → File test;
  - parametrize the `ensure_label` raise test over 403/404/500;
  - explain or drop `docs/COMPLEXITY.md`'s Points column;
  - a test that `STARTING_BAND` covers every `IssueType`;
  - optional tidies: an explicit step count in `rate()`, loop-built band buttons, a `Draft`
    `__post_init__` check that `overridden or complexity == suggested`.

  None blocks a remaining feature.
- **F4 accepted limits.** Every 422 from the label endpoint counts as "already exists", and
  created labels stay cached until a restart (a label deleted on GitHub is re-created only then).
  A band press racing File, or the old preview's Edit submit, can briefly re-show dead buttons
  (code comments in `PreviewView._choose`; dd-261027-050, -051, -055, -058).
- **F6 push-review polish.** The unticked minor to-dos in
  `plans/feature/roadmap-project/reviews/push-review-feature-roadmap-project.md`, Review 1:
  - assert the posted reply ends with `ROADMAP_ADDED_NOTE` in the filing_hook Project-route
    success test;
  - replace `_project_key`'s bare `assert` with a `ValueError`;
  - rename `_route_project`'s `where_p`;
  - optional: a fixed reason token (`status-field`, `effort-band`, …) on a lookup mismatch in the
    startup log; non-`GitHubError` roadmap failures at ERROR; collapse `_check_project`'s two
    excepts; move `ProjectCheck` beside `FilingCheck`; `effort_option_ids` keyed by `Complexity`;
    log the item id on a `project-field` failure.

  The ProjectConfig-hashability item is in F6's kept contract; Review 2's "use the returned item
  id" was done by F17 (PR #26). None blocks a remaining feature.
- **F6 accepted limits.** Project field and option ids are cached per process: a field or
  option deleted and re-created on GitHub is picked up after the next failed write (the cache is
  dropped) or a restart. Two first filings at once each run the lookup once (harmless). The
  Projects permission covers every Project in the org; staying off other Projects is procedure
  (README § GitHub App setup).
- **F17 push-review polish.** The unticked minor to-dos in
  `plans/feature/preview-track/reviews/push-review-feature-preview-track.md`, Reviews 1–2:
  - tests: `set_track` when the Project lookup itself fails, a `track_field`-only load, an Edit of
    a row-less (failed-lookup) preview;
  - one `PreviewView` helper for the three `preview_embed(..., track_row=…)` calls;
  - decide `_track_choices`' timeout branch and broad-except log level; ignore an out-of-range
    pick in `_pick_track`; document `stage=project-track status=200`; optionally pair
    `ProjectFields`' Track members in `__post_init__`;
  - `_track_note` quotes with `!r` (an apostrophe in an option name renders `track="…"`):
    document or format explicitly; trim its comment.

  None blocks a remaining feature.
- **F17 accepted limits.** No live Track smoke check (owner's choice): the dropdown, its Discord
  payload and the Track write are covered by mocked tests only, and the first live use is the
  deployed `c4i` route after its route file gains `track_field`. Track options are cached per
  process (a renamed option shows after a restart or a failed roadmap write). A configured
  default that isn't an option pre-selects nothing, with no log (dd-261029-026).
- **F12 push-review polish.** The unticked minor to-dos in
  `plans/feature/idempotent-filing/reviews/push-review-feature-idempotent-filing.md`, Review 1:
  - a test that two fresh reports each file (distinct `Report` objects, hook awaited twice);
  - a hook-level `filing_hook` test of a failed lookup followed by a normal create and reply;
  - set `_closed`/`stop()` once in `file_button` before branching on `report.filed`;
  - optionally a `Report.mark_filed()` method.

  None blocks a remaining feature.
- **F12 accepted limits.** Recorded in the plan's *Design decisions* and README *Known limits*:
  a File press ends the session even when its summary post or filing then fails (run the
  command again; pass1-DD-3); after filing, a stale sibling preview's band and Track presses still
  run (pass1-DD-4); reusing an issue rewrites its Status, Effort and Track, overwriting a hand
  change made in between; the lookup sees only the 100 newest issues and PRs and trusts the
  author line alone (pass2-DD-1); two concurrent Edits leave the older replacement preview
  running (pass2-DD-2, pre-existing). No live run of the two-client refusal yet: it is
  `docs/SMOKE-TEST.md` §2 step 7.
- **F13 push-review polish.** The unticked minor to-dos in
  `plans/feature/retry-rate-limits/reviews/push-review-feature-retry-rate-limits.md`, Review 1:
  - re-wrap `filing_hook`'s docstring; rename single-letter comprehension names (`k`/`v` in
    `aiohttp_transport`, `c` in a `test_github.py` test); a one-line `aiohttp_transport` summary;
  - collapse `RetryView.on_timeout`'s two excepts via `discord_error_fields`;
  - log `rate_limited=` on the `retrying filing` WARNING and `could not file` ERROR;
  - tests: a parametrized `GitHubError.transient`, `_post_outcome`'s backoff schedule and
    `aiohttp.ClientError` branch, a rate-limited 403 on `create_issue`;
  - optional: a `_requested_wait` helper in `_retry_wait`; drop `_post_outcome`'s trailing
    `AssertionError`.

  None blocks a remaining feature.
- **F13 accepted limits.** Recorded in the plan's *Design decisions* and README *Known limits*:
  the Retry button is in memory (dead after a restart or after a day; run the command again after
  checking the repo); a press whose acknowledgement fails does not re-file (dd-261117-074), and a
  press after `stop()` gets no reply (F13 pass2-DD-1); a timed-out create that lands after the
  re-filing's lookup (or beyond the 100 newest) can still duplicate; a re-sent Discord post that
  had landed duplicates the outcome post; a Discord transport error from `open_thread` or the
  summary post still aborts filing before any retry (F13 pass2-DD-4); worst-case retries can outlive
  the File press's 15-minute followup token (only `SUBMITTED_REPLY` is lost, F13 pass1-DD-4); during
  an outage the startup checks retry before giving up. No live Retry smoke check yet.
- **F14 live check.** `/help` has had no live run recorded: it is `docs/SMOKE-TEST.md` §2 step 8
  (the channel link, and a second account that can't see the intake channel), plus reading the reply
  on a phone (PR #33).
- **F14 accepted limits.** `/help` doesn't link `docs/COMPLEXITY.md`, which its intake asked for: the link
  would show the bot's own repo to every member and may not open for them, so one line explains the
  bands (plan DD-4). Only its command names, control names, bands and time limit are checked against
  the code; its other sentences can go out of date. An older image that shares the token and starts
  last removes `/help` until a newer one restarts.
- **F15 live check.** Duplicate hints have had no live run recorded: it is `docs/SMOKE-TEST.md` §2
  step 9. Unproven until then: that GitHub's `viewerDidAuthor` is true for issues the App filed (if
  the log's "by this bot" count stays 0, no hint ever shows) and that the read finishes in 2 s.
- **F15 accepted limits.** Recorded in the plan and README *Duplicate hints*: only the 100 newest
  open issues are read; the match rule knows English only, misses duplicates told in other words and
  flags some look-alikes; a report whose Discord post was deleted still shows, with a dead link,
  until its issue is closed.
- **Drop the pre-rename `allowWrite` path.** `.claude/settings.json` still lists
  `/home/rmila/Code/c4i-issue-bot`; removing it is an optional owner edit in its own small
  PR (agents can't write that file).

---

# REMAINING FEATURES

## F11 — Deploy on `c4i` · Phase 4 · Effort M · (added 2026-10-28)

**Goal.** The bot runs unattended on `c4i`, the Pi 4 (arm64), as a container with automatic
restart, a memory limit, a health check and readable logs, deployed by one documented command
over `ssh c4i`, with a verified way to clear the commands for a rollback. Feature-list line
F11.

**Rank rationale.** Phase 4's deploy work; its live run waits on homelab. Its repo-side work can
be planned earlier (ROADMAP *Sequencing rationale*).

**Dependencies.** homelab#P3 (c4i Docker stage). This repo owns the image, its config and the
deploy command. The host side (Docker, the memory ceiling, root-only token and key files) is
homelab's Phase 3 (`homelab/plans/HOST-ROLES.md`).

**Sizing.** unscored (intake estimate M); split check pending.

**Assumed starting state** = **Baseline**. Verify:
- homelab's `c4i` Docker stage exists, and where it puts the token and key files.
- The `Dockerfile`'s base image has an arm64 build.

**Expected end state** (repo-checkable):
- An arm64 image (built on `c4i` or cross-built), a compose file (or documented `docker run`)
  with `restart: unless-stopped`, a memory limit, a health check and log rotation, and one
  documented deploy command over `ssh c4i`.
- A `--clear-commands` one-shot (an empty guild sync) for a rollback or retirement, folded in
  from Deferred follow-ups. Until it is verified, removing the app from the server is the
  documented path; the Server Settings → Integrations path didn't list the bot in the owner's
  test (2026-10-21). README *Known limits* is updated.
- All suites green; Standing invariants untouched.

**Test-suite deltas.** `--clear-commands` syncs an empty command set to the configured guild
only (mocked tree); the health signal's logic.

**Open risks / decisions.** (a) The bot has no HTTP port, so the health check needs a signal,
e.g. a heartbeat file touched while the Gateway is connected. (b) Build on the Pi or cross-build
with `buildx`. (c) The live deploy is a live side effect: it needs the owner's go-ahead
(CLAUDE.md). Phase 4's exit (two weeks of real use) is an owner gate after this ships.

**Session.** `/run-feature F11` on branch `feature/deploy-c4i`; plan at
`plans/feature/deploy-c4i/deploy-c4i.md`.

---

## F16 — Issue types from the route file · Phase 4 · Effort L · (added 2026-10-28)

**Goal.** Issue types (command name, label, questions, starting band) are declared in the route
file, so adding a type is a config change, not code. Feature-list line F16.

**Rank rationale.** Largest Phase 4 item; last because it reshapes `IssueType`, which every
other feature touches.

**Dependencies.** soft: F6, F17; couples: F4, F8, F14. F6 and F17 add route keys first, so the
schema changes once more, not three times concurrently. F4's `STARTING_BAND` is per type, and
F8's commands must stay route-agnostic. F14's `/help` prints the types F16 declares (F14's kept
contract).

**Sizing.** unscored (intake estimate L); split check pending.

**Assumed starting state** = **Baseline**. Verify:
- Every use of `IssueType` (commands, labels, questions, `STARTING_BAND`, F17's per-type Track
  default).

**Expected end state** (repo-checkable):
- The type set is read from the route file and validated at startup (Standing invariant 3); the
  hard-coded `IssueType` members become data. Existing route files with `bug` and `feature`
  keep working or get a documented upgrade (README *Upgrading* section).
- Synced commands stay identical across every container on one token (F8's kept contract), so
  the type set is instance-wide, or every route must declare the same set.
- All suites green; Standing invariants untouched.

**Test-suite deltas.** Config tests for type declarations; intake tests over a third,
config-declared type.

**Open risks / decisions.** (a) Instance-wide vs per-route types, given one guild command set
per token. (b) Whether `docs/COMPLEXITY.md`'s starting bands become per-route data too (its
drift test pins them today).

**Session.** `/run-feature F16` on branch `feature/route-issue-types`; plan at
`plans/feature/route-issue-types/route-issue-types.md`.

---

## F18 — Repo registry and `/register` · Phase 5 · Effort XL · (added 2026-11-17)

**Goal.** Any guild member runs `/register`, enters a GitHub repo link in a modal, and the bot
links that repo to the server: it says so privately if the repo is already linked; otherwise it
records the repo, looks up the GitHub App's installation for it and, when the App is not
installed there, replies with the App's install link so the member can install it on GitHub
and register again. Feature-list line F18.

**Rank rationale.** First of Phase 5 (self-service registration), queued after Phase 4's
hardening by the owner's choice (2026-11-17). F19's any-channel intake needs its registry.

**Dependencies.** couples: F11, F16. F11's deploy must mount a writable state volume for the
registry. F16 reshapes the route file, which F18 makes optional per-repo settings.

**Sizing.** unscored (intake estimate XL); split check pending.

**Assumed starting state** = **Baseline**. Verify:
- `GitHubClient(app_id, installation_id, private_key)` mints every token from the one
  `GITHUB_APP_INSTALLATION_ID`; `load_routes` requires each route's owner to equal `GITHUB_ORG`.
- The bot keeps no state on disk today.

**Expected end state** (repo-checkable):
- Decided at intake (dd-261117-009, -010, -011): `GITHUB_APP_ID` and the private key path stay
  in the environment (they identify the App). `GITHUB_APP_INSTALLATION_ID` and `GITHUB_ORG` leave
  it: the installation id is looked up per repo (`GET /repos/{owner}/{repo}/installation` with the
  App JWT) and stored in a bot-written registry (e.g. SQLite) on a mounted, writable volume
  whose path is config. Any owner (user or org) that installed the App is accepted; the ROADMAP's
  Out of scope was amended to match. Any member may run `/register`, and a member may file into
  a registered repo they cannot access on GitHub themselves (accepted).
- `/register` opens a modal with one repo-link field; the link is parsed and normalized to
  `owner/name` (bad links get a private error). The reply is private and is one of: already
  linked; registered and the App is installed; registered and the App is not installed (with the
  App's public install URL, re-checked on the next `/register` of that repo or at filing).
- `GitHubClient` mints installation tokens per installation id taken from the registry entry,
  still scoped to the one repo id (plus `organization_projects` on a Project repo).
- The route file becomes optional per-repo settings (questions, labels, Project) keyed by repo;
  a registered repo with no entry uses documented default questions and labels. README gets an
  *Upgrading* section for existing `.env` and route files.
- Logs carry the repo id and installation id, never the member's link text beyond the
  normalized `owner/name` (Standing invariant 2 decision at planning).
- All suites green; Standing invariants untouched, except invariant 3, which planning amends
  for the keys that leave the environment.

**Test-suite deltas.** Link parsing; already-linked, installed and not-installed replies against
the fake transport; registry persistence across a restart (temp file); per-installation token
minting.

**Open risks / decisions.** (a) Registry format and location (SQLite vs JSON) and its backup
(homelab backs nothing up today). (b) Whether to also offer unregistering, and who may.
(c) Install-URL form (`https://github.com/apps/<slug>/installations/new`), so the App slug may
become config. (d) Whether an owner's repo name is logged (owner/name is not member text, but it
came from a member). (e) Least privilege: any member can link any repo where the App is
installed; the App installation's repo selection is the real boundary.

**Session.** `/run-feature F18` on branch `feature/repo-registry`; plan at
`plans/feature/repo-registry/repo-registry.md`.

---

## F19 — Any-channel intake with a repo dropdown · Phase 5 · Effort L · (added 2026-11-17)

**Goal.** `/bug` and `/feature` work in any channel of the guild; the modal has a dropdown of the
registered repos and files into the one picked. One bot instance serves the whole guild.
Feature-list line F19.

**Rank rationale.** Completes Phase 5; needs F18's registry for the dropdown's options.

**Dependencies.** F18; couples: F14, F15, F16. F15's hints assume the route's channel (F15's kept
contract). F14's `/help` (PR #33) says which channels take reports and stays silent in shared-token
mode, and F16's type set plans around that mode; F19 drops both constraints.

**Sizing.** unscored (intake estimate L); split check pending.

**Assumed starting state** = **Baseline** plus F18.

**Expected end state** (repo-checkable):
- Decided at intake (dd-261117-012): the commands work in every channel. The modal shows a
  required registered-repo select (`ui.Label`-wrapped, at most 25 options); a channel that still
  has a route entry pre-selects its repo. `UNROUTED_COMMANDS` and the shared-token
  multi-instance mode are retired (README *Run several instances* replaced by an *Upgrading*
  note). F8's channel-keyed `Config.routes` lookup gives way to the registry.
- The pre-modal `filing_check` moves after the repo is picked (submit), since the repo is unknown
  until then; the private preview shows the picked repo, and F17's Track options are looked up
  for that repo.
- The summary message and thread open in the invoking channel; README lists the channel
  permissions the bot needs guild-wide.
- With no registered repo, the command replies privately pointing at `/register`.
- `/help` answers the same way in every channel (F14's kept contract).
- Duplicate hints name only reports posted in the channel the command was run in (F15's kept
  contract).
- ROADMAP capabilities 1 and 6 are reworded for any-channel intake at the F19 session.
- All suites green; Standing invariants untouched.

**Test-suite deltas.** Dropdown options from the registry, pre-selection from a channel route,
no-repo reply, filing into the picked repo, a modal submit for a repo whose App was uninstalled.

**Open risks / decisions.** (a) More than 25 registered repos (Discord's select limit).
(b) Channels where the bot cannot post a summary or open a thread (permission errors at
submit). (c) Edit keeps or re-asks the repo pick, and an Edit that changes the repo invalidates
the Track pick.

**Session.** `/run-feature F19` on branch `feature/any-channel-intake`; plan at
`plans/feature/any-channel-intake/any-channel-intake.md`.

---

## Dependencies & couplings (remaining work)

```
Phase 1:    done       (F1 #2; F9 rename #5; F2 threads #7; F5 filing #9; F10 intake #13; F7 link #15)
Phase 1.5:  done       (F8 routes #17)
Phase 2:    done       (F3 questions + preview #19)
Phase 3:    done       (F4 rating #21; F6 roadmap #24; F17 Track #26)
Phase 4:    filing track:   done   (F12 dedup #28; F13 retry #31)
            deploy track:   homelab#P3 (c4i Docker stage) ──► ★ F11
            QoL track:      (F14 help #33; F15 hints #34)   F16   (⇄ F14; soft after F6, F17)
Phase 5:    registry track: F18 ──► F19   (F18 ⇄ F11, F16; F19 ⇄ F14, F15, F16)
```

- **Hard chains:** F18 → F19; homelab#P3 → F11 (external). F1–F10, F12–F15 and F17 have
  shipped; refs to them stay valid, so F16 has no unmet hard prerequisite.
- **Soft preferences:** F6 and F17 (both shipped) before F16, so the type schema covers the
  route keys once.
- **Couplings to honor:** F16 puts per-route settings under `[routes.<name>]` beside F6's
  `project` table (F8's and F6's kept contracts). F14 ↔ F16: `/help` lists the types F16 makes
  configurable (F14's kept contract). F11 and F16 keep the synced command set route-agnostic.
  F18 ↔ F11: the deploy mounts a writable registry volume.
  F18 ↔ F16: both reshape the route file; whichever lands second rebases its schema. F19 ↔ F14:
  F19 rewrites `/help`'s channel lines. F19 ↔ F15: F19 re-scopes duplicate hints to the channel the
  command was run in (F15's kept contract). F19 ↔ F16: F19 retires shared-token mode, which F16's open
  decision (a) plans around; whichever runs second drops that constraint.

---

## History policy

Forward-looking: merged work is pruned by `/run-feature`'s fold-back and `/new-feature`'s
reconcile; git is the history.
