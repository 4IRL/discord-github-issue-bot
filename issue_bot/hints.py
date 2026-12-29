"""Duplicate hints for the private preview: earlier reports whose titles look like the new one.

A hint shows only what the intake channel already shows. ``channel_reports`` keeps the open issues
this bot filed from a report posted in that same channel (their number, title and thread are
public there) and drops everything else in the repo, which may be private. Only the title as
filed is shown and compared: matching on a title changed on GitHub would let someone guess its new
words. The comparison happens here, so a reporter's words never go into a GitHub search.

Titles are other members' text: ``clean_title`` makes them safe to show, they are hidden from
``repr``, and this module never logs.
"""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field

from issue_bot.github import OwnIssue
from issue_bot.issues import reported_link

HINT_LIMIT = 3
HINT_TITLE_LIMIT = 80
HINT_FIELD = "Already reported?"
HINT_LINE = "[#{number}]({url}) `{title}`"
HINT_NOTE = (
    "If one of these is the same as your report, write in its thread and don't press **File**:"
    " this preview then expires and nothing is filed. If not, press **File** as usual."
)

# The match rule. A specific word counts 2 and a general one 1; two titles match when the words
# they share count at least MATCH_SCORE and at least MATCH_SHARE of the shorter title.
# tests/title_pairs.py holds the invented titles it is scored on.
MATCH_SCORE = 4
MATCH_SHARE = 0.6
_IGNORED_WORDS = frozenset(
    "a an and any are as at be been but by can cannot do does for from get give has have how i if"
    " in into is it its just let me my no not of on or our please should so some that the their"
    " them then there this to too up us was we when where which while will with would you your"
    " after before during".split()
)
_GENERAL_WORDS = frozenset(
    "add allow app bug feature request support issue problem error new make want need option page"
    " button broken wrong work fail show".split()
)
_LOG_IN = re.compile(r"\blog(?:ging|ged)? in\b")
_NEGATION = re.compile(r"n['’]t\b")

_POST_URL = re.compile(r"https://discord\.com/channels/[0-9]{1,20}/([0-9]{1,20})/[0-9]{1,20}")
# Characters that render as nothing but are not in a control or format category.
_BLANK_CHARACTERS = re.compile(
    "[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0"
    "\U000133fc\U00016fe4\U0001d159\U000e0000-\U000e0fff]"
)


@dataclass(frozen=True)
class EarlierReport:
    """An open report posted in the channel: issue number, cleaned title and link to its post."""

    number: int
    title: str = field(repr=False)
    url: str


def clean_title(title: str) -> str:
    """Return the title as one short line that stays plain text inside a Discord code span.

    Discord applies no Markdown, link, mention or emoji code in a code span, so only a backtick
    could end it. Control, format (zero-width and text-direction), unassigned and surrogate
    characters are removed: a lone surrogate would make the whole preview unsendable.
    """
    spaced = " ".join(_BLANK_CHARACTERS.sub("", title).replace("`", "'").split())
    visible = "".join(
        character for character in spaced if not unicodedata.category(character).startswith("C")
    )
    line = " ".join(visible.split())
    if len(line) > HINT_TITLE_LIMIT:
        line = line[: HINT_TITLE_LIMIT - 1].rstrip() + "…"
    return line


def channel_reports(issues: Sequence[OwnIssue], channel_id: int) -> tuple[EarlierReport, ...]:
    """Return the issues that were filed from a report posted in the channel, in the given order.

    The author line's link counts only as an exact Discord message link into this channel.
    """
    reports: list[EarlierReport] = []
    for issue in issues:
        link = reported_link(issue.body)
        post = _POST_URL.fullmatch(link) if link is not None else None
        if post is None or int(post.group(1)) != channel_id:
            continue
        title = clean_title(issue.filed_title)
        if title:
            reports.append(EarlierReport(issue.number, title, post.group(0)))
    return tuple(reports)


def _stem(word: str) -> str:
    """Cut a common English ending, so ``crashes`` and ``crash`` or ``loading`` and ``load`` match."""
    for ending in ("ing", "ed", "es", "s"):
        if word.endswith(ending) and len(word) - len(ending) >= 3 and not word.endswith("ss"):
            word = word[: -len(ending)]
            if len(word) > 3 and word[-1] == word[-2] and word[-1] not in "ls":
                word = word[:-1]
            break
    if len(word) > 3 and word.endswith("e"):
        word = word[:-1]
    return word


_GENERAL_STEMS = frozenset(_stem(word) for word in _GENERAL_WORDS)


def _words(title: str) -> frozenset[str]:
    """Return the title's distinct word stems, without accents and filler words."""
    text = "".join(
        character
        for character in unicodedata.normalize("NFKD", title.casefold())
        if not unicodedata.combining(character)
    )
    text = _LOG_IN.sub("login", _NEGATION.sub(" ", text))
    return frozenset(_stem(word) for word in re.findall(r"\w+", text) if word not in _IGNORED_WORDS)


def _weight(words: frozenset[str]) -> int:
    return sum(1 if word in _GENERAL_STEMS else 2 for word in words)


def _likeness(first: frozenset[str], second: frozenset[str]) -> float:
    """Return how alike two titles are, 0 to 1, or 0 when they don't match.

    The shared words count against the longer title here, so a closer title ranks higher.
    """
    if not first or not second:
        return 0.0
    if first == second:
        return 1.0
    shared = _weight(first & second)
    shorter, longer = sorted((_weight(first), _weight(second)))
    if shared < MATCH_SCORE or shared < MATCH_SHARE * shorter:
        return 0.0
    return shared / longer


def similar_reports(title: str, reports: Sequence[EarlierReport]) -> tuple[EarlierReport, ...]:
    """Return at most ``HINT_LIMIT`` reports whose title matches, the closest first."""
    words = _words(title)
    scored = [(_likeness(words, _words(report.title)), report) for report in reports]
    matches = sorted(
        (pair for pair in scored if pair[0] > 0), key=lambda pair: pair[0], reverse=True
    )
    return tuple(report for _, report in matches[:HINT_LIMIT])


def hint_text(hints: Sequence[EarlierReport]) -> str:
    """Return the preview field's text: one line per hint, then what to do about a match."""
    lines = [
        HINT_LINE.format(number=hint.number, url=hint.url, title=hint.title) for hint in hints
    ]
    return "\n".join([*lines, HINT_NOTE])
