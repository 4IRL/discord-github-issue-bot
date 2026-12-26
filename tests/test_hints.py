import asyncio
import logging
import re
from collections.abc import Callable
from dataclasses import replace
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import discord
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from issue_bot.bot import IssueBot
from issue_bot.config import Config, TargetConfig
from issue_bot.github import (
    GRAPHQL_URL,
    MAX_ATTEMPTS,
    OPEN_ISSUES_QUERY,
    GitHubClient,
    GitHubError,
    OpenIssues,
    OwnIssue,
)
from issue_bot.hints import (
    HINT_FIELD,
    HINT_LIMIT,
    HINT_NOTE,
    HINT_TITLE_LIMIT,
    EarlierReport,
    channel_reports,
    clean_title,
    hint_text,
    similar_reports,
)
from issue_bot.intake import IntakeModal, PreviewView, ReportSearch
from issue_bot.issue_type import IssueType
from issue_bot.issues import PREVIEW_LINK, render_body, reported_link
from tests import title_pairs
from tests.conftest import (
    PROJECT,
    InteractionFactory,
    assert_no_member_text,
    record_texts,
)

CHANNEL = 555  # the ``route`` fixture's intake channel


def post_url(channel_id: int = CHANNEL, message_id: int = 41) -> str:
    return f"https://discord.com/channels/111/{channel_id}/{message_id}"


def filed(number: int, title: str, *, channel_id: int = CHANNEL, author: str = "Bob") -> OwnIssue:
    """An issue as this bot files it from a report in ``channel_id``."""
    return OwnIssue(
        number, title, render_body(author, post_url(channel_id, number), (("Q", "A"),))
    )


def found(*issues: OwnIssue, read: int = 40) -> AsyncMock:
    """A ``report_search`` that read ``read`` open issues, ``issues`` being this bot's."""
    return AsyncMock(return_value=OpenIssues(read, issues))


def report(number: int, title: str) -> EarlierReport:
    return EarlierReport(number, title, post_url(message_id=number))


def modal_with(
    route: TargetConfig,
    search: ReportSearch | None,
    title: str,
    *,
    preview: PreviewView | None = None,
    track_lookup: Any = None,
) -> IntakeModal:
    modal = IntakeModal(
        IssueType.BUG,
        route,
        AsyncMock(),
        preview=preview,
        track_lookup=track_lookup,
        report_search=search,
    )
    modal.title_input._value = title
    modal.answer_inputs[0]._value = "Steps"
    return modal


def hint_values(embed: discord.Embed) -> list[str]:
    return [str(shown.value) for shown in embed.fields if shown.name == HINT_FIELD]


def fresh_preview(interaction: SimpleNamespace) -> tuple[discord.Embed, PreviewView]:
    sent = interaction.followup.send.await_args.kwargs
    assert sent["ephemeral"] is True
    return sent["embed"], sent["view"]


# The match rule, on invented titles.


@pytest.mark.parametrize(
    ("pairs", "hinted"),
    [
        (title_pairs.TUNING_DUPLICATES, 12),
        (title_pairs.TUNING_LOOK_ALIKES, 1),
        (title_pairs.HELD_OUT_DUPLICATES, 10),
        (title_pairs.HELD_OUT_LOOK_ALIKES, 3),
    ],
    ids=["tuning-duplicates", "tuning-look-alikes", "held-out-duplicates", "held-out-look-alikes"],
)
def test_match_rule_score(pairs: title_pairs.Pairs, hinted: int) -> None:
    """The rule's score, of 12 each: a change to the rule must restate it."""
    assert len(pairs) == 12
    assert sum(bool(similar_reports(new, [report(1, old)])) for new, old in pairs) == hinted


def test_closest_title_first_and_limited() -> None:
    reports = [
        report(1, "Calendar crash on phone after sync"),
        report(2, "Weekly summary"),
        report(3, "Calendar crash"),
        report(4, "Calendar crash on phone"),
        report(5, "Calendar crash with long event names in it"),
    ]
    hints = similar_reports("Calendar crash", reports)
    assert [hint.number for hint in hints] == [3, 4, 1]
    assert len(hints) == HINT_LIMIT


@pytest.mark.parametrize("title", ["", "the", "🔥", "Bug", "Login"])
def test_short_titles_match_only_themselves(title: str) -> None:
    assert similar_reports(title, [report(1, "Login page is slow"), report(2, "New bug")]) == ()


def test_one_word_title_matches_itself() -> None:
    assert similar_reports("Login", [report(1, "login")]) == (report(1, "login"),)


# What a member may see: only reports already posted in the same channel.


def test_reported_link_reads_the_author_line_back() -> None:
    assert reported_link(render_body("Bob", post_url(), ())) == post_url()
    assert reported_link(render_body("Bob in Discord: x", post_url(), ())) == post_url()
    assert reported_link("Hello in Discord: " + post_url()) is None
    assert reported_link("") is None
    assert reported_link("Notes\n" + render_body("Bob", post_url(), ())) is None


@pytest.mark.parametrize(
    "body",
    [
        "A maintainer's own issue",
        render_body("Bob", post_url(channel_id=556), ()),
        render_body("Bob", PREVIEW_LINK, ()),
        render_body("Bob", post_url() + ") [x](https://evil.example", ()),
        render_body("Bob", "https://discord.com.evil.example/channels/111/555/41", ()),
        render_body("Bob", "https://discord.com/channels/111/٥٥٥/41", ()),
        "Intro\n" + render_body("Bob", post_url(), ()),
    ],
    ids=["other-issue", "other-channel", "no-link", "extra-text", "other-host", "digits", "moved"],
)
def test_channel_reports_drops_everything_else(body: str) -> None:
    assert channel_reports([OwnIssue(1, "Secret title words", body)], CHANNEL) == ()


def test_channel_reports_keeps_this_channels_reports() -> None:
    assert channel_reports([filed(41, "Calendar crash")], CHANNEL) == (
        report(41, "Calendar crash"),
    )


async def test_repo_issues_never_reach_the_preview(
    route: TargetConfig, make_interaction: InteractionFactory
) -> None:
    issues = (
        OwnIssue(1, "Calendar crash", "Written on GitHub"),
        filed(2, "Calendar crash", channel_id=556),
        filed(3, "Calendar crash"),
    )
    interaction = make_interaction()
    await modal_with(route, found(*issues), "Calendar crash").on_submit(interaction)
    embed, view = fresh_preview(interaction)
    assert hint_values(embed) == [f"[#3]({post_url(message_id=3)}) `Calendar crash`\n{HINT_NOTE}"]
    assert [earlier.number for earlier in view.earlier_reports] == [3]
    assert "example-repo" not in str(embed.to_dict())


async def test_no_hints_without_channel_history(
    route: TargetConfig, make_interaction: InteractionFactory
) -> None:
    search = found(filed(1, "Calendar crash"))
    interaction = make_interaction()
    interaction.permissions = discord.Permissions(read_message_history=False)
    await modal_with(route, search, "Calendar crash").on_submit(interaction)
    embed, _view = fresh_preview(interaction)
    assert hint_values(embed) == []
    search.assert_not_awaited()


# Titles are other members' text.


@pytest.mark.parametrize(
    ("title", "shown"),
    [
        ("`@everyone` hi", "'@everyone' hi"),
        ("```\nblock```", "''' block'''"),
        ("a\u200bb\u202ec\u2066d\ufeffe\u00adf", "abcdef"),
        ("a\u3164b\u2800c\ufe0fd\U000e0041e", "abcde"),
        ("a\U00016fe4b\U0001d159c\U000133fcd", "abcd"),
        ("two\r\nlines\x00\u2028here", "two lines here"),
        ("broken \ud83d surrogate", "broken surrogate"),
        ("\u200b\u3164 \u2800", ""),
        ("x" * 200, "x" * (HINT_TITLE_LIMIT - 1) + "…"),
    ],
    ids=["mention", "fence", "invisible", "blank-letters", "rare-blanks", "lines", "surrogate", "empty", "long"],
)
def test_clean_title(title: str, shown: str) -> None:
    assert clean_title(title) == shown


@pytest.mark.parametrize(
    "title",
    [
        "Crash <@7> <@&8> <#9> @everyone",
        "Crash [click](https://evil.example) https://evil.example",
        "Crash **bold** ||spoiler|| <:x:1> </help:1> <t:0>",
        "Crash `` ` `` out",
    ],
)
def test_hint_title_stays_inside_its_code_span(title: str) -> None:
    [earlier] = channel_reports([filed(41, title)], CHANNEL)
    line = hint_text([earlier]).split("\n")[0]
    assert re.fullmatch(rf"\[#41\]\({re.escape(post_url())}\) `[^`]+`", line)


def test_untitled_report_is_dropped() -> None:
    assert channel_reports([filed(1, "\u200b")], CHANNEL) == ()


async def test_longest_preview_fits_discord_limits(
    route: TargetConfig, make_interaction: InteractionFactory
) -> None:
    longest_title = "calendar crash " + "w" * 85
    issues = tuple(
        OwnIssue(
            10**9 + number,
            longest_title,
            f"Reported by `B` in Discord: https://discord.com/channels/{'1' * 20}/{CHANNEL}/{'2' * 20}",
        )
        for number in range(5)
    )
    interaction = make_interaction()
    modal = modal_with(route, found(*issues), longest_title)
    modal.answer_inputs[0]._value = "x" * 4000
    modal.answer_inputs[1]._value = "y" * 4000
    await modal.on_submit(interaction)
    embed, _view = fresh_preview(interaction)
    [value] = hint_values(embed)
    assert value.count("[#") == HINT_LIMIT
    assert len(value) <= 1024
    assert len(embed) <= 6000 - 200  # 200 spare for a Track field


async def test_titles_are_never_logged_or_in_repr(
    route: TargetConfig, make_interaction: InteractionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    issue = filed(1, "Secret title words", author="Alice")
    interaction = make_interaction()
    with caplog.at_level(logging.DEBUG, logger="issue_bot"):
        await modal_with(route, found(issue), "Secret title words").on_submit(
            interaction
        )
    _embed, view = fresh_preview(interaction)
    assert view.draft.hints
    assert_no_member_text(caplog)
    for shown in (issue, view.draft, view.draft.hints[0]):
        assert "Secret" not in repr(shown) and "Alice" not in repr(shown)


# The preview never waits on, or breaks because of, the search.


@pytest.mark.parametrize(
    ("error", "suffix"),
    [
        (GitHubError("open-issues", 500), "GitHubError stage=open-issues status=500"),
        (
            GitHubError("open-issues", 403, rate_limited=True),
            "GitHubError stage=open-issues status=403",
        ),
        (GitHubError("token", None), "GitHubError stage=token status=None"),
        (RuntimeError("Secret title words"), "RuntimeError"),
    ],
)
async def test_failed_search_shows_no_hints(
    route: TargetConfig,
    make_interaction: InteractionFactory,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    suffix: str,
) -> None:
    interaction = make_interaction()
    with caplog.at_level(logging.INFO):
        await modal_with(route, AsyncMock(side_effect=error), "Calendar crash").on_submit(
            interaction
        )
    embed, view = fresh_preview(interaction)
    assert hint_values(embed) == []
    assert view.draft.title == "Calendar crash"
    assert (
        f"could not read earlier reports for bug interaction_id=4242: {suffix}"
        in record_texts(caplog)
    )
    assert_no_member_text(caplog)


async def test_odd_search_answer_shows_no_hints(
    route: TargetConfig, make_interaction: InteractionFactory
) -> None:
    interaction = make_interaction()
    await modal_with(route, AsyncMock(return_value=None), "Calendar crash").on_submit(interaction)
    assert hint_values(fresh_preview(interaction)[0]) == []


async def test_no_hints_without_a_search(
    route: TargetConfig, make_interaction: InteractionFactory
) -> None:
    interaction = make_interaction()
    await modal_with(route, None, "Calendar crash").on_submit(interaction)
    assert hint_values(fresh_preview(interaction)[0]) == []


async def test_search_and_track_lookup_share_one_time_limit(
    project_route: TargetConfig,
    make_interaction: InteractionFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr("issue_bot.intake.FILING_CHECK_TIMEOUT", 0.3)

    async def never(target: TargetConfig) -> Any:
        await asyncio.Event().wait()

    route = replace(project_route, project=replace(PROJECT, track_field="Track"))
    interaction = make_interaction()
    loop = asyncio.get_running_loop()
    started = loop.time()
    with caplog.at_level(logging.WARNING):
        await modal_with(route, never, "Calendar crash", track_lookup=never).on_submit(interaction)
    assert 0.25 < loop.time() - started < 0.55  # one limit, not two in a row
    assert hint_values(fresh_preview(interaction)[0]) == []
    assert (
        "could not read earlier reports for bug interaction_id=4242: timeout"
        in record_texts(caplog)
    )


async def test_bot_hands_the_search_to_the_form(
    config: Config, make_interaction: InteractionFactory
) -> None:
    search = AsyncMock()
    bot = IssueBot(config, report_search=search)
    interaction = make_interaction()
    command = bot.tree.get_command("bug", guild=discord.Object(id=config.guild_id))
    assert isinstance(command, discord.app_commands.Command)
    await command.callback(interaction)
    assert interaction.response.send_modal.await_args.args[0].report_search is search


# Edit and the preview's other buttons.


@pytest.mark.parametrize(
    ("new_title", "numbers"),
    [("Export chores to CSV", ["#2"]), ("Something else entirely", [])],
)
async def test_edit_compares_again_without_asking_github(
    route: TargetConfig, make_interaction: InteractionFactory, new_title: str, numbers: list[str]
) -> None:
    search = found(filed(1, "Calendar crash"), filed(2, "CSV export of chores"))
    interaction = make_interaction()
    await modal_with(route, search, "Calendar crash").on_submit(interaction)
    _embed, view = fresh_preview(interaction)
    edit = make_interaction()
    await modal_with(route, None, new_title, preview=view).on_submit(edit)
    embed = edit.response.edit_message.await_args.kwargs["embed"]
    assert re.findall(r"#\d+", " ".join(hint_values(embed))) == numbers
    search.assert_awaited_once()


async def test_band_press_keeps_the_hints(
    route: TargetConfig, make_interaction: InteractionFactory
) -> None:
    interaction = make_interaction()
    search = found(filed(1, "Calendar crash"))
    await modal_with(route, search, "Calendar crash").on_submit(interaction)
    embed, view = fresh_preview(interaction)
    press = make_interaction()
    await view.l_button.callback(press)
    pressed = press.response.edit_message.await_args.kwargs["embed"]
    assert hint_values(pressed) == hint_values(embed) != []


async def test_edit_checks_the_channel_history_permission_again(
    route: TargetConfig, make_interaction: InteractionFactory
) -> None:
    interaction = make_interaction()
    await modal_with(route, found(filed(1, "Calendar crash")), "Calendar crash").on_submit(
        interaction
    )
    _embed, view = fresh_preview(interaction)
    edit = make_interaction()
    edit.permissions = discord.Permissions(read_message_history=False)
    await modal_with(route, None, "Calendar crash", preview=view).on_submit(edit)
    assert hint_values(edit.response.edit_message.await_args.kwargs["embed"]) == []


@pytest.mark.parametrize("ending", ["file", "second-file", "expiry"])
async def test_closed_preview_drops_only_the_hints(
    route: TargetConfig, make_interaction: InteractionFactory, ending: str
) -> None:
    """"Don't press File" is false once the report is filed or the preview has expired."""
    interaction = make_interaction()
    await modal_with(route, found(filed(1, "Calendar crash")), "Calendar crash").on_submit(
        interaction
    )
    embed, view = fresh_preview(interaction)
    press = make_interaction()
    if ending == "expiry":
        await view.on_timeout()
        closed = interaction.edit_original_response.await_args.kwargs["embed"]
    else:
        view.report.filed = ending == "second-file"
        await view.file_button.callback(press)
        closed = press.response.edit_message.await_args.kwargs["embed"]
    kept = [field for field in embed.to_dict()["fields"] if field["name"] != HINT_FIELD]
    assert closed.to_dict() == {**embed.to_dict(), "fields": kept}


async def test_counts_are_logged(
    route: TargetConfig, make_interaction: InteractionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    search = found(
        filed(1, "Secret title words"),
        filed(2, "Weekly summary"),
        filed(3, "Secret title words", channel_id=556),
        read=57,
    )
    with caplog.at_level(logging.INFO):
        await modal_with(route, search, "Secret title words").on_submit(make_interaction())
    assert (
        "earlier reports for bug interaction_id=4242: read 57 open issues,"
        " 3 by this bot, 2 from this channel, 1 shown" in record_texts(caplog)
    )
    assert_no_member_text(caplog)


def test_note_says_what_to_do_either_way() -> None:
    assert "don't press **File**" in HINT_NOTE
    assert HINT_NOTE.endswith("If not, press **File** as usual.")


# The GitHub read.


@pytest.fixture
def make_client(github_private_key: rsa.RSAPrivateKey) -> Callable[..., GitHubClient]:
    def factory(*replies: object) -> GitHubClient:
        token = (201, {"token": "ghs_secret_token", "expires_at": "2026-10-18T13:00:00Z"}, {})
        return GitHubClient(
            333,
            444,
            github_private_key,
            transport=AsyncMock(side_effect=[token, *replies]),
            clock=lambda: 1_000_000.0,
            sleep=AsyncMock(),
        )

    return factory


def node(number: object = 1, **changes: object) -> dict[str, object]:
    """One issue this App wrote and nobody renamed, as OPEN_ISSUES_QUERY returns it."""
    return {
        "number": number,
        "title": "Calendar crash",
        "body": "B",
        "viewerDidAuthor": True,
        "history": {"nodes": []},
        **changes,
    }


def renamed_from(title: object) -> dict[str, object]:
    return {"nodes": [{"previousTitle": title}]}


def reply(*nodes: object) -> tuple[int, object, dict[str, str]]:
    return 200, {"data": {"repository": {"issues": {"nodes": list(nodes)}}}}, {}


async def test_open_issues_reads_only_the_routes_repo_and_keeps_its_own(
    make_client: Callable[..., GitHubClient], route: TargetConfig
) -> None:
    client = make_client(
        reply(
            node(6),
            node(5, viewerDidAuthor=False),  # a person, or another App
            node(4, viewerDidAuthor=None),
            node(3, body=None),
            node(True),
            node(2, title=None),
            node(1, history=None),
            None,
        )
    )
    assert await client.open_issues(route) == OpenIssues(8, (OwnIssue(6, "Calendar crash", "B"),))
    method, url, _headers, payload = client._transport.call_args.args
    assert (method, url) == ("POST", GRAPHQL_URL)
    assert payload == {
        "query": OPEN_ISSUES_QUERY,
        "variables": {"owner": "example-org", "name": "example-repo", "limit": 100},
    }


async def test_only_the_title_as_filed_is_read(
    make_client: Callable[..., GitHubClient], route: TargetConfig
) -> None:
    private = "Login crash: session token in URL, customer Acme"
    client = make_client(
        reply(
            node(3, title=private, history=renamed_from("Login crash")),
            node(2, title=private, history={"nodes": [{}]}),
            node(1, title=private, history=renamed_from(None)),
            node(1, title=private, history={"nodes": [None]}),
        )
    )
    assert (await client.open_issues(route)).own == (OwnIssue(3, "Login crash", "B"),)


@pytest.mark.parametrize(("typed", "hinted"), [("Login crash", True), ("Session token Acme", False)])
async def test_renamed_issue_never_shows_or_reveals_its_new_title(
    make_client: Callable[..., GitHubClient],
    route: TargetConfig,
    make_interaction: InteractionFactory,
    typed: str,
    hinted: bool,
) -> None:
    client = make_client(
        reply(
            node(
                41,
                title="Login crash: session token in URL, customer Acme",
                body=render_body("Bob", post_url(), ()),
                history=renamed_from("Login crash"),
            )
        )
    )
    interaction = make_interaction()
    await modal_with(route, client.open_issues, typed).on_submit(interaction)
    embed, _view = fresh_preview(interaction)
    expected = [f"[#41]({post_url()}) `Login crash`\n{HINT_NOTE}"] if hinted else []
    assert hint_values(embed) == expected


@pytest.mark.parametrize(
    ("replies", "status"),
    [
        ([(200, {"data": {"repository": None}}, {})], 200),
        ([(200, {"errors": [{"message": "Secret title words"}]}, {})], 200),
        ([(404, None, {})], 404),
        ([(500, None, {})] * MAX_ATTEMPTS, 500),
        ([(429, None, {"retry-after": "3600"})], 429),
        ([TimeoutError()] * MAX_ATTEMPTS, None),
    ],
)
async def test_open_issues_failure_is_a_github_error(
    make_client: Callable[..., GitHubClient],
    route: TargetConfig,
    replies: list[object],
    status: int | None,
) -> None:
    with pytest.raises(GitHubError) as exc_info:
        await make_client(*replies).open_issues(route)
    assert (exc_info.value.stage, exc_info.value.status) == ("open-issues", status)


async def test_reporters_words_never_reach_github(
    make_client: Callable[..., GitHubClient],
    route: TargetConfig,
    make_interaction: InteractionFactory,
) -> None:
    client = make_client(reply())
    title = 'crash" repo:other-org/secret OR org:other-org is:closed'
    await modal_with(route, client.open_issues, title).on_submit(make_interaction())
    assert client._transport.await_count == 2
    for recorded in client._transport.call_args_list:
        assert "secret" not in str(recorded.args[3]) and "other-org" not in str(recorded.args[3])


def test_the_query_asks_for_the_first_rename_and_for_transfers() -> None:
    """A title renamed to something private stays private only while the query asks for exactly this.

    The oldest rename holds the title as filed, and a transferred issue may have lost it.
    """
    history = OPEN_ISSUES_QUERY.split("history: timelineItems(")[1].split(")")[0]
    assert history == "first: 1, itemTypes: [RENAMED_TITLE_EVENT, TRANSFERRED_EVENT]"
    assert "previousTitle" in OPEN_ISSUES_QUERY and "currentTitle" not in OPEN_ISSUES_QUERY
