"""Issue types declared in the route file, followed from the command to the filed issue."""

import logging
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord
import pytest

from issue_bot import __main__ as entry
from issue_bot.bot import IssueBot, RetryView, filing_hook
from issue_bot.complexity import Complexity
from issue_bot.config import Config
from issue_bot.github import FiledIssue
from issue_bot.intake import IntakeModal, PreviewView
from tests.conftest import (
    ISSUE_URL,
    ONE_ROUTE_TOML,
    QUESTION,
    InteractionFactory,
    fake_github,
    record_texts,
    write_routes,
)

GUILD = discord.Object(111)
BUTTON = discord.ComponentType.button.value


async def open_modal(
    bot: IssueBot, name: str, make_interaction: InteractionFactory
) -> IntakeModal:
    interaction = make_interaction()
    await bot.tree.get_command(name, guild=GUILD).callback(interaction)
    modal = interaction.response.send_modal.await_args.args[0]
    assert isinstance(modal, IntakeModal)
    # discord.py's own seed for a submitted value: a real submit needs the Gateway.
    modal.title_input._value = "Secret title words"
    for answer_input in modal.answer_inputs:
        answer_input._value = "Secret body words"
    return modal


async def open_preview(
    bot: IssueBot, name: str, make_interaction: InteractionFactory
) -> PreviewView:
    modal = await open_modal(bot, name, make_interaction)
    interaction = make_interaction()
    await modal.on_submit(interaction)
    return interaction.followup.send.await_args.kwargs["view"]


def test_a_file_without_types_registers_the_same_commands_as_before(config: Config) -> None:
    """The payload Discord gets for an existing route file, written out."""
    bot = IssueBot(config)
    commands = [command.to_dict(bot.tree) for command in bot.tree.get_commands(guild=GUILD)]
    assert [(command["name"], command["description"]) for command in commands] == [
        ("bug", "Report a bug as a GitHub issue"),
        ("feature", "Report a feature as a GitHub issue"),
        ("help", "How to file a report with this bot (only you see the answer)"),
    ]


async def test_declared_type_is_filed_with_its_own_questions_band_and_label(
    three_type_config: Config,
    make_interaction: InteractionFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    github = fake_github(FiledIssue(7, ISSUE_URL, "I_7"))
    lookup = AsyncMock(return_value=("A · Bugs", "Q"))
    bot = IssueBot(three_type_config, on_candidate=filing_hook(github), track_lookup=lookup)
    assert [command.name for command in bot.tree.get_commands(guild=GUILD)] == [
        "question",
        "bug",
        "feature",
        "help",
    ]
    assert bot.tree.get_command("question", guild=GUILD).description == QUESTION.description
    with caplog.at_level(logging.INFO):
        modal = await open_modal(bot, "question", make_interaction)
        assert modal.title == "New question"
        assert [item.text for item in modal.children] == ["Title", "What do you want to know?"]
        submitted = make_interaction()
        await modal.on_submit(submitted)
        view = submitted.followup.send.await_args.kwargs["view"]
        assert view.draft.suggested is Complexity.L
        assert view.draft.track == "Q"
        pressed = make_interaction()
        await view.file_button.callback(pressed)
    assert pressed.channel.send.await_args.args[0].startswith("**New question** from")
    _target, _title, body, labels = github.create_issue.await_args.args
    assert labels == ["help wanted", "complexity:L"]
    assert "### What do you want to know?" in body
    texts = record_texts(caplog)
    assert "previewed question interaction_id=4242" in texts
    assert any(text.startswith("filed question message_id=") for text in texts)
    for text in texts:
        assert "Secret" not in text
        assert QUESTION.description not in text


async def test_help_lists_declared_types(
    three_type_config: Config, make_interaction: InteractionFactory
) -> None:
    interaction = make_interaction()
    await IssueBot(three_type_config).tree.get_command("help", guild=GUILD).callback(interaction)
    text = interaction.response.send_message.await_args.args[0]
    assert f"- `/question`: {QUESTION.description}\n- `/bug`: " in text


async def test_startup_logs_the_report_commands(
    three_type_config: Config, caplog: pytest.LogCaptureFixture
) -> None:
    bot = IssueBot(three_type_config)
    bot.tree.sync = AsyncMock(return_value=[])
    with caplog.at_level(logging.INFO):
        await bot.setup_hook()
    assert "report commands: /question, /bug, /feature" in record_texts(caplog)


async def test_controls_from_before_a_restart_do_nothing_when_the_types_changed(
    config: Config, three_type_config: Config, make_interaction: InteractionFactory
) -> None:
    """A preview, form or command of a removed type is dropped: it can't reach another type."""
    hook = AsyncMock()
    old_bot = IssueBot(three_type_config, on_candidate=hook)
    old_view = await open_preview(old_bot, "question", make_interaction)
    old_modal = await open_modal(old_bot, "question", make_interaction)

    # The restarted bot no longer has /question and holds previews and forms of its own.
    new_bot = IssueBot(config, on_candidate=hook)
    view = await open_preview(new_bot, "bug", make_interaction)
    modal = await open_modal(new_bot, "bug", make_interaction)
    old_retry = RetryView(hook, three_type_config.types[0])
    retry = RetryView(hook, config.types[0])
    store = new_bot._connection._view_store
    store.add_view(view, 1)
    store.add_view(retry, 1)
    store.add_view(modal)
    tasks: list[object] = []
    store.add_task = tasks.append

    # On the old message and on one that holds new buttons, so the button ids are compared too.
    pressed = make_interaction()
    for message_id in (2, 1):
        pressed.message = SimpleNamespace(id=message_id)
        for item in (*old_view.children, *old_retry.children):
            store.dispatch_view(BUTTON, item.custom_id, pressed)
    store.dispatch_modal(old_modal.custom_id, pressed, [], {})
    assert tasks == []

    # The same calls do reach the new bot's own controls, so the check above can fail.
    pressed.message = SimpleNamespace(id=1)
    store.dispatch_view(BUTTON, view.file_button.custom_id, pressed)
    assert len(tasks) == 1
    await tasks[0]
    hook.assert_awaited_once()
    assert hook.await_args.args[1].type.name == "bug"


async def test_command_of_a_removed_type_is_logged_and_files_nothing(
    config: Config, make_interaction: InteractionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    hook = AsyncMock()
    bot = IssueBot(config, on_candidate=hook)
    interaction = make_interaction()
    interaction.type = discord.InteractionType.application_command
    interaction.command = None
    interaction.data = {"name": "question", "type": 1, "guild_id": "111"}
    with pytest.raises(discord.app_commands.CommandNotFound) as excinfo:
        await bot.tree._call(interaction)
    await bot.tree.on_error(interaction, excinfo.value)
    assert record_texts(caplog) == [
        "unhandled CommandNotFound in command tree interaction_id=4242 status=None code=None"
    ]
    hook.assert_not_awaited()
    interaction.response.send_modal.assert_not_awaited()


def test_a_bad_type_stops_the_start_and_names_the_key(
    test_env: dict[str, str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    text = '[types.bug]\ndescription = "Report a bug"\nstarting_band = "XXL"\n' + ONE_ROUTE_TOML
    path = write_routes(tmp_path / "bad", text)
    monkeypatch.setattr(entry, "os", SimpleNamespace(environ={**test_env, "ROUTES_PATH": str(path)}))
    with pytest.raises(SystemExit) as excinfo:
        entry.main()
    assert excinfo.value.code == 2
    assert record_texts(caplog) == [
        "configuration error: types.bug.starting_band must be S, M, L or XL"
    ]
