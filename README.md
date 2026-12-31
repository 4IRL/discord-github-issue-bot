# discord-github-issue-bot

A Discord bot that turns `/bug` and `/feature` reports (or [the issue types you declare](#issue-types)), made through a modal in one of its configured intake channels of a Discord server, into GitHub issues in the 4IRL GitHub org. Each intake channel is a route, and each report is filed in that route's repo. The modal asks the route's own questions for the report's type, and the reporter checks a private preview of the issue before filing it. Each filed report becomes a public summary message, a thread on it and a filed issue whose link is posted in the thread. A route with a `project` table also places each filed issue on its roadmap Project. Its first target (an example) is `#c4i-github-issues` in the 4irl server → `4IRL/chores4irl`.

The code itself is target-agnostic: it holds no 4irl values (never as a code default), and their config home is the committed [`example.env`](example.env) and [`example.routes.toml`](example.routes.toml).

## Status

F2 (thread per report), F3 (per-type questions with a private preview before filing), F4 (S/M/L/XL complexity triage), F5 (issue filing), F6 (roadmap placement), F7 (issue link in the thread), F8 (routes: several intake channels, each filing to its own repo, from the route file), F10 (slash-command intake), F12 (each report filed once), F13 (retries and rate limits), F14 (help command), F15 (duplicate hints in the preview), F16 (issue types from the route file) and F17 (Track dropdown in the preview) exist: the bot registers one command per issue type (`/bug` and `/feature` unless the route file declares [others](#issue-types)) and `/help`, and files each report as described under [Reporting](#reporting). The thread is named from the title, and the issue gets its type's label plus one `complexity:<band>` label. A filed issue is logged by issue type, message id, message URL, thread id and issue URL. On success the bot posts the issue number, complexity band, title and link in the thread (`Filed as GitHub issue #<number> (complexity <band>): <title>` with the link on the next line, no preview card); if filing fails it posts a fixed error reply there with a **Retry** button (see [Retries](#retries)). With no thread, either goes as a reply to the summary message. On a route with a `project` table the link message's third line carries the roadmap note: "Added to the roadmap." or "Couldn't finish adding it to the roadmap; the owner can fix it by hand." On a route whose `project` table has `track_field`, the bot also sets the item's Track from the preview's Track dropdown.

- The commands are synced to the `DISCORD_GUILD_ID` guild only, once per start. Outside a routed intake channel the report commands are refused and `/help` says where to go; with `UNROUTED_COMMANDS=ignore` they are all ignored with no reply.
- Each route's intake channel is matched by its `channel_id`; its name, category and guild are only checked at startup, per route (a mismatch logs a warning; a channel the bot cannot see logs an error).

### Reporting

`/help` explains the steps below to a member, in a private reply only they see. In an intake channel it says reports can be filed there. Anywhere else it names the intake channels that member can see (at most 10), or, with `UNROUTED_COMMANDS=ignore`, it gets no reply, like the other commands. It never contacts GitHub, so it answers even when reports can't be filed. Its text is in `issue_bot/help.py`.

1. Run `/bug`, `/feature` or another [declared type](#issue-types)'s command in an intake channel. A "New bug" (or "New feature", "New \<type\>") form opens.
2. Fill in **Title** (required, up to 100 characters) and the route's questions for that type (one to four, set in the [route file](#configuration); each answer up to 4000 characters), then submit.
3. You get a private preview that only you see: "Here's your report as it will be filed. Pick a complexity if the suggested one is off; **File** posts it; **Edit** changes it. This preview expires in 10 minutes.", with the issue body below it, the summary link shown as `(link added when filed)`, and a **Complexity** field with the band the rules suggest.
   - **S**, **M**, **L** and **XL** buttons change the band the issue is filed with; the rules and the bands are in [`docs/COMPLEXITY.md`](docs/COMPLEXITY.md).
   - On a route whose `project` table has `track_field`, an optional **Track** dropdown sits under the band buttons, listing the Project's Track options ([limit](#configuration)), with the route's `track_default` for your report's type pre-selected when it is one of them. The preview then also shows a **Track** field: your pick, or `None`. Your pick survives **Edit** and the band buttons. If the bot can't read the options (within 2 seconds), the preview has no dropdown and the report files normally.
   - When earlier open reports from this channel have a similar title, an **Already reported?** field names up to three of them, each with its issue number, title and a link to its post in the channel. If one is the same as yours, write in its thread and leave the preview to expire. See [Duplicate hints](#duplicate-hints).
   - **Edit** reopens the form with your text filled in; submitting it updates the same preview in place, with a fresh 10 minutes.
   - **File** changes the preview to "Filing your report…" and files the report, once. Once **File** is pressed, **File** on another of its previews, or an **Edit** submitted afterwards, shows "This report was already filed" instead, even if that filing then failed.
   - A preview left 10 minutes changes to "This preview expired, so nothing was filed. Run the command again to report it." and keeps your text, so you can copy it. Pressing a button never extends the 10 minutes.
4. After **File**, the bot posts a public summary in the channel: the type, the title and you as a mention that pings nobody. It opens a thread on the summary, files the issue, then posts the issue's number, complexity band, title and link in the thread. On a route with a `project` table the bot then adds the issue to the route's Project with its Status and Effort, and, on a route with `track_field`, sets its Track to your pick (left blank with no pick). The link message gets a third line: "Added to the roadmap." on success, or "Couldn't finish adding it to the roadmap; the owner can fix it by hand." on failure, a failed Track write included (the issue stays filed either way). The issue body has one section per answered question; a blank optional question is left out.
5. You get a private confirmation linking the summary. Only you see it.

- A title with no letter or digit shows no preview; you get a private reply asking you to run the command again (after **Edit**, to press Edit and fix it).
- If the summary can't be posted after **File**, nothing is filed, and you get a private reply saying so.
- Before the form opens, the bot checks it can reach the GitHub repo. If it can't (within 2 seconds), no form opens and you get a private reply: "Sorry, reports can't be filed to GitHub right now, so the form didn't open. Try again later."
- Run anywhere else, including inside a thread of an intake channel, the command gets a private refusal pointing to the intake channel. With `UNROUTED_COMMANDS=ignore` (see [Run several instances](#run-several-instances)), it gets no reply at all, and Discord shows "The application did not respond".

Direction: [`plans/ROADMAP.md`](plans/ROADMAP.md). Next work: [`plans/META-PLAN.md`](plans/META-PLAN.md).

### Duplicate hints

- **What they show.** Only open issues this bot filed from a report posted in the same channel, and only to members who can read the channel's history. The number, the title and the post were already public there. No other issue in the repo is ever named. A title changed on GitHub is never shown: the hint keeps the title the member filed, taken from GitHub's own record of renames. One exception to know: a report whose Discord post was deleted still shows, with a dead link, until its issue is closed.
- **How they are found.** After the form is submitted, the bot reads the repo's 100 newest open issues and compares the filed titles itself (the rule is in `issue_bot/hints.py`), so the reporter's words are not sent to GitHub. An older open report gets no hint, nor does an issue moved in from another repo, whose filed title is unknown. **Edit** compares the new title with the same list. The rule knows English words only, misses duplicates told in quite different words, and sometimes names a report that only looks alike.
- **When a preview closes.** Once the report is filed, or the preview expires, the field is removed.
- **Checking that they work.** Each new report logs counts only: `earlier reports for <type> interaction_id=…: read <n> open issues, <n> by this bot, <n> from this channel, <n> shown`. If "by this bot" stays 0 although it has open issues, hints are not working.
- **When it fails.** The preview waits at most 2 seconds, at the same time as it reads the Track options. If the read is slower or fails, the preview shows no hints and the log has a WARNING, `could not read earlier reports for <type> interaction_id=…` (with the error type, `stage` and `status`, or `: timeout`).

### Retries

- **GitHub requests.** Each GitHub request is tried up to `MAX_ATTEMPTS` (3) times, first try included. A rate limit (HTTP 429, a 403 with `Retry-After` or `x-ratelimit-remaining: 0`, or a GraphQL `RATE_LIMITED` error) waits what `Retry-After` or `x-ratelimit-reset` asks, up to `MAX_RETRY_WAIT` (60 seconds); a rate limit with no usable wait, or one asking longer, fails at once. A network failure or a 500, 502, 503 or 504 is retried with exponential backoff (`BACKOFF_BASE` 1 second, doubling, capped at `BACKOFF_CAP` 8 seconds), except on the issue create: a create that timed out or got a 5xx may have landed, so it is never re-sent blindly. The tunables are constants in `issue_bot/github.py`, not configuration. Under rate limiting the link or error post can take a few minutes, so wait for it (or look for `retrying filing …` in the log) before running the command again.
- **Filing.** When filing still fails with a network failure, a 5xx or a rate limit, the bot re-runs it once (`FILING_ATTEMPTS`, after `FILING_RETRY_DELAY`, 2 seconds) as a re-filing: it first looks for an issue already linking the same summary message and reuses it. If that lookup fails, a re-filing stops instead of filing, so it never files a second copy blindly. A create that timed out can still land on GitHub after the lookup, or fall outside the 100 newest issues and pull requests it searches, so after a timeout check the repo for a duplicate.
- **Discord outcome posts.** The issue link and the filing error are posted up to `POST_ATTEMPTS` (3) times on a Discord server error, network failure or timeout (`POST_BACKOFF` 1 second, doubling); discord.py already retries Discord's rate limits itself. A failed send may still have landed, so a retry can post the same message twice (never a second issue). These constants are in `issue_bot/bot.py`.
- **The Retry button.** When filing fails for good, the error post in the thread (or the reply to the summary) says "Sorry, I couldn't file this as a GitHub issue. Press **Retry** to try again; if the button no longer works, check the repo before running the command again." and carries a **Retry** button. Any member may press it, once per post: it changes the post to "Retrying…" and re-runs filing as a re-filing (lookup first). A second press gets a private "This report is already being retried." A re-filing that fails again posts a new error post with a new button. The button lives in memory for `RETRY_TIMEOUT` (a day) and is then removed; see [Known limits](#known-limits).

### Known limits

- A timeout can still leave an issue filed after an error, so filing re-runs automatically once, and each re-run (automatic or **Retry**) first looks for an issue already linking the same summary message among the repo's 100 newest issues and pull requests. If that lookup fails, the first attempt logs a WARNING and files anyway, while a re-filing stops and posts the error with a **Retry** button. Running the command again is a new report, so check the repo first.
- The report commands and `/help` are registered on Discord's side and persist when the bot stops: a command run while the bot is down fails in Discord ("The application did not respond") and files nothing. A redeploy re-syncs them.
- An open modal expires after 30 minutes, and a bot restart drops every open modal: its submit fails in Discord, and nothing is filed or logged.
- The private confirmation means only that the summary was posted, not that the issue was filed. The filing outcome (link or error) appears in the thread, or as a reply to the summary when no thread opened; if that post fails too, the outcome shows only in the log (`could not send issue link …` or `could not send filing error …`).
- The reporter's answers stay visible in the private preview until **File**, and also after an expiry or a failed filing, but the preview is an ephemeral message: Discord keeps it only for the reporter, and it can disappear when they reload or switch clients. A preview over 4096 characters shows only the start of the text, ending with "…preview shortened; the full text will be filed."; the filed issue is never cut.
- A bot restart leaves an open preview's buttons dead (Discord shows "This interaction failed"); run the command again. This is the same when the issue types changed: an old preview, form or **Retry** button never files as another type.
- After a restart that removed an issue type, its command goes at the next sync. If that sync fails (`could not sync commands …`), Discord still offers the command, but it gets "The application did not respond", files nothing and logs `unhandled CommandNotFound in command tree …`. Issues and labels already on GitHub stay as they are.
- A report is filed once: after **File**, an **Edit** submitted from another Discord client, or **File** on another preview of the same report, gets "This report was already filed" instead. This holds even when that filing failed, so after a failed filing press **Retry** on the error post, or, once that button no longer works, check the repo and run the command again. It holds within one bot process; a restart drops open previews anyway.
- The **Retry** button is dead after a bot restart or after `RETRY_TIMEOUT` (a day), and a **Retry** press whose acknowledgement fails (an expired interaction or a Discord error) does not re-file: the presser gets a private error reply when Discord still accepts one, and the button stays on the post but no longer responds (Discord shows "This interaction failed"). Then run the command again after checking the repo.
- Route file changes need a restart.
- Track options are read once and cached with the Project's ids, so an option added or renamed on the Project shows in the dropdown only after a restart (or after a failed roadmap write drops the cache).
- Rolling back to a build without `/help` removes it at that build's first start, when it syncs its own commands. Rolling back to a build without slash commands leaves all three registered in the guild but unanswered, until an empty command sync for the guild or removal of the app from the server. Neither path is verified yet; a `--clear-commands` flag is planned in F11 (Phase 4).

## Getting started

### Prerequisites

- Python 3.12
- Docker (for the container run)

### Discord setup

1. In the [Discord Developer Portal](https://discord.com/developers/applications), create an application and add a bot to it. Copy the bot token.
2. Invite the bot to the server with the `bot` and `applications.commands` scopes, and the **View Channel**, **Read Message History**, **Send Messages**, **Create Public Threads** and **Send Messages in Threads** permissions on each route's intake channel. Read Message History is kept for opening and fetching threads on the summary message, and for replying to the summary when no thread could be opened. Threads use the channel's default auto-archive duration.

### GitHub App setup

1. Create a GitHub App under the 4IRL org. Turn the webhook off. Grant the repository permissions **Issues: Read and write** and **Metadata: Read**. A route with a [`project` table](#configuration) also needs the Organization permission **Projects: Read and write**; after adding it, accept the new permission on the installation. The bot asks for it only on those routes' tokens. The permission covers every Project in the org, not only the route's, so a Project route's token can write any 4IRL Project: keeping the bot off other Projects is procedure, not a GitHub limit. To revert: remove every route's `project` table and restart the bot, then remove the Projects permission from the App and accept the change on the installation.
2. Install it on every route's repo, and only those (**Only select repositories**). A route to a new repo means adding that repo to the installation.
3. Note the App ID (the App's settings page) and the installation ID (the number at the end of the installation's URL).
4. Generate a private key and keep the downloaded `.pem` outside the repo.

Issues filed to a public target repo are public, including the author's Discord display name. @mentions in the body (question labels and answers) and the author name are neutralized (a zero-width space after each `@`), so filing notifies no GitHub user.

### Configuration

Instance settings and secrets come from the environment, and the routes from the TOML file at `ROUTES_PATH`. Every key is required, except the optional [`types` tables](#issue-types) and the optional route `project` table (whose keys are then all required, apart from the optional `track_field` and `track_default`): there are no defaults in code. Copy the template and fill it in:

```sh
cp example.env .env
```

Then set the bot token, `GITHUB_ORG`, `ROUTES_PATH` and the `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID` and `GITHUB_APP_PRIVATE_KEY_PATH` values (see [GitHub App setup](#github-app-setup)) in `.env`. `.env` is gitignored; never commit a real token.

| Key | Scope | Type | Meaning |
|---|---|---|---|
| `DISCORD_TOKEN` | instance | string (secret) | Bot token |
| `DISCORD_GUILD_ID` | instance | positive integer | Server the bot serves |
| `UNROUTED_COMMANDS` | instance | `refuse` or `ignore` | A command outside the routes gets a private refusal (`refuse`) or no reply (`ignore`, for [several instances](#run-several-instances) on one bot token) |
| `GITHUB_ORG` | instance | owner name | The org the App is installed in; every route's repo must be in it |
| `GITHUB_APP_ID` | instance | positive integer | GitHub App ID |
| `GITHUB_APP_INSTALLATION_ID` | instance | positive integer | The App's installation ID |
| `GITHUB_APP_PRIVATE_KEY_PATH` | instance | path (secret file) | Path to the App's PEM private key |
| `ROUTES_PATH` | instance | path | Path to the route file |

The route file maps each intake channel to its repo. Copy the template outside the repo and fill it in:

```sh
mkdir -p ~/.config/discord-github-issue-bot && install -m 0644 example.routes.toml ~/.config/discord-github-issue-bot/routes.toml
```

Add one table per intake channel. For `channel_id`, enable Developer Mode in Discord, right-click the channel and **Copy Channel ID**.

| Field | Type | Meaning |
|---|---|---|
| `[types.<name>]` | table | Optional: one [issue type](#issue-types), for every route. Exactly `description` and `starting_band` |
| `[routes.<name>]` | table | One route; the name is lowercase letters, digits, `-` or `_`, starting with a letter or digit |
| `channel_id` | positive integer | Intake channel (matched by ID; no two routes may share one) |
| `channel_name` | string | Expected channel name (startup sanity check only) |
| `category` | string | Expected category name (startup sanity check only) |
| `repo` | `owner/name` in `GITHUB_ORG` | Output repo |
| `repo_id` | positive integer | Output repo id |
| `labels.<type>` | string | One label per issue type, such as `labels.bug` for `/bug` (a `[routes.<name>.labels]` table) |
| `questions.<type>` | array of tables | The form's questions for each issue type, such as `questions.bug` for `/bug`, asked below the Title, 1 to 4 per type (`[[routes.<name>.questions.bug]]` tables). Each has exactly `label` (string, 1 to 45 characters, unique within the type), `style` (`"short"` for one line or `"paragraph"` for several) and `required` (`true` or `false`) |
| `project.number` | positive integer | Optional `[routes.<name>.project]` table: the roadmap Project's number in `GITHUB_ORG`, from its URL (`github.com/orgs/<org>/projects/<number>`) |
| `project.status_field` / `project.status` | string | The Project's Status single-select field name, and the option new items get |
| `project.effort_field` | string | The single-select field set to the issue's complexity band; it needs options named `S`, `M`, `L` and `XL` |
| `project.track_field` | string | Optional: the Project's Track single-select field name. With it the preview gets a Track dropdown and the bot sets the filed item's Track; absent, no dropdown. A name the Project has no single-select for also means no dropdown, with no error |
| `project.track_default.<type>` | string | Optional `[routes.<name>.project.track_default]` table, allowed only with `track_field`: the Track option name pre-selected for that type. A name that isn't one of the shown options pre-selects nothing, with no log |

Each route's `labels.*` type labels must already exist in its repo: a label an App requests that doesn't exist may be dropped or auto-created depending on its permissions _(unverified)_. The scratch-repo [smoke test](docs/SMOKE-TEST.md) confirms the label was applied. The bot creates the `complexity:<band>` labels itself ([`docs/COMPLEXITY.md`](docs/COMPLEXITY.md)).

The bot looks each `project` table's Project, fields and options up at startup and logs `github project ok for repo_id=… project=…` (or `github project check failed for repo_id=… project=…`). A failed Project step after filing leaves the issue filed, logs `could not add … to the roadmap …` and puts a note in the thread. A Track lookup that fails or takes over 2 seconds logs a WARNING, `could not read track options for <type> interaction_id=…` (with the error type, `stage` and `status`, or `: timeout`), and that preview has no dropdown. A failed Track write logs `stage=project-track`: the item is then on the Project with its Status and Effort. When the reporter picked a Track, every `could not add … to the roadmap …` line ends with `track='<option>'`, so the owner can set it by hand.

The preview's Track dropdown holds at most 25 options (Discord's limit; labels over 100 characters are cut): with more, it shows the first 25 in Project order, and the startup check logs a warning, `github project track field has <n> options; only the first 25 can be picked repo_id=… project=…`.

Pointing the bot at another channel or repo (for example a test channel) means changing only the route file. The bot reads the file once at startup, so restart it after editing the file.

`.env` uses plain key-equals-value lines, with no quotes and no `export`. Docker's `--env-file` takes each value literally. The shell form below reads the same file correctly only when no value contains spaces, quotes, `$`, backticks or backslashes (the shell expands them); for such a value, use the Docker run, or export that key by hand with single quotes before starting the bot. The shell form runs in a subshell so the token is not left exported in your terminal.

#### Issue types

Each issue type is one slash command. A route file with no `[types.<name>]` table has the two types `bug` and `feature`. To add a type, declare the whole set at the top of the file:

```toml
[types.bug]
description = "Report a bug as a GitHub issue"
starting_band = "S"

[types.feature]
description = "Report a feature as a GitHub issue"
starting_band = "M"

[types.question]
description = "Ask the maintainers a question"
starting_band = "S"
```

Then give **every** route a `labels.question` and one to four `[[routes.<name>.questions.question]]` tables, create that label in each route's repo, and restart.

- The tables are the whole set, not an addition: leave out `[types.bug]` and `/bug` goes. A type can't be declared for one route only, because Discord shows a server one list of commands. Commands and `/help` list the types in file order.
- `<name>` is the command: 1 to 32 lowercase letters, digits or `-`, starting with a letter or digit. `help` is taken by the bot. The form's title and the public summary say "New \<name\>".
- `description` is what Discord and `/help` show beside the command: one line of plain text, 1 to 60 characters, without `` ` ``, `*`, `_`, `~` or `|`. Everyone in the server can read it.
- `starting_band` is `S`, `M`, `L` or `XL`: where the [complexity rating](docs/COMPLEXITY.md) starts.
- At most 7 types. This and the 60 characters are tighter than Discord's own limits, so that `/help` always fits in one message.

A mistake stops the bot at startup with exit code 2 and one line naming the key, for example `configuration error: types.question.starting_band must be S, M, L or XL`, or `configuration error: routes.<name>.labels must map bug, feature and question to label names` when a route lacks the new type's label. At each start the log lists the set: `report commands: /bug, /feature, /question`.

#### Upgrading to issue types from the route file

There is nothing to do. A route file with `bug` and `feature` and no `[types.<name>]` table keeps the same commands, descriptions, labels, questions and complexity ratings. Rolling back to an older build needs the `[types.<name>]` tables removed, with the labels, questions and Track defaults of every type but `bug` and `feature`: older builds reject the unknown keys and exit with code 2.

#### Upgrading from single-target config

Configs from before the route file kept the target in `.env`; the bot no longer reads those keys. Move them into a `[routes.<name>]` table in the route file: `DISCORD_CHANNEL_ID` becomes `channel_id`, `DISCORD_CHANNEL_NAME` becomes `channel_name`, `DISCORD_CATEGORY` becomes `category`, `GITHUB_REPO` becomes `repo`, `GITHUB_REPO_ID` becomes `repo_id`, and `GITHUB_LABEL_BUG` / `GITHUB_LABEL_FEATURE` become `labels.bug` / `labels.feature`. Then add `UNROUTED_COMMANDS`, `GITHUB_ORG` and `ROUTES_PATH` to `.env` and delete the old keys.

#### Upgrading to per-type questions

Route files from before per-type questions have no `questions` tables, and the bot now exits at startup with code 2 (`configuration error: routes.<name>.questions is required`). Add `[[routes.<name>.questions.bug]]` and `[[routes.<name>.questions.feature]]` tables to every route, copying the sets in [`example.routes.toml`](example.routes.toml) as a start, then restart. Rolling back to an older build needs the `questions` tables removed again: older builds reject unknown route keys and also exit with code 2.

#### Adding a roadmap Project

Existing route files load unchanged. To turn roadmap placement on for a route, first add the Organization permission **Projects: Read and write** to the App and accept it on the installation (see [GitHub App setup](#github-app-setup)), then add the route's `[routes.<name>.project]` table and restart, and confirm the startup line `github project ok for repo_id=… project=…`. A `project` table added before the grant is accepted fails that route's token mint, so its `/bug` and `/feature` reply that reports can't be filed until the grant is accepted or the table removed. A route file copied from [`example.routes.toml`](example.routes.toml) already has a `project` table on its `c4i` route: delete it if the route has no roadmap. Rolling back to an older build needs the `project` tables removed (to a build with Projects but without the Track dropdown, only `track_field` and the `track_default` tables): older builds reject the unknown keys and exit with code 2. To stop using Projects entirely: remove every route's `project` table and restart the bot, then remove the Projects permission from the App and accept the change on the installation.

### Run locally

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
(set -a; . ./.env; set +a; exec .venv/bin/python -m issue_bot)
```

For a local run, set `GITHUB_APP_PRIVATE_KEY_PATH` to the key's host path and `ROUTES_PATH` to the route file's host path (both outside the repo): `example.env`'s `/run/secrets/...` and `/run/config/...` paths exist only inside the container, through the Docker mounts.

### Run with Docker

```sh
docker build -t discord-github-issue-bot .
docker run --rm --env-file .env -v /path/to/key.pem:/run/secrets/github-app-key.pem:ro -v /path/to/routes.toml:/run/config/routes.toml:ro discord-github-issue-bot
```

The container runs as uid 10001, so the mounted key must be readable by that uid. Mount a copy owned by it (`sudo install -o 10001 -m 0400 key.pem key.container.pem`) rather than `chown`ing your own key, which would stop local runs from reading it. The route file is not secret: it needs only to be world-readable. In `.env`, set `GITHUB_APP_PRIVATE_KEY_PATH=/run/secrets/github-app-key.pem` and `ROUTES_PATH=/run/config/routes.toml` for the container run.

Before going live, run the owner-only [smoke test](docs/SMOKE-TEST.md) against a private scratch repo.

The image contains only the code and its pinned dependencies; no credentials or target config are baked in.

### Run several instances

Several containers from the same image can share one bot token, each serving its own intake channels. They share one `.env` (the same bot token and App), with `UNROUTED_COMMANDS=ignore` set in it, so each container stays silent on commands outside its own routes.

Each container mounts its own route file:

```sh
docker run -d --rm --name issue-bot-a --env-file .env -v /path/to/key.pem:/run/secrets/github-app-key.pem:ro -v /path/to/routes-a.toml:/run/config/routes.toml:ro discord-github-issue-bot
docker run -d --rm --name issue-bot-b --env-file .env -v /path/to/key.pem:/run/secrets/github-app-key.pem:ro -v /path/to/routes-b.toml:/run/config/routes.toml:ro discord-github-issue-bot
docker logs -f issue-bot-a
```

If `docker logs` says `No such container`, the container exited at startup (most often a `configuration error: …`) and `--rm` removed it: run the same command without `-d` to see the error.

```sh
docker stop issue-bot-a issue-bot-b
```

stops both: the image's `STOPSIGNAL SIGINT` triggers discord.py's graceful shutdown, and `--rm` removes them.

1. No channel may appear in two containers' route files. Nothing can check this across containers, and both would answer.
2. A command in a channel no container routes, including any thread (even one in an intake channel), gets Discord's "The application did not respond".
3. Run the same image version in every container, and declare the same [issue types](#issue-types), with the same descriptions, in every route file: each container syncs the server's whole command list at start, and the last sync wins. Nothing can check this across containers, so compare their `report commands: …` log lines. A command one container lacks gets no reply in that container's channels.

One process can also serve several channels from one route file, which is the simpler setup.

## Tests

```sh
.venv/bin/pytest
```

Tests mock Discord: they never connect to the Gateway, post to a channel or create GitHub issues. GitHub is mocked through an injected transport, and a conftest guard fails any test that would make a live GitHub call.
