"""Slash-command intake: ``/bug`` and ``/feature`` open a modal; a submit shows a private preview.

The preview shows the rated band in a **Complexity** field, and its S/M/L/XL buttons override
it in place (the field and buttons carry no member text, and a band press logs nothing). On a
route whose Project has a ``track_field``, a fresh submit reads the Track options through
``track_lookup`` and the preview gets an optional Track dropdown (row 2) and a **Track** field;
the pick survives Edit, which reuses the old preview's options. A failed lookup shows no row.
Through ``report_search`` a fresh submit also reads the channel's earlier open reports, and the
preview names the ones with a similar title (``hints``); Edit compares the new title with the
reports already read. A failed or slow read shows no hints.
Its **File** button posts the public summary and hands it to ``on_candidate``; **Edit** reopens
the modal prefilled; an expired preview files nothing. Previews of one report share a
``Report``, so once one is filed a second **File** or an Edit submit gets
``ALREADY_FILED_REPLY``.

Modal text and interaction payloads are member text: logs carry the issue type, the
interaction, message and channel ids and the summary URL only, and a Discord API error by its
type, HTTP status and Discord error code.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field, replace

import discord
from discord import app_commands

from issue_bot.complexity import Complexity, rate
from issue_bot.config import QuestionStyle, TargetConfig, UnroutedCommands
from issue_bot.github import GitHubError, OpenIssues
from issue_bot.handler import IssueCandidate, candidate_from_submission
from issue_bot.hints import (
    HINT_FIELD,
    EarlierReport,
    channel_reports,
    hint_text,
    similar_reports,
)
from issue_bot.issue_type import IssueType
from issue_bot.issues import PREVIEW_LINK, render_body
from issue_bot.threads import THREAD_NAME_LIMIT

logger = logging.getLogger(__name__)

CandidateHook = Callable[[discord.Message, IssueCandidate], Awaitable[None]]
FilingCheck = Callable[[TargetConfig], Awaitable[None]]
TrackLookup = Callable[[TargetConfig], Awaitable[tuple[str, ...]]]
ReportSearch = Callable[[TargetConfig], Awaitable[OpenIssues]]

TITLE_MAX_LENGTH = THREAD_NAME_LIMIT  # Owner's choice: a title is never cut in the thread name.
ANSWER_MAX_LENGTH = 4000  # Discord's maximum text-input length.
MODAL_TIMEOUT = 1800  # Seconds an open modal is kept; a later submit fails in Discord, unfiled (DD-10).
# Seconds; Discord needs the modal within 3 s of the command. It also bounds the Track lookup
# and the search for earlier reports, which run together after a fresh submit's defer, so the
# preview never waits longer than this (DD-1).
FILING_CHECK_TIMEOUT = 2.0
TRACK_OPTION_LIMIT = 25  # Discord's maximum select options.
TRACK_LABEL_LIMIT = 100  # Discord's maximum option label.
NO_MENTIONS = discord.AllowedMentions.none()
# Fixed text: none of these carries member text.
INTAKE_REFUSAL = "Reports go in the intake channel: run this command there."
BLANK_TITLE_REPLY = "No report was posted: the title needs a letter or digit. Run the command again."
SUMMARY_FAILED_REPLY = "Sorry, I couldn't post your report in the channel, so nothing was filed. Try again later."
SUBMITTED_REPLY = "Thanks! Your report is posted: {url}"
FILING_UNAVAILABLE_REPLY = "Sorry, reports can't be filed to GitHub right now, so the form didn't open. Try again later."
INTAKE_ERROR_REPLY = "Sorry, something went wrong with this report. Check the channel before running the command again."
PREVIEW_TIMEOUT = 600  # Seconds; under Discord's 15-minute interaction token (DD-5).
PREVIEW_EMBED_LIMIT = 4096  # Discord's maximum embed description.
PREVIEW_REPLY = "Here's your report as it will be filed. Pick a complexity if the suggested one is off; **File** posts it; **Edit** changes it. This preview expires in 10 minutes."
PREVIEW_SHORTENED_NOTE = "\n\n_…preview shortened; the full text will be filed._"
FILING_REPLY = "Filing your report…"
PREVIEW_EXPIRED_REPLY = "This preview expired, so nothing was filed. Run the command again to report it."
BLANK_TITLE_EDIT_REPLY = "The title needs a letter or digit. Press Edit to fix it."
ALREADY_FILED_REPLY = "This report was already filed, so nothing more was posted. Check the channel for its link."
COMPLEXITY_FIELD = "Complexity"
COMPLEXITY_SUGGESTED = "{band}, suggested by the rules"
COMPLEXITY_CHOSEN = "{band}, your choice (the rules suggested {suggested})"
TRACK_PLACEHOLDER = "Track (optional)"
TRACK_FIELD = "Track"
TRACK_NONE = "None"


def discord_error_fields(error: BaseException) -> tuple[int | None, int | None]:
    """Return a Discord API error's HTTP status and Discord error code, else ``(None, None)``."""
    if isinstance(error, discord.HTTPException):
        return error.status, error.code
    return None, None


def summary_text(issue_type: IssueType, title: str, reporter_mention: str) -> str:
    """Return the public summary line, with the member's title markdown-escaped (DD-14)."""
    return f"**New {issue_type}** from {reporter_mention}: {discord.utils.escape_markdown(title)}"


async def _reply(interaction: discord.Interaction, text: str, issue_type: IssueType) -> None:
    """Send fixed text privately as a follow-up, logging a Discord failure without its text."""
    try:
        await interaction.followup.send(text, ephemeral=True)
    except discord.HTTPException as exc:
        logger.error(
            "could not send %s reply interaction_id=%s: %s status=%s code=%s",
            issue_type,
            interaction.id,
            type(exc).__name__,
            exc.status,
            exc.code,
        )


async def report_error(
    interaction: discord.Interaction, error: Exception, issue_type: IssueType, what: str
) -> None:
    """Log an unhandled error by type, ids and Discord status and code, then reply privately.

    Replaces discord.py's default handlers, which log the traceback (it can quote member text).
    """
    status, code = discord_error_fields(error)
    logger.error(
        "unhandled %s in %s %s interaction_id=%s status=%s code=%s",
        type(error).__name__,
        issue_type,
        what,
        interaction.id,
        status,
        code,
    )
    try:
        if interaction.response.is_done():
            await interaction.followup.send(INTAKE_ERROR_REPLY, ephemeral=True)
        else:
            await interaction.response.send_message(INTAKE_ERROR_REPLY, ephemeral=True)
    except discord.HTTPException as exc:
        logger.error(
            "could not send %s reply interaction_id=%s: %s status=%s code=%s",
            issue_type,
            interaction.id,
            type(exc).__name__,
            exc.status,
            exc.code,
        )
    except Exception as exc:
        # A network or timeout failure must not reach asyncio's traceback log.
        logger.error(
            "could not send %s reply interaction_id=%s: %s",
            issue_type,
            interaction.id,
            type(exc).__name__,
        )


@dataclass(frozen=True)
class Draft:
    """A report's title and ``(label, answer)`` pairs (member text, hidden from repr) and its band.

    ``suggested`` is the rules' band, ``complexity`` the band to file, and ``overridden`` whether
    the reporter pressed a band button; ``track`` is the Project Track option to set (None: no
    pick). None is member text, so they stay in repr. ``hints`` are the earlier reports the
    preview names as possible duplicates.
    """

    title: str = field(repr=False)
    answers: tuple[tuple[str, str], ...] = field(repr=False)
    suggested: Complexity
    complexity: Complexity
    overridden: bool
    track: str | None = None
    hints: tuple[EarlierReport, ...] = field(default=(), repr=False)


@dataclass
class Report:
    """One intake session: a fresh submit and every preview its Edits open.

    ``filed`` is set at the first **File** press, so the session files once (F12); it marks the
    press, not a successful filing, so a File whose summary post failed still ends the session.
    """

    filed: bool = False


def preview_embed(draft: Draft, author_name: str, track_row: bool = False) -> discord.Embed:
    """Return the preview embed: the issue body as filed, with ``PREVIEW_LINK`` for the summary link.

    A body past ``PREVIEW_EMBED_LIMIT`` is cut and ends with ``PREVIEW_SHORTENED_NOTE``; the
    filed issue is never cut (DD-3). A **Complexity** field shows the band to file:
    ``COMPLEXITY_CHOSEN`` once the reporter has pressed a band, else ``COMPLEXITY_SUGGESTED``.
    With ``track_row``, a **Track** field follows it: the pick, or ``TRACK_NONE``. A draft with
    ``hints`` gets the ``HINT_FIELD`` field last, just above the buttons.
    """
    text = render_body(author_name, PREVIEW_LINK, draft.answers)
    if len(text) > PREVIEW_EMBED_LIMIT:
        text = text[: PREVIEW_EMBED_LIMIT - len(PREVIEW_SHORTENED_NOTE)] + PREVIEW_SHORTENED_NOTE
    embed = discord.Embed(title=draft.title, description=text)
    if draft.overridden:
        value = COMPLEXITY_CHOSEN.format(band=draft.complexity, suggested=draft.suggested)
    else:
        value = COMPLEXITY_SUGGESTED.format(band=draft.complexity)
    embed.add_field(name=COMPLEXITY_FIELD, value=value)
    if track_row:
        embed.add_field(name=TRACK_FIELD, value=draft.track or TRACK_NONE)
    if draft.hints:
        embed.add_field(name=HINT_FIELD, value=hint_text(draft.hints), inline=False)
    return embed


async def _post_and_file(
    interaction: discord.Interaction,
    issue_type: IssueType,
    target: TargetConfig,
    on_candidate: CandidateHook,
    draft: Draft,
) -> None:
    """Post the public summary, hand it and its candidate to the hook, then confirm privately."""
    if interaction.channel is None:
        logger.error(
            "could not post %s summary interaction_id=%s: no channel",
            issue_type,
            interaction.id,
        )
        await _reply(interaction, SUMMARY_FAILED_REPLY, issue_type)
        return
    try:
        summary = await interaction.channel.send(
            summary_text(issue_type, draft.title, interaction.user.mention),
            allowed_mentions=NO_MENTIONS,
            # A bare URL in a member's title must not unfurl under the bot's name.
            suppress_embeds=True,
        )
    except discord.HTTPException as exc:
        logger.error(
            "could not post %s summary interaction_id=%s: %s status=%s code=%s",
            issue_type,
            interaction.id,
            type(exc).__name__,
            exc.status,
            exc.code,
        )
        await _reply(interaction, SUMMARY_FAILED_REPLY, issue_type)
        return
    logger.info(
        "posted %s summary interaction_id=%s message_id=%s (%s)",
        issue_type,
        interaction.id,
        summary.id,
        summary.jump_url,
    )
    await on_candidate(
        summary,
        candidate_from_submission(
            issue_type,
            draft.title,
            draft.answers,
            draft.complexity,
            interaction.user,
            summary,
            target,
            draft.track,
        ),
    )
    await _reply(interaction, SUBMITTED_REPLY.format(url=summary.jump_url), issue_type)


class PreviewView(discord.ui.View):
    """The private preview's buttons and optional Track dropdown.

    The S/M/L/XL buttons override the rated band, **File** files the report once across every
    preview sharing its ``report``, and **Edit** reopens the modal. With ``track_options``, a
    Track select on row 2 shows the first ``TRACK_OPTION_LIMIT`` of them (values are indexes;
    labels cut to ``TRACK_LABEL_LIMIT``) and sets the draft's Track; a pick logs nothing.

    The preview expires ``PREVIEW_TIMEOUT`` seconds after the submit that showed it; a button
    press never extends that deadline (DD-5).
    """

    def __init__(
        self,
        issue_type: IssueType,
        target: TargetConfig,
        on_candidate: CandidateHook,
        draft: Draft,
        interaction: discord.Interaction,
        track_options: tuple[str, ...] = (),
        report: Report | None = None,
        earlier_reports: tuple[EarlierReport, ...] = (),
    ) -> None:
        super().__init__(timeout=PREVIEW_TIMEOUT)
        self.issue_type = issue_type
        self.target = target
        self.on_candidate = on_candidate
        self.draft = draft
        # The interaction whose original response is the preview message.
        self.interaction = interaction
        # Shared by every preview of one intake session; a fresh submit starts a new one.
        self.report = report if report is not None else Report()
        # The channel's earlier reports read at the fresh submit; an Edit compares with them again.
        self.earlier_reports = earlier_reports
        self._closed = False
        self._deadline = time.monotonic() + PREVIEW_TIMEOUT
        self._band_buttons: dict[Complexity, discord.ui.Button] = {
            Complexity.S: self.s_button,
            Complexity.M: self.m_button,
            Complexity.L: self.l_button,
            Complexity.XL: self.xl_button,
        }
        self.track_options = track_options[:TRACK_OPTION_LIMIT]
        self.track_select: discord.ui.Select | None = None
        if self.track_options:
            self.track_select = discord.ui.Select(
                placeholder=TRACK_PLACEHOLDER,
                min_values=0,
                max_values=1,
                required=False,
                row=2,
            )
            self.track_select.callback = self._pick_track
            self.add_item(self.track_select)
        self._paint()

    def _paint(self) -> None:
        """Style the band to file ``primary`` and the others ``secondary``; mark the Track pick."""
        for band, button in self._band_buttons.items():
            button.style = (
                discord.ButtonStyle.primary
                if band is self.draft.complexity
                else discord.ButtonStyle.secondary
            )
        if self.track_select is not None:
            self.track_select.options = [
                discord.SelectOption(
                    label=name[:TRACK_LABEL_LIMIT],
                    value=str(index),
                    default=name == self.draft.track,
                )
                for index, name in enumerate(self.track_options)
            ]

    def _closing_edit(self, author_name: str) -> dict[str, discord.Embed]:
        """Return the embed to send when the preview closes: without its hints, whose advice on
        pressing **File** is no longer true. Empty, keeping the embed as it is, without hints."""
        if not self.draft.hints:
            return {}
        self.draft = replace(self.draft, hints=())
        return {
            "embed": preview_embed(self.draft, author_name, track_row=bool(self.track_options))
        }

    def _keep_deadline(self) -> None:
        # discord.py 2.7.1 resets the expiry to now + timeout before every callback; the
        # timeout setter puts it back on the deadline.
        self.timeout = max(self._deadline - time.monotonic(), 1.0)

    async def _choose(self, interaction: discord.Interaction, band: Complexity) -> None:
        """Set the band to file to ``band`` and redraw the preview in place; logs nothing."""
        self._keep_deadline()
        if self._closed:
            return
        # The band is set before the edit so a concurrent File sees it; if the edit fails, the
        # view keeps the new band (accepted, review DD-4). The edit re-stores the view and
        # restarts its timeout, so the expiry drifts later by the edit's round trip (accepted,
        # review DD-7). A press racing File can re-show dead buttons on the filed preview; this
        # is harmless, and the issue files once (Pass 2 review DD-3). A press on the old preview
        # while its Edit modal is submitted is not carried into the new draft, and if its edit
        # lands last the message briefly shows the old, dead buttons; accepted (sub-second, the
        # modal covers the preview).
        self.draft = replace(self.draft, complexity=band, overridden=True)
        self._paint()
        await interaction.response.edit_message(
            embed=preview_embed(
                self.draft, interaction.user.display_name, track_row=bool(self.track_options)
            ),
            view=self,
        )

    async def _pick_track(self, interaction: discord.Interaction) -> None:
        """Set the draft's Track to the picked option (or None) and redraw; logs nothing."""
        self._keep_deadline()
        if self._closed or self.track_select is None:
            return
        # Set before the edit so a concurrent File sees it, as in _choose.
        values = self.track_select.values
        track = self.track_options[int(values[0])] if values else None
        self.draft = replace(self.draft, track=track)
        self._paint()
        await interaction.response.edit_message(
            embed=preview_embed(self.draft, interaction.user.display_name, track_row=True),
            view=self,
        )

    @discord.ui.button(label="S", style=discord.ButtonStyle.secondary, row=0)
    async def s_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        await self._choose(interaction, Complexity.S)

    @discord.ui.button(label="M", style=discord.ButtonStyle.secondary, row=0)
    async def m_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        await self._choose(interaction, Complexity.M)

    @discord.ui.button(label="L", style=discord.ButtonStyle.secondary, row=0)
    async def l_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        await self._choose(interaction, Complexity.L)

    @discord.ui.button(label="XL", style=discord.ButtonStyle.secondary, row=0)
    async def xl_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        await self._choose(interaction, Complexity.XL)

    @discord.ui.button(label="File", style=discord.ButtonStyle.success, row=1)
    async def file_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        self._keep_deadline()
        if self._closed:
            return
        # No await before closing: each click runs as its own task, so this guard files once,
        # and the shared report files once across sibling previews (F12).
        if self.report.filed:
            self._closed = True
            self.stop()
            logger.info("refused second file %s interaction_id=%s", self.issue_type, interaction.id)
            await interaction.response.edit_message(
                content=ALREADY_FILED_REPLY,
                view=None,
                **self._closing_edit(interaction.user.display_name),
            )
            return
        self.report.filed = True
        self._closed = True
        self.stop()
        await interaction.response.edit_message(
            content=FILING_REPLY,
            view=None,
            **self._closing_edit(interaction.user.display_name),
        )
        await _post_and_file(
            interaction, self.issue_type, self.target, self.on_candidate, self.draft
        )

    @discord.ui.button(label="Edit", style=discord.ButtonStyle.secondary, row=1)
    async def edit_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        self._keep_deadline()
        if self._closed:
            return
        # The view stays open, so a cancelled Edit leaves the preview usable.
        await interaction.response.send_modal(
            IntakeModal(
                self.issue_type, self.target, self.on_candidate, draft=self.draft, preview=self
            )
        )

    async def on_timeout(self) -> None:
        """Edit the preview to ``PREVIEW_EXPIRED_REPLY``, keeping its embed bar the hints; nothing
        is filed.

        Does nothing once a sibling preview filed the report, where "nothing was filed" is false.
        """
        if self._closed or self.report.filed:
            return
        self._closed = True
        logger.info(
            "preview expired %s interaction_id=%s", self.issue_type, self.interaction.id
        )
        try:
            await self.interaction.edit_original_response(
                content=PREVIEW_EXPIRED_REPLY,
                view=None,
                **self._closing_edit(self.interaction.user.display_name),
            )
        except discord.HTTPException as exc:
            logger.error(
                "could not expire %s preview interaction_id=%s: %s status=%s code=%s",
                self.issue_type,
                self.interaction.id,
                type(exc).__name__,
                exc.status,
                exc.code,
            )
        except Exception as exc:
            # A network or timeout failure must not reach asyncio's traceback log.
            logger.error(
                "could not expire %s preview interaction_id=%s: %s",
                self.issue_type,
                self.interaction.id,
                type(exc).__name__,
            )

    async def on_error(
        self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item, /
    ) -> None:
        """Replace discord.py's default, which logs the traceback (it can quote member text)."""
        await report_error(interaction, error, self.issue_type, "preview")


class IntakeModal(discord.ui.Modal):
    """The report form: a required Title plus the route's questions for the issue type."""

    def __init__(
        self,
        issue_type: IssueType,
        target: TargetConfig,
        on_candidate: CandidateHook,
        draft: Draft | None = None,
        preview: PreviewView | None = None,
        track_lookup: TrackLookup | None = None,
        report_search: ReportSearch | None = None,
    ) -> None:
        super().__init__(title=f"New {issue_type}", timeout=MODAL_TIMEOUT)
        self.issue_type = issue_type
        self.target = target
        self.on_candidate = on_candidate
        # Reads the route's Track options on a fresh submit; an Edit reuses the preview's.
        self.track_lookup = track_lookup
        # Reads the open issues this bot filed on a fresh submit; an Edit reuses what the preview read.
        self.report_search = report_search
        # The preview an Edit reopened this modal from; None for a fresh report.
        self.preview = preview
        self.questions = target.questions[issue_type]
        self.title_input: discord.ui.TextInput = discord.ui.TextInput(
            style=discord.TextStyle.short,
            required=True,
            max_length=TITLE_MAX_LENGTH,
            default=draft.title if draft else None,
        )
        self.add_item(discord.ui.Label(text="Title", component=self.title_input))
        self.answer_inputs: list[discord.ui.TextInput] = []
        for index, question in enumerate(self.questions):
            answer_input: discord.ui.TextInput = discord.ui.TextInput(
                style=(
                    discord.TextStyle.short
                    if question.style is QuestionStyle.SHORT
                    else discord.TextStyle.paragraph
                ),
                required=question.required,
                max_length=ANSWER_MAX_LENGTH,
                default=draft.answers[index][1] if draft else None,
            )
            self.answer_inputs.append(answer_input)
            self.add_item(discord.ui.Label(text=question.label, component=answer_input))

    async def on_submit(self, interaction: discord.Interaction, /) -> None:
        """Show the private preview, or, after Edit, update the preview in place.

        An Edit submitted after its report was filed gets ``ALREADY_FILED_REPLY`` instead.
        """
        if self.preview is not None and self.preview.report.filed:
            logger.info(
                "refused edit of filed %s interaction_id=%s", self.issue_type, interaction.id
            )
            await interaction.response.edit_message(content=ALREADY_FILED_REPLY, view=None)
            return
        if self.preview is None:
            # First: Discord allows 3 s, and without thinking=True a modal-submit defer is a
            # public message update.
            await interaction.response.defer(ephemeral=True, thinking=True)
        title = " ".join(self.title_input.value.split())
        answers = tuple(
            (question.label, answer_input.value.strip())
            for question, answer_input in zip(self.questions, self.answer_inputs)
        )
        if not any(character.isalnum() for character in title):
            if self.preview is None:
                await _reply(interaction, BLANK_TITLE_REPLY, self.issue_type)
            else:
                await interaction.response.send_message(BLANK_TITLE_EDIT_REPLY, ephemeral=True)
            return
        # Together, so the preview waits FILING_CHECK_TIMEOUT at most; neither raises.
        (options, track), (earlier_reports, hints) = await asyncio.gather(
            self._track_choices(interaction), self._duplicate_hints(interaction, title)
        )
        suggested = rate(self.issue_type, answers)
        if self.preview is not None and self.preview.draft.overridden:
            # An override sticks across Edit; an unpressed draft is re-rated.
            complexity, overridden = self.preview.draft.complexity, True
        else:
            complexity, overridden = suggested, False
        draft = Draft(title, answers, suggested, complexity, overridden, track, hints)
        # Always a fresh preview with its own deadline, even if the old one expired (DD-6).
        view = PreviewView(
            self.issue_type,
            self.target,
            self.on_candidate,
            draft,
            interaction,
            track_options=options,
            report=self.preview.report if self.preview is not None else None,
            earlier_reports=earlier_reports,
        )
        logger.info("previewed %s interaction_id=%s", self.issue_type, interaction.id)
        embed = preview_embed(
            draft, interaction.user.display_name, track_row=bool(view.track_options)
        )
        if self.preview is None:
            try:
                await interaction.followup.send(
                    PREVIEW_REPLY,
                    embed=embed,
                    view=view,
                    ephemeral=True,
                    allowed_mentions=NO_MENTIONS,
                )
            except discord.HTTPException as exc:
                logger.error(
                    "could not send %s reply interaction_id=%s: %s status=%s code=%s",
                    self.issue_type,
                    interaction.id,
                    type(exc).__name__,
                    exc.status,
                    exc.code,
                )
            return
        await interaction.response.edit_message(content=PREVIEW_REPLY, embed=embed, view=view)
        # Only after the edit lands: a failed edit leaves the old preview usable (DD-13).
        self.preview._closed = True
        self.preview.stop()

    async def _duplicate_hints(
        self, interaction: discord.Interaction, title: str
    ) -> tuple[tuple[EarlierReport, ...], tuple[EarlierReport, ...]]:
        """Return the channel's earlier open reports and the ones whose title is like ``title``.

        A fresh submit reads them through ``report_search`` within ``FILING_CHECK_TIMEOUT``; an
        Edit compares with the ones its preview read. A reporter who can't read the channel's
        history gets none, since a hint would show a post they can't see. A read logs its counts,
        so hints that never work can be noticed. Any failure is a WARNING without member text,
        and no hints: it never raises.
        """
        nothing: tuple[tuple[EarlierReport, ...], tuple[EarlierReport, ...]] = ((), ())
        if self.preview is None and self.report_search is None:
            return nothing
        try:
            if not interaction.permissions.read_message_history:
                return nothing
            if self.preview is not None:
                reports = self.preview.earlier_reports
                return reports, similar_reports(title, reports)
            issues = await asyncio.wait_for(self.report_search(self.target), FILING_CHECK_TIMEOUT)
            reports = channel_reports(issues.own, self.target.channel_id)
            hints = similar_reports(title, reports)
            logger.info(
                "earlier reports for %s interaction_id=%s: read %d open issues,"
                " %d by this bot, %d from this channel, %d shown",
                self.issue_type,
                interaction.id,
                issues.read,
                len(issues.own),
                len(reports),
                len(hints),
            )
            return reports, hints
        except GitHubError as exc:
            logger.warning(
                "could not read earlier reports for %s interaction_id=%s: %s stage=%s status=%s",
                self.issue_type,
                interaction.id,
                type(exc).__name__,
                exc.stage,
                exc.status,
            )
        except TimeoutError:
            logger.warning(
                "could not read earlier reports for %s interaction_id=%s: timeout",
                self.issue_type,
                interaction.id,
            )
        except Exception as exc:
            # The preview must still show; log the type only, never its text.
            logger.warning(
                "could not read earlier reports for %s interaction_id=%s: %s",
                self.issue_type,
                interaction.id,
                type(exc).__name__,
            )
        return nothing

    async def _track_choices(
        self, interaction: discord.Interaction
    ) -> tuple[tuple[str, ...], str | None]:
        """Return the Track options to show and the Track to pre-select.

        An Edit keeps the old preview's options and pick. A fresh submit on a route with a
        ``track_field`` reads the options through ``track_lookup`` within
        ``FILING_CHECK_TIMEOUT`` (a failure is a WARNING and no row) and pre-selects the route's
        default for the issue type when it is one of the shown options (DD-3).
        """
        if self.preview is not None:
            return self.preview.track_options, self.preview.draft.track
        project = self.target.project
        if self.track_lookup is None or project is None or not project.track_field:
            return (), None
        try:
            options = await asyncio.wait_for(self.track_lookup(self.target), FILING_CHECK_TIMEOUT)
        except GitHubError as exc:
            logger.warning(
                "could not read track options for %s interaction_id=%s: %s stage=%s status=%s",
                self.issue_type,
                interaction.id,
                type(exc).__name__,
                exc.stage,
                exc.status,
            )
            return (), None
        except TimeoutError:
            logger.warning(
                "could not read track options for %s interaction_id=%s: timeout",
                self.issue_type,
                interaction.id,
            )
            return (), None
        except Exception as exc:
            # The preview must still show; log the type only, never its text.
            logger.warning(
                "could not read track options for %s interaction_id=%s: %s",
                self.issue_type,
                interaction.id,
                type(exc).__name__,
            )
            return (), None
        if not options:
            return (), None
        default = dict(project.track_defaults).get(self.issue_type)
        track = default if default in options[:TRACK_OPTION_LIMIT] else None
        return options, track

    async def on_error(
        self, interaction: discord.Interaction, error: Exception, /
    ) -> None:
        """Replace discord.py's default, which logs the traceback (it can quote member text).

        Logs the exception type, interaction id and Discord status and code only, then
        replies privately with fixed text.
        """
        await report_error(interaction, error, self.issue_type, "modal")


def intake_command(
    issue_type: IssueType,
    routes: Mapping[int, TargetConfig],
    unrouted: UnroutedCommands,
    on_candidate: CandidateHook,
    filing_check: FilingCheck | None = None,
    track_lookup: TrackLookup | None = None,
    report_search: ReportSearch | None = None,
) -> app_commands.Command:
    """Return the slash command that opens the report modal in a routed intake channel.

    Elsewhere it refuses privately or, with ``UnroutedCommands.IGNORE``, stays silent.

    When ``filing_check`` is set, it must pass within ``FILING_CHECK_TIMEOUT`` before the
    modal opens; otherwise the member gets ``FILING_UNAVAILABLE_REPLY`` privately.
    ``track_lookup`` and ``report_search`` are handed to the modal, which reads the Track
    options and the channel's earlier reports after a submit.
    """

    # A closure: Command needs a real function, and functools.partial has no __globals__.
    async def report(interaction: discord.Interaction) -> None:
        target = routes.get(interaction.channel_id)
        if target is None and unrouted is UnroutedCommands.IGNORE:
            # Another instance on this bot token may own the channel; any reply here would race it.
            logger.info(
                "ignored %s outside this instance's routes interaction_id=%s channel_id=%s",
                issue_type,
                interaction.id,
                interaction.channel_id,
            )
            return
        if target is None:
            logger.info(
                "refused %s outside the intake channel interaction_id=%s channel_id=%s",
                issue_type,
                interaction.id,
                interaction.channel_id,
            )
            await interaction.response.send_message(INTAKE_REFUSAL, ephemeral=True)
            return
        if filing_check is not None:
            try:
                await asyncio.wait_for(filing_check(target), FILING_CHECK_TIMEOUT)
            except GitHubError as exc:
                logger.error(
                    "filing unavailable for %s interaction_id=%s: %s stage=%s status=%s",
                    issue_type,
                    interaction.id,
                    type(exc).__name__,
                    exc.stage,
                    exc.status,
                )
                await interaction.response.send_message(FILING_UNAVAILABLE_REPLY, ephemeral=True)
                return
            except TimeoutError:
                logger.error(
                    "filing unavailable for %s interaction_id=%s: timeout",
                    issue_type,
                    interaction.id,
                )
                await interaction.response.send_message(FILING_UNAVAILABLE_REPLY, ephemeral=True)
                return
            except Exception as exc:
                # A key or JWT failure: reply rather than leave Discord's "did not respond".
                logger.error(
                    "filing unavailable for %s interaction_id=%s: %s",
                    issue_type,
                    interaction.id,
                    type(exc).__name__,
                )
                await interaction.response.send_message(FILING_UNAVAILABLE_REPLY, ephemeral=True)
                return
        await interaction.response.send_modal(
            IntakeModal(
                issue_type,
                target,
                on_candidate,
                track_lookup=track_lookup,
                report_search=report_search,
            )
        )

    return app_commands.Command(
        name=str(issue_type),
        description=f"Report a {issue_type} as a GitHub issue",
        callback=report,
    )
