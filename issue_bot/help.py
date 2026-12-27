"""The ``/help`` command: a private explanation of how to file a report.

The command list, the complexity bands and the preview's time limit are read from the code
that defines them, so the text follows a change to any of them. The button and field names
are checked against the real preview by ``tests/test_help.py``.
"""

import logging
from collections.abc import Mapping, Sequence

import discord
from discord import app_commands

from issue_bot.complexity import Complexity
from issue_bot.config import TargetConfig, UnroutedCommands
from issue_bot.intake import NO_MENTIONS, PREVIEW_TIMEOUT, TRACK_FIELD

logger = logging.getLogger(__name__)

HELP_COMMAND = "help"
HELP_DESCRIPTION = "How to file a report with this bot (only you see the answer)"
HELP_CHANNEL_LIMIT = 10  # Channels named outside the routes; keeps the text under 2000 characters.

HELP_HERE = "You can file a report from this channel."
HELP_ELSEWHERE = "You can't file a report from here. Go to {channels} first."
HELP_NO_CHANNEL = (
    "You can't file a report from here, and this server has no report channel that you can see."
    " Ask a moderator where reports go."
)
HELP_TRACK = (
    f"- **{TRACK_FIELD}**, if you see that menu, sorts the report on the project's roadmap."
    " It may already be filled in. If you're not sure, leave it as it is.\n"
)
HELP_TEXT = """\
**How to file a report**
{where}

Type one of these commands in the message box, pick it from the list that pops up, then send it:
{commands}

A GitHub issue is a ticket on the project's work list. You don't need a GitHub account.

**What happens next**
1. A form opens. Give your report a title, answer the questions and submit it.
2. You get a preview that only you can see. Nothing is filed yet.
- **Edit** lets you change what you wrote.
- {bands} say how big the job looks, from smallest to biggest. One is already picked for you. If you're not sure, leave it.
{track}- **File** sends your report. Press it within {minutes} minutes, or the preview expires and nothing is filed.
3. The bot posts your title and your name in the channel, where others can see them. Your full report goes to GitHub with your display name on it.
4. The bot opens a thread under that post and puts the link to your GitHub issue there. If filing fails, it says so there, with a **Retry** button."""


def _either(items: Sequence[str], word: str) -> str:
    """Join ``items`` as a plain list: ``a``, ``a or b``, ``a, b or c``."""
    if len(items) == 1:
        return items[0]
    return f"{', '.join(items[:-1])} {word} {items[-1]}"


def help_text(commands: Sequence[app_commands.Command], where: str, *, track: bool) -> str:
    """Return the help text for the report ``commands``, opening with the line ``where``.

    ``track`` adds the line on the preview's Track menu.
    """
    return HELP_TEXT.format(
        where=where,
        commands="\n".join(f"- `/{command.name}`: {command.description}" for command in commands),
        bands=_either([f"**{band}**" for band in Complexity], "and"),
        track=HELP_TRACK if track else "",
        minutes=PREVIEW_TIMEOUT // 60,
    )


def _elsewhere(interaction: discord.Interaction, routes: Mapping[int, TargetConfig]) -> str:
    """Return the opening line outside the routes: the intake channels this member can see.

    A channel the member can't see is left out and not hinted at.
    """
    guild = interaction.guild
    channels = [guild.get_channel(channel_id) for channel_id in routes] if guild else []
    mentions = [
        channel.mention
        for channel in channels
        if channel is not None and channel.permissions_for(interaction.user).view_channel
    ]
    if not mentions:
        return HELP_NO_CHANNEL
    return HELP_ELSEWHERE.format(channels=_either(mentions[:HELP_CHANNEL_LIMIT], "or"))


def help_command(
    commands: Sequence[app_commands.Command],
    routes: Mapping[int, TargetConfig],
    unrouted: UnroutedCommands,
) -> app_commands.Command:
    """Return ``/help``, which privately explains the report ``commands``.

    Outside the routes it names the intake channels the member can see or, with
    ``UnroutedCommands.IGNORE``, stays silent like the report commands. It never calls GitHub.
    """

    async def show_help(interaction: discord.Interaction) -> None:
        target = routes.get(interaction.channel_id)
        if target is None and unrouted is UnroutedCommands.IGNORE:
            # Another instance on this bot token may own the channel; any reply here would race it.
            logger.info(
                "ignored help outside this instance's routes interaction_id=%s channel_id=%s",
                interaction.id,
                interaction.channel_id,
            )
            return
        if target is None:
            text = help_text(commands, _elsewhere(interaction, routes), track=False)
        else:
            track = target.project is not None and bool(target.project.track_field)
            text = help_text(commands, HELP_HERE, track=track)
        await interaction.response.send_message(
            text, ephemeral=True, allowed_mentions=NO_MENTIONS
        )

    return app_commands.Command(
        name=HELP_COMMAND, description=HELP_DESCRIPTION, callback=show_help
    )
