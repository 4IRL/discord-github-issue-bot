# Duplicate-issue hints in the preview (F15)

## Goal
The private preview names up to three earlier reports whose titles look like the new one, so the
reporter can stop before filing a duplicate (META-PLAN § F15).

## What a member can already see
For each report filed from an intake channel, the bot posts in that channel, for everyone there: the
title, the reporter, and in the thread the issue number, title, complexity and GitHub link
(`summary_text`, `filed_reply`). A route's repo may be private, and nothing else in it reaches
Discord except the Project's Track option names. Hints from the whole repo would therefore show
maintainers' own issue titles (a security problem, say) to anyone who can run `/bug`.

## Files
- `issue_bot/hints.py` (new): which issues may be shown, title cleaning, the match rule, the text.
- `issue_bot/github.py`: `GitHubClient.open_issues`, one GraphQL read.
- `issue_bot/issues.py`: `reported_link`, the reader of `render_body`'s author line.
- `issue_bot/intake.py`: `report_search`, `Draft.hints`, the preview field; `bot.py` and
  `__main__.py` wire it.
- `tests/test_hints.py`, `tests/title_pairs.py` (new); README and smoke-test text.

## Decisions
All are recommended options built for the owner to confirm.
- **DD-1 What a hint may show:** only open issues that this bot filed from a report posted in the same
  intake channel, and only to a member with Read Message History there. An issue counts when this
  App wrote it (GitHub's `viewerDidAuthor`; another App's issue doesn't count) and its author line
  ends in a message link into this channel.
  - *The title is the one the member filed*, never a later one. It comes from GitHub's own history:
    the first rename's `previousTitle`, or the title itself when it was never renamed. An edit can't
    change that record, it covers reports filed before this feature, and the issue body stays as it
    was. A copy of the title in the body would have needed a signature and missed older reports.
  - *Matching uses the filed title too.* Matching on the current one would reveal it: a member could
    type guesses and see which bring up the hint. So when the filed title is unknown (an issue moved
    in from another repo, or a malformed answer) there is nothing safe to match on and no hint,
    rather than a hint without a title.
  - *Exception:* a report whose Discord post was deleted still shows while its issue is open.

  Alternatives: show the current title instead (use `title` in `_parse_own_issue`; a rename on
  GitHub then becomes visible in the channel); every open issue in the
  repo (fine only if everyone in the channel may read the repo), or no hints (drop
  `report_search=` in `__main__.py`).
- **DD-2 List, not search:** the bot reads the repo's 100 newest open issues and
  compares titles itself. META-PLAN expected GitHub's search. With a list the reporter's words never
  leave the bot, so no qualifier or quote can widen anything, and it uses GraphQL's hourly limit
  instead of search's 30 a minute. Cost: an open report older than the 100 newest gets no hint.
- **DD-3 The link** goes to the earlier Discord post, whose thread holds the GitHub link. It opens
  for every channel member; a private repo's link opens only for people with access.
- **DD-4 Match rule:** a specific word counts 2 and a general one ("add", "page") 1. Titles match
  when shared words count at least 4 and at least 60% of the shorter title. Up to three, closest first.
- **DD-5 Place:** the last field of the preview, just above the buttons.
- **DD-6 Waiting:** at most `FILING_CHECK_TIMEOUT` (2 s), at the same time as the Track lookup, so a
  Track route waits no longer than before. Any failure is a WARNING by type, stage and status, and no
  hints. Every read logs counts only, so hints that never work can be noticed.
- **DD-7 Edit** compares the new title with the reports already read; it asks GitHub nothing, since
  an Edit must answer Discord within 3 seconds.
- **DD-8 After File or expiry** the hint field is removed, since "don't press File" is then false.

## How good the rule is
On 48 invented pairs (`tests/title_pairs.py`): the 24 used to choose it, 12 of 12 duplicates hinted
and 11 of 12 look-alikes left out; the 24 written before the rule and scored once it was fixed, 10 of
12 and 9 of 12. It misses duplicates told in other words ("blank page" and "white screen") and hints
look-alikes that differ in one word ("Can't delete a comment" and "Can't edit a comment"). English only.

## GitHub limits relied on
Read as search extracts of the public docs (docs.github.com could not be opened from the build
machine), so not checked word for word:
- Search: 30 requests a minute, at most 256 characters and five `AND`/`OR`/`NOT`:
  https://docs.github.com/en/rest/search/search
- `viewerDidAuthor`, `RenamedTitleEvent.previousTitle` and the timeline's type filter:
  https://docs.github.com/en/graphql/reference/issues. The query was also validated against GitHub's
  published schema (npm `@octokit/graphql-schema` 16.0.0).
- GraphQL has its own hourly points limit:
  https://docs.github.com/en/graphql/overview/rate-limits-and-query-limits-for-the-graphql-api

Not proven without a live run: that `viewerDidAuthor` is true for an issue the App filed with its
installation token, and that the read finishes within 2 seconds. If either fails, hints never show
and the log says so; the smoke test checks both.
