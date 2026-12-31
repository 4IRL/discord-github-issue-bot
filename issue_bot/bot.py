"""The Discord client: registers the intake and help commands and hands each report to a hook."""

import asyncio
import logging
import sys
from collections.abc import Awaitable, Callable
from typing import Any

import aiohttp
import discord
from discord import app_commands

from issue_bot.config import Config, TargetConfig
from issue_bot.github import GitHubClient, GitHubError, ProjectFields
from issue_bot.handler import IssueCandidate
from issue_bot.help import help_command
from issue_bot.intake import (
    NO_MENTIONS,
    TRACK_OPTION_LIMIT,
    CandidateHook,
    FilingCheck,
    ReportSearch,
    TrackLookup,
    discord_error_fields,
    intake_command,
    report_error,
)
from issue_bot.issue_type import IssueType
from issue_bot.issues import file_candidate, place_on_roadmap
from issue_bot.threads import FILING_ERROR_REPLY, filed_reply, open_thread, thread_name

logger = logging.getLogger(__name__)

FILING_ATTEMPTS = 2  # file_candidate runs; the re-run is a re-filing (DD-4, DD-6)
FILING_RETRY_DELAY = 2.0  # seconds
POST_ATTEMPTS = 3
POST_BACKOFF = 1.0  # seconds, doubled per attempt
RETRY_TIMEOUT = 24 * 60 * 60  # seconds; the Retry button lives a day, in memory only (DD-1)
# Fixed text: it carries no member text and no GitHub response text.
RETRY_ALREADY_REPLY = "This report is already being retried."
RETRYING_REPLY = "Retrying…"

ProjectCheck = Callable[[TargetConfig], Awaitable[ProjectFields]]


def build_intents() -> discord.Intents:
    """Least-privilege intents: guilds only (slash commands and modals need no intent)."""
    intents = discord.Intents.none()
    intents.guilds = True
    return intents


def channel_problems(channel: Any, route: TargetConfig, guild_id: int) -> list[str]:
    """Describe how a route's resolved intake channel differs from its configuration."""
    if channel is None:
        return [f"channel {route.channel_id} not found or not visible to the bot"]
    guild = getattr(channel, "guild", None)
    if guild is None:
        return [f"channel {channel.id} is not in a guild, expected guild {guild_id}"]
    problems: list[str] = []
    if guild.id != guild_id:
        problems.append(f"channel {channel.id} is in guild {guild.id}, expected {guild_id}")
    if channel.name != route.channel_name:
        problems.append(f"channel {channel.id} name is {channel.name!r}, expected {route.channel_name!r}")
    actual = channel.category.name if channel.category else None
    if actual != route.category:
        problems.append(f"channel {channel.id} category is {actual!r}, expected {route.category!r}")
    return problems


async def open_issue_thread(message: discord.Message, candidate: IssueCandidate) -> None:
    """Default hook: open the issue's thread and log ids and the message URL only.

    Never logs member text or names.
    """
    thread = await open_thread(message, thread_name(candidate.title))
    logger.info(
        "captured %s message_id=%s (%s) thread_id=%s",
        candidate.type,
        candidate.message_id,
        candidate.message_url,
        thread.id if thread else None,
    )


async def _post_outcome(
    message: discord.Message,
    thread: discord.Thread | None,
    text: str,
    what: str,
    *,
    view: discord.ui.View | None = None,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> discord.Message | None:
    """Post in the thread, else as a reply to the summary, and return the sent message.

    Retries a Discord server error, an ``aiohttp.ClientError`` or a ``TimeoutError`` up to
    ``POST_ATTEMPTS`` times with doubling backoff (discord.py already retries 429s itself). A
    failed send may still have landed, so a retry can post the message twice (accepted risk:
    a duplicate bot message, never a duplicate issue).
    Returns None when the post failed, after logging the failure by type, status and code only.
    """
    send_kwargs: dict[str, Any] = {"allowed_mentions": NO_MENTIONS, "suppress_embeds": True}
    if view is not None:
        send_kwargs["view"] = view
    for attempt in range(1, POST_ATTEMPTS + 1):
        try:
            if thread is not None:
                return await thread.send(text, **send_kwargs)
            return await message.reply(text, **send_kwargs)
        except (discord.DiscordServerError, aiohttp.ClientError, TimeoutError) as exc:
            if attempt < POST_ATTEMPTS:
                await sleep(POST_BACKOFF * 2 ** (attempt - 1))
                continue
            failure: Exception = exc
        except discord.HTTPException as exc:
            failure = exc
        status, code = discord_error_fields(failure)
        logger.error(
            "could not send %s for message_id=%s thread_id=%s: %s status=%s code=%s",
            what,
            message.id,
            thread.id if thread else None,
            type(failure).__name__,
            status,
            code,
        )
        return None
    raise AssertionError("unreachable: the last attempt returns")


class RetryView(discord.ui.View):
    """The **Retry** button on a filing-error post: re-runs filing once, as a re-filing.

    Any member may press it (DD-2; re-filing is idempotent through ``file_candidate``). It lives
    ``RETRY_TIMEOUT`` seconds in memory only, so it is dead after a restart (DD-1). Each view
    files at most once; a failed re-filing posts a new error post with a new view.
    """

    def __init__(self, retry: Callable[[], Awaitable[None]], issue_type: IssueType) -> None:
        super().__init__(timeout=RETRY_TIMEOUT)
        self._retry = retry
        self.issue_type = issue_type
        self.pressed = False
        self.message: discord.Message | None = None

    @discord.ui.button(label="Retry", style=discord.ButtonStyle.primary)
    async def retry_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        if self.pressed:
            await interaction.response.send_message(RETRY_ALREADY_REPLY, ephemeral=True)
            return
        # No await before this: each click runs as its own task, so this guard files once (F12).
        self.pressed = True
        self.stop()
        await interaction.response.edit_message(content=RETRYING_REPLY, view=None)
        await self._retry()

    async def on_timeout(self) -> None:
        """Remove the expired button from the error post; a failed edit is logged and swallowed."""
        if self.message is None:
            return
        try:
            await self.message.edit(view=None)
        except discord.HTTPException as exc:
            logger.error(
                "could not remove %s retry button message_id=%s: %s status=%s code=%s",
                self.issue_type,
                self.message.id,
                type(exc).__name__,
                exc.status,
                exc.code,
            )
        except Exception as exc:
            # A network or timeout failure must not reach asyncio's traceback log.
            logger.error(
                "could not remove %s retry button message_id=%s: %s",
                self.issue_type,
                self.message.id,
                type(exc).__name__,
            )

    async def on_error(
        self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item, /
    ) -> None:
        """Replace discord.py's default, which logs the traceback (it can quote member text)."""
        await report_error(interaction, error, self.issue_type, "retry")


def filing_hook(
    github: GitHubClient, *, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
) -> CandidateHook:
    """Return the production hook: open the issue's thread, then file the issue on GitHub.

    The issue is filed even when the thread could not be opened. A transient ``GitHubError``
    re-runs filing once, as a re-filing (lookup first, fail-closed), after
    ``FILING_RETRY_DELAY``. On success it posts ``filed_reply``; on a final ``GitHubError`` it
    posts the fixed ``FILING_ERROR_REPLY``, in the thread or, with no thread, as a reply to the
    summary message. That error post carries a **Retry** button (``RetryView``) that re-runs
    filing once, as a re-filing; a failed re-filing posts a new error post with a new button.
    A route with a Project also gets the roadmap step after filing (``place_on_roadmap``); its
    failure is a WARNING and a note in the link message, never a filing error. It never logs member text or GitHub response text: only the type, ids, URLs,
    error type, stage and status.
    """

    async def attempt(
        message: discord.Message,
        candidate: IssueCandidate,
        thread: discord.Thread | None,
        *,
        refiling: bool,
    ) -> None:
        thread_id = thread.id if thread else None
        for run in range(1, FILING_ATTEMPTS + 1):
            try:
                issue = await file_candidate(github, candidate, refiling=refiling or run > 1)
            except GitHubError as exc:
                if exc.transient and run < FILING_ATTEMPTS:
                    logger.warning(
                        "retrying filing %s message_id=%s after %s stage=%s status=%s",
                        candidate.type,
                        candidate.message_id,
                        type(exc).__name__,
                        exc.stage,
                        exc.status,
                    )
                    await sleep(FILING_RETRY_DELAY)
                    continue
                logger.error(
                    "could not file %s message_id=%s (%s) thread_id=%s: %s stage=%s status=%s",
                    candidate.type,
                    candidate.message_id,
                    candidate.message_url,
                    thread_id,
                    type(exc).__name__,
                    exc.stage,
                    exc.status,
                )
                view = RetryView(
                    lambda: attempt(message, candidate, thread, refiling=True), candidate.type
                )
                sent = await _post_outcome(
                    message, thread, FILING_ERROR_REPLY, "filing error", view=view, sleep=sleep
                )
                view.message = sent
                if sent is None:
                    view.stop()
                return
            logger.info(
                "filed %s message_id=%s (%s) thread_id=%s issue=%s",
                candidate.type,
                candidate.message_id,
                candidate.message_url,
                thread_id,
                issue.html_url,
            )
            roadmap = await place_on_roadmap(github, candidate, issue)
            await _post_outcome(
                message,
                thread,
                filed_reply(issue, candidate.title, candidate.complexity, roadmap),
                "issue link",
                sleep=sleep,
            )
            return

    async def file_and_report(message: discord.Message, candidate: IssueCandidate) -> None:
        thread = await open_thread(message, thread_name(candidate.title))
        await attempt(message, candidate, thread, refiling=False)

    return file_and_report


class IntakeTree(app_commands.CommandTree):
    """The bot's command tree, with a privacy-safe error handler."""

    async def on_error(
        self, interaction: discord.Interaction, error: app_commands.AppCommandError, /
    ) -> None:
        """Replace discord.py's default traceback log, which can quote member text.

        Logs the exception type, the command name, the interaction id and a Discord API
        error's status and code only; never the traceback or the interaction's repr.
        """
        cause = error.original if isinstance(error, app_commands.CommandInvokeError) else error
        status, code = discord_error_fields(cause)
        logger.error(
            "unhandled %s in %s interaction_id=%s status=%s code=%s",
            type(cause).__name__,
            f"command {interaction.command.name}" if interaction.command else "command tree",
            interaction.id,
            status,
            code,
        )


class IssueBot(discord.Client):
    """Registers one command per issue type, plus ``/help``, in the configured guild.

    A report is posted as a public summary message in the route's intake channel once its
    reporter presses **File** on the private preview, and that message and its candidate go to
    ``on_candidate`` (default: open its thread).
    ``filing_check``, when set, guards each command before its modal opens and runs once
    at startup. ``project_check``, when set, runs once at startup for each route with a
    ``project``, after that route's access check, and warns when its Track field has more
    options than the preview can show. ``track_lookup``, when set, reads a route's Track
    options for the private preview (only on a route whose ``project`` has ``track_field``).
    ``report_search``, when set, reads a route's open issues for the preview's duplicate hints.
    Production wires ``filing_hook`` as ``on_candidate``, ``GitHubClient.check_access`` as
    ``filing_check``, ``GitHubClient.project_fields`` as ``project_check``,
    ``GitHubClient.track_options`` as ``track_lookup`` and ``GitHubClient.open_issues`` as
    ``report_search`` in ``__main__``.
    """

    def __init__(
        self,
        config: Config,
        on_candidate: CandidateHook = open_issue_thread,
        filing_check: FilingCheck | None = None,
        project_check: ProjectCheck | None = None,
        track_lookup: TrackLookup | None = None,
        report_search: ReportSearch | None = None,
    ) -> None:
        super().__init__(intents=build_intents())
        self.config = config
        self.on_candidate = on_candidate
        self.filing_check = filing_check
        self.project_check = project_check
        self.track_lookup = track_lookup
        self.report_search = report_search
        self._startup_checked: bool = False
        self.tree = IntakeTree(self)
        self._guild = discord.Object(id=config.guild_id)
        report_commands = [
            intake_command(
                issue_type,
                config.routes,
                config.unrouted,
                self.on_candidate,
                self.filing_check,
                track_lookup=self.track_lookup,
                report_search=self.report_search,
            )
            for issue_type in config.types
        ]
        # Help describes the very commands registered here, so it can't list others.
        help_ = help_command(report_commands, config.routes, config.unrouted)
        for command in (*report_commands, help_):
            # Always pass guild=: without it the command would be global.
            self.tree.add_command(command, guild=self._guild)

    async def setup_hook(self) -> None:
        """Sync the commands to the guild, then check GitHub access and each route's Project.

        login() calls this once per process, unlike on_ready. A failed sync, access or Project check
        is logged and the bot still runs: commands from an earlier sync keep working, and
        the per-command check still guards members.
        """
        # Instances sharing a token must log the same line: the last one to sync wins.
        logger.info(
            "report commands: %s", ", ".join(f"/{issue_type}" for issue_type in self.config.types)
        )
        await self._sync_commands()
        await self._check_github_access()

    async def _sync_commands(self) -> None:
        try:
            synced = await self.tree.sync(guild=self._guild)
        except discord.HTTPException as exc:
            logger.error(
                "could not sync commands to guild %s: %s status=%s code=%s",
                self.config.guild_id,
                type(exc).__name__,
                exc.status,
                exc.code,
            )
            return
        except Exception as exc:
            # Network, timeout or MissingApplicationID: log the type only, never exc_info.
            logger.error(
                "could not sync commands to guild %s: %s",
                self.config.guild_id,
                type(exc).__name__,
            )
            return
        logger.info("synced %d commands to guild %s", len(synced), self.config.guild_id)

    async def _check_github_access(self) -> None:
        if self.filing_check is None:
            return
        for route in self.config.routes.values():
            repo_id = route.github_repo_id
            try:
                await self.filing_check(route)
            except GitHubError as exc:
                logger.error(
                    "github access check failed for repo_id=%s: %s stage=%s status=%s",
                    repo_id,
                    type(exc).__name__,
                    exc.stage,
                    exc.status,
                )
                continue
            except Exception as exc:
                # A key or JWT failure must not stop the bot or log a traceback.
                logger.error(
                    "github access check failed for repo_id=%s: %s", repo_id, type(exc).__name__
                )
                continue
            logger.info("github access ok for repo_id=%s", repo_id)
            await self._check_project(route)

    async def _check_project(self, route: TargetConfig) -> None:
        if self.project_check is None or route.project is None:
            return
        repo_id = route.github_repo_id
        number = route.project.number
        try:
            fields = await self.project_check(route)
        except GitHubError as exc:
            logger.error(
                "github project check failed for repo_id=%s project=%s: %s stage=%s status=%s",
                repo_id,
                number,
                type(exc).__name__,
                exc.stage,
                exc.status,
            )
            return
        except Exception as exc:
            # A parsing or JWT failure must not stop the bot or log a traceback.
            logger.error(
                "github project check failed for repo_id=%s project=%s: %s",
                repo_id,
                number,
                type(exc).__name__,
            )
            return
        logger.info("github project ok for repo_id=%s project=%s", repo_id, number)
        track_count = len(fields.track_option_ids)
        if track_count > TRACK_OPTION_LIMIT:
            logger.warning(
                "github project track field has %d options; only the first %d can be picked"
                " repo_id=%s project=%s",
                track_count,
                TRACK_OPTION_LIMIT,
                repo_id,
                number,
            )

    async def on_ready(self) -> None:
        """Check each route's intake channel once: on_ready fires again after each Gateway reconnect.

        The flag is set before the check, so a check that raises is logged once and not retried.
        """
        if self._startup_checked:
            return
        self._startup_checked = True
        logger.info("connected as %s", self.user)
        for route in self.config.routes.values():
            channel = self.get_channel(route.channel_id)
            # A missing channel leaves the route unable to work; a mismatched one still works.
            log_problem = logger.error if channel is None else logger.warning
            for problem in channel_problems(channel, route, self.config.guild_id):
                log_problem("%s", problem)

    async def on_error(self, event_method: str, /, *args: Any, **kwargs: Any) -> None:
        """Log the exception type and event name only: tracebacks and args can quote member text."""
        error = sys.exc_info()[1]
        error_name = type(error).__name__ if error is not None else "unknown error"
        logger.error("unhandled %s in %s", error_name, event_method)
