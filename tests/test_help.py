import logging
import re
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord
import pytest
from discord import app_commands

from issue_bot.bot import IssueBot, RetryView
from issue_bot.complexity import Complexity
from issue_bot.config import (
    MAX_TYPES,
    RESERVED_TYPE_NAMES,
    TYPE_DESCRIPTION_LIMIT,
    Config,
    UnroutedCommands,
)
from issue_bot.help import (
    HELP_CHANNEL_LIMIT,
    HELP_COMMAND,
    HELP_DESCRIPTION,
    HELP_HERE,
    HELP_NO_CHANNEL,
    HELP_TEXT,
    HELP_TRACK,
    help_command,
)
from issue_bot.intake import NO_MENTIONS, PREVIEW_REPLY, TRACK_FIELD, Draft, PreviewView
from issue_bot.issue_type import BUG, DEFAULT_TYPES, IssueType
from tests.conftest import PROJECT, InteractionFactory, record_texts

MESSAGE_LIMIT = 2000  # Discord's maximum message content.
TRACK_PROJECT = replace(PROJECT, track_field="Track")


def fake_guild(visible: dict[int, bool]) -> SimpleNamespace:
    """A guild whose channels (id to "this member can see it") are the only ones cached."""

    def channel(channel_id: int, can_view: bool) -> SimpleNamespace:
        return SimpleNamespace(
            mention=f"<#{channel_id}>",
            permissions_for=Mock(return_value=SimpleNamespace(view_channel=can_view)),
        )

    channels = {channel_id: channel(channel_id, can) for channel_id, can in visible.items()}
    return SimpleNamespace(get_channel=channels.get)


def bot_command(config: Config) -> app_commands.Command:
    command = IssueBot(config).tree.get_command(HELP_COMMAND, guild=discord.Object(111))
    assert isinstance(command, app_commands.Command)
    return command


def with_track(config: Config) -> Config:
    routes = {key: replace(item, project=TRACK_PROJECT) for key, item in config.routes.items()}
    return replace(config, routes=routes)


async def shown(
    config: Config,
    make_interaction: InteractionFactory,
    *,
    channel_id: int = 555,
    visible: dict[int, bool] | None = None,
) -> str:
    """Run the real ``/help`` and return its text, checking that it is private and pings nobody."""
    interaction = make_interaction(channel_id=channel_id)
    interaction.guild = fake_guild(visible or {})
    await bot_command(config).callback(interaction)
    interaction.response.send_message.assert_awaited_once()
    call = interaction.response.send_message.await_args
    assert call.kwargs == {"ephemeral": True, "allowed_mentions": NO_MENTIONS}
    interaction.channel.send.assert_not_awaited()
    interaction.response.send_modal.assert_not_awaited()
    return call.args[0]


async def test_help_lists_exactly_the_report_commands(
    config: Config, make_interaction: InteractionFactory
) -> None:
    text = await shown(config, make_interaction)
    registered = IssueBot(config).tree.get_commands(guild=discord.Object(111))
    listed = re.findall(r"^- `/(\S+)`: (.+)$", text, flags=re.MULTILINE)
    assert listed == [
        (command.name, command.description)
        for command in registered
        if command.name != HELP_COMMAND
    ]
    assert [name for name, _ in listed] == [str(issue_type) for issue_type in DEFAULT_TYPES]


async def test_help_names_exactly_the_preview_and_retry_controls(
    config: Config, make_interaction: InteractionFactory
) -> None:
    config = with_track(config)
    draft = Draft("Fix it", (), Complexity.S, Complexity.S, False)
    route = next(iter(config.routes.values()))
    view = PreviewView(BUG, route, AsyncMock(), draft, make_interaction(), ("A",))
    retry = RetryView(AsyncMock(), BUG)
    buttons = {
        item.label
        for item in (*view.children, *retry.children)
        if isinstance(item, discord.ui.Button)
    }
    text = await shown(config, make_interaction)
    named = set(re.findall(r"\*\*(.+?)\*\*", text))
    assert named - {"How to file a report", "What happens next"} == buttons | {TRACK_FIELD}
    minutes = re.search(r"within (\d+) minutes", text)
    assert minutes and f"expires in {minutes[1]} minutes" in PREVIEW_REPLY
    assert view.timeout == int(minutes[1]) * 60


async def test_help_mentions_track_only_where_the_preview_has_it(
    config: Config, project_config: Config, make_interaction: InteractionFactory
) -> None:
    assert TRACK_FIELD not in await shown(config, make_interaction)
    assert TRACK_FIELD not in await shown(project_config, make_interaction)
    assert f"**{TRACK_FIELD}**" in await shown(with_track(config), make_interaction)


def test_help_fits_a_prefilled_track_and_a_phone() -> None:
    """A route's default can fill Track before the member sees it, and a phone has no Enter key."""
    assert "empty" not in HELP_TRACK
    assert "already be filled in" in HELP_TRACK
    assert "Enter" not in HELP_TEXT


async def test_help_leaks_no_settings(
    two_route_config: Config, make_interaction: InteractionFactory
) -> None:
    visible = {555: False, 556: True}
    config = with_track(two_route_config)
    texts = [
        await shown(config, make_interaction, visible=visible),
        await shown(config, make_interaction, channel_id=557, visible=visible),
    ]
    for text in texts:
        for secret in ("example-", "222", "223", "Intake", "111", "Todo", "Status", "<#555>"):
            assert secret not in text
        assert "intake" not in text


async def test_help_in_a_route_says_here(
    config: Config, make_interaction: InteractionFactory
) -> None:
    text = await shown(config, make_interaction, visible={555: True})
    assert HELP_HERE in text
    assert "<#" not in text


@pytest.mark.parametrize(
    ("visible", "where"),
    [
        ({555: True, 556: True}, "Go to <#555> or <#556> first."),
        ({555: False, 556: True}, "Go to <#556> first."),
        ({556: True}, "Go to <#556> first."),
        ({555: False, 556: False}, HELP_NO_CHANNEL),
        ({}, HELP_NO_CHANNEL),
    ],
    ids=["both", "one-hidden", "one-not-cached", "all-hidden", "none-cached"],
)
async def test_help_outside_the_routes_names_only_visible_channels(
    two_route_config: Config,
    make_interaction: InteractionFactory,
    visible: dict[int, bool],
    where: str,
) -> None:
    text = await shown(two_route_config, make_interaction, channel_id=557, visible=visible)
    assert where in text
    assert HELP_HERE not in text
    assert text.count("<#") == where.count("<#")


async def test_help_outside_the_routes_checks_the_member_who_asked(
    config: Config, make_interaction: InteractionFactory
) -> None:
    interaction = make_interaction(channel_id=557)
    interaction.guild = fake_guild({555: True})
    await bot_command(config).callback(interaction)
    channel = interaction.guild.get_channel(555)
    channel.permissions_for.assert_called_once_with(interaction.user)


async def test_help_ignore_mode_is_silent_outside_the_routes_only(
    config: Config, make_interaction: InteractionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    config = replace(config, unrouted=UnroutedCommands.IGNORE)
    interaction = make_interaction(channel_id=557)
    with caplog.at_level(logging.INFO):
        await bot_command(config).callback(interaction)
    interaction.response.send_message.assert_not_awaited()
    interaction.response.defer.assert_not_awaited()
    assert (
        "ignored help outside this instance's routes interaction_id=4242 channel_id=557"
        in record_texts(caplog)
    )
    assert HELP_HERE in await shown(config, make_interaction)


async def test_help_answers_when_github_is_down(
    config: Config, make_interaction: InteractionFactory
) -> None:
    check = AsyncMock(side_effect=RuntimeError("down"))
    bot = IssueBot(config, filing_check=check)
    interaction = make_interaction()
    await bot.tree.get_command(HELP_COMMAND, guild=discord.Object(111)).callback(interaction)
    interaction.response.send_message.assert_awaited_once()
    check.assert_not_awaited()


async def test_help_fits_discord_limits(
    config: Config, make_interaction: InteractionFactory
) -> None:
    assert len(HELP_DESCRIPTION) <= 100
    assert len(await shown(with_track(config), make_interaction)) <= MESSAGE_LIMIT
    # Many routes with the longest ids Discord could send: the channel list is capped.
    route = next(iter(config.routes.values()))
    ids = [2**64 - 1 - index for index in range(50)]
    many = replace(config, routes={key: replace(route, channel_id=key) for key in ids})
    text = await shown(
        many, make_interaction, channel_id=557, visible=dict.fromkeys(ids, True)
    )
    assert len(text) <= MESSAGE_LIMIT
    assert text.count("<#") == HELP_CHANNEL_LIMIT


async def test_help_fits_the_largest_type_set(
    config: Config, make_interaction: InteractionFactory
) -> None:
    """The most types, with the longest names and descriptions, beside the longest opening line."""
    types = tuple(
        IssueType(f"{n}" * 32, "x" * TYPE_DESCRIPTION_LIMIT, Complexity.S)
        for n in range(MAX_TYPES)
    )
    source = next(iter(config.routes.values()))
    route = replace(
        source,
        labels=dict.fromkeys(types, "bug"),
        questions=dict.fromkeys(types, source.questions[BUG]),
        project=TRACK_PROJECT,
    )
    ids = [2**64 - 1 - index for index in range(HELP_CHANNEL_LIMIT)]
    routes = {key: replace(route, channel_id=key) for key in (555, *ids)}
    config = replace(config, types=types, routes=routes)
    for channel_id in (555, 557):
        text = await shown(
            config, make_interaction, channel_id=channel_id, visible=dict.fromkeys(ids, True)
        )
        assert text.count("- `/") == MAX_TYPES
        assert len(text) <= MESSAGE_LIMIT


def test_help_is_a_reserved_type_name() -> None:
    assert HELP_COMMAND in RESERVED_TYPE_NAMES


def test_help_payload_is_the_same_for_every_instance(
    config: Config, two_route_config: Config
) -> None:
    other = replace(with_track(two_route_config), unrouted=UnroutedCommands.IGNORE)
    payloads = []
    for item in (config, other):
        bot = IssueBot(item)
        command = bot.tree.get_command(HELP_COMMAND, guild=discord.Object(111))
        payloads.append(command.to_dict(bot.tree))
    assert payloads[0] == payloads[1]


async def test_help_lists_a_command_it_was_never_written_for(
    config: Config, make_interaction: InteractionFactory
) -> None:
    async def report(interaction: discord.Interaction) -> None: ...

    extra = app_commands.Command(name="chore", description="Report a chore", callback=report)
    interaction = make_interaction()
    await help_command([extra], config.routes, config.unrouted).callback(interaction)
    text = interaction.response.send_message.await_args.args[0]
    assert "- `/chore`: Report a chore" in text
    assert "/bug" not in text
