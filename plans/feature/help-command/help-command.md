# Help command (F14)

## Goal
A member who has never used the bot runs `/help` and learns, from that private reply alone, how
to file a report and what happens to it (META-PLAN § F14).

## Files
- `issue_bot/help.py` (new): the text and `help_command(commands, routes, unrouted)`.
- `issue_bot/bot.py`: registers it for the guild, handing it the report commands it registers.
- `tests/test_help.py` (new), `tests/test_bot.py` (command set is now three).
- `README.md`, `docs/SMOKE-TEST.md`.

## Decisions
All six are recommended options built for the owner to confirm; each is a small edit to flip.
- **DD-1 Name:** `/help`, the first thing a new member tries. If another bot has `/help`, Discord
  lists both with each bot's name. Alternative: `/report-help` (`HELP_COMMAND`).
- **DD-2 Outside the intake channels** (META-PLAN open decision b): with `refuse`, help answers in
  full and names the intake channels the asker can see, at most 10; a channel they can't see is
  never named. With `ignore` it stays silent, since another container may own the channel.
  Alternative: the same short refusal as `/bug`, which doesn't say where the channel is.
- **DD-3 No drift:** the command names and descriptions come from the `Command` objects being
  registered, the bands from `Complexity` and the minutes from `PREVIEW_TIMEOUT`. A test compares
  every control the text names with the buttons of the real `PreviewView` and `RetryView`.
- **DD-4 No link to `docs/COMPLEXITY.md`:** the META-PLAN goal asks for one, but it would name the
  bot's own repo to every member, may not open for them, and would put a 4IRL value in code or need a
  new config key. The text explains the bands in one line instead. Alternative: a required config
  key holding the link.
- **DD-5 Say what becomes visible:** the title and name in the channel, the report and display name
  on GitHub.
- **DD-6 Plain message, not an embed:** it shows for members who turned embeds off.

## How F16 meets this
F16 changes where the commands come from, not this code: help lists whatever report commands
`IssueBot` passes it, by their own name and description. F16 needs to (1) refuse a type named
`help`, (2) keep the help reply under 2000 characters with its largest allowed type set, extending
`test_help_fits_discord_limits` (about 600 characters are free today with 10 channels named), and
(3) if types become per-route, pass the route's own list. Nothing was built for it here.

## Tests
Routed, unrouted-refuse and unrouted-ignore replies; private and ping-free; exact command list;
exact control names and time limit; Track line only on a route with `track_field`; no repo, id,
label or hidden channel in the text; length limits; no GitHub call; same payload for every route file.
