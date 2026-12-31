"""Load the bot's configuration.

Instance-wide settings and secrets come from the environment, and the routes
come from the TOML file at ``ROUTES_PATH``. Every key is required and nothing
has a default in code, except a route's optional ``project`` table, whose four
keys are then all required and whose ``track_field`` and ``track_default`` are
optional. The issue types come from the same file's ``[types.<name>]`` tables;
a file with none has ``bug`` and ``feature``.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey

from issue_bot.complexity import Complexity
from issue_bot.issue_type import DEFAULT_TYPES, IssueType

REPO_PATTERN = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
ASCII_INTEGER_PATTERN = re.compile(r"-?[0-9]+")
DOT_SEGMENTS = frozenset({".", ".."})
ROUTE_NAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9_-]*")
OWNER_PATTERN = re.compile(r"[A-Za-z0-9_.-]+")
ROUTE_KEYS = (
    "channel_id",
    "channel_name",
    "category",
    "repo",
    "repo_id",
    "labels",
    "questions",
    "project",
)
QUESTION_KEYS = frozenset({"label", "style", "required"})
PROJECT_KEYS = frozenset(
    {"number", "status_field", "status", "effort_field", "track_field", "track_default"}
)
MAX_QUESTIONS = 4  # Title plus four questions fills Discord's five-field modal.
QUESTION_LABEL_LIMIT = 45  # Discord's maximum label length.
TYPE_KEYS = frozenset({"description", "starting_band"})
# A type's name is its slash command: Discord allows 32 characters and no capitals. "New <name>"
# is also the form's title, which stays under Discord's 45.
TYPE_NAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
RESERVED_TYPE_NAMES = frozenset({"help"})  # The bot's own command.
# Tighter than Discord's 100 commands and 100 characters: together with the name limit they keep
# /help, which lists every type, inside one 2000-character message (tests/test_help.py).
MAX_TYPES = 7
TYPE_DESCRIPTION_LIMIT = 60


class ConfigError(Exception):
    """A required configuration key is missing or invalid.

    The message names the key only, never the rejected value.
    """


def _required(env: Mapping[str, str], key: str) -> str:
    value = env.get(key, "").strip()
    if not value:
        raise ConfigError(f"{key} is required")
    return value


def _positive_int(env: Mapping[str, str], key: str) -> int:
    raw_value = _required(env, key)
    # int() also raises ValueError past Python's int digit limit.
    try:
        if not ASCII_INTEGER_PATTERN.fullmatch(raw_value):
            raise ValueError
        number = int(raw_value)
    except ValueError:
        raise ConfigError(f"{key} must be an integer") from None
    if number <= 0:
        raise ConfigError(f"{key} must be a positive integer")
    return number


def _owner(env: Mapping[str, str], key: str) -> str:
    owner = _required(env, key)
    if not OWNER_PATTERN.fullmatch(owner) or owner in DOT_SEGMENTS:
        raise ConfigError(f"{key} must be an owner name")
    return owner


def _rsa_private_key(env: Mapping[str, str], key: str) -> RSAPrivateKey:
    path = _required(env, key)
    # The error names the key only: no path, no file contents, no library text.
    error_message = f"{key} must name a readable RSA private key"
    try:
        private_key = serialization.load_pem_private_key(Path(path).read_bytes(), password=None)
    except (OSError, ValueError, TypeError, UnsupportedAlgorithm):
        raise ConfigError(error_message) from None
    if not isinstance(private_key, RSAPrivateKey):
        raise ConfigError(error_message)
    return private_key


class UnroutedCommands(StrEnum):
    """What a command run outside this instance's routes gets.

    ``REFUSE`` replies with a private refusal; ``IGNORE`` sends no response at
    all, so another instance sharing the bot token can answer instead.
    """

    REFUSE = "refuse"
    IGNORE = "ignore"


class QuestionStyle(StrEnum):
    """How a question's answer box is drawn: one line or several."""

    SHORT = "short"
    PARAGRAPH = "paragraph"


@dataclass(frozen=True)
class Question:
    """One modal question; its label is operator config, not member text."""

    label: str
    style: QuestionStyle
    required: bool


def _unrouted(env: Mapping[str, str], key: str) -> UnroutedCommands:
    try:
        return UnroutedCommands(_required(env, key))
    except ValueError:
        raise ConfigError(f"{key} must be refuse or ignore") from None


@dataclass(frozen=True)
class ProjectConfig:
    """A route's GitHub Project: its number in the route repo's org, and the field and option
    names the bot sets.

    ``track_field`` optionally names the Project's Track single-select (None: no Track row in
    the preview), and ``track_defaults`` pairs an issue type with the Track option name to
    pre-select, in the route file's type order.
    """

    number: int
    status_field: str
    status: str
    effort_field: str
    track_field: str | None = None
    # A tuple of pairs, not a mapping: ProjectConfig is part of a cache key and must stay hashable.
    track_defaults: tuple[tuple[IssueType, str], ...] = ()


@dataclass(frozen=True)
class TargetConfig:
    """One route: an intake channel and the GitHub repo its issues go to, and, optionally, the
    Project its issues are added to."""

    name: str
    channel_id: int
    channel_name: str
    category: str
    github_repo: str
    github_repo_id: int
    labels: Mapping[IssueType, str]
    questions: Mapping[IssueType, tuple[Question, ...]]
    project: ProjectConfig | None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.labels, Mapping)
            or not self.labels
            or not all(isinstance(issue_type, IssueType) for issue_type in self.labels)
        ):
            raise ConfigError("labels must have one entry per IssueType")
        # Copy before wrapping, so a caller's dict can't change the labels later.
        object.__setattr__(self, "labels", MappingProxyType(dict(self.labels)))
        if (
            not isinstance(self.questions, Mapping)
            or set(self.questions) != set(self.labels)
            or not all(
                isinstance(questions, tuple)
                and 1 <= len(questions) <= MAX_QUESTIONS
                and all(isinstance(question, Question) for question in questions)
                for questions in self.questions.values()
            )
        ):
            raise ConfigError("questions must have one entry per IssueType")
        object.__setattr__(self, "questions", MappingProxyType(dict(self.questions)))
        if not (self.project is None or isinstance(self.project, ProjectConfig)):
            raise ConfigError("project must be a ProjectConfig or None")


def _route_value(route: Mapping[str, object], where: str, key: str) -> object:
    if key not in route:
        raise ConfigError(f"{where}.{key} is required")
    return route[key]


def _route_int(route: Mapping[str, object], where: str, key: str) -> int:
    value = _route_value(route, where, key)
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ConfigError(f"{where}.{key} must be a positive integer")
    return value


def _route_str(route: Mapping[str, object], where: str, key: str) -> str:
    value = _route_value(route, where, key)
    if not isinstance(value, str):
        raise ConfigError(f"{where}.{key} must be a string")
    value = value.strip()
    if not value:
        raise ConfigError(f"{where}.{key} is required")
    return value


def _issue_types(document: Mapping[str, object]) -> tuple[IssueType, ...]:
    """Return the file's issue types in file order: ``DEFAULT_TYPES`` with no ``types`` table."""
    if "types" not in document:
        return DEFAULT_TYPES
    tables = document["types"]
    if not isinstance(tables, dict) or not tables:
        raise ConfigError("types must hold at least one [types.<name>] table")
    if len(tables) > MAX_TYPES:
        raise ConfigError(f"types must hold at most {MAX_TYPES} [types.<name>] tables")
    issue_types: list[IssueType] = []
    for name, table in tables.items():
        if not TYPE_NAME_PATTERN.fullmatch(name):
            raise ConfigError(
                f"types has a bad name {name!r}: a type is a Discord command, so use 1 to 32"
                " lowercase letters, digits or -, starting with a letter or digit"
            )
        where = f"types.{name}"
        if name in RESERVED_TYPE_NAMES:
            raise ConfigError(f"{where} can't be used: /{name} is the bot's own command")
        if not isinstance(table, dict):
            raise ConfigError(f"{where} must be a table")
        unknown_keys = sorted(set(table) - TYPE_KEYS)
        if unknown_keys:
            raise ConfigError(f"{where} has unknown key {unknown_keys[0]!r}")
        description = _route_str(table, where, "description")
        if len(description) > TYPE_DESCRIPTION_LIMIT or len(description.splitlines()) > 1:
            raise ConfigError(
                f"{where}.description must be one line of at most"
                f" {TYPE_DESCRIPTION_LIMIT} characters"
            )
        # /help prints it as it is, so an unclosed ``` or ** would change the text after it.
        if not description.isprintable() or set(description) & set("`*_~|"):
            raise ConfigError(
                f"{where}.description must be plain text: no invisible characters and none of ` * _ ~ |"
            )
        band = _route_value(table, where, "starting_band")
        if not isinstance(band, str) or band not in {member.value for member in Complexity}:
            raise ConfigError(f"{where}.starting_band must be S, M, L or XL")
        issue_types.append(IssueType(name, description, Complexity(band)))
    return tuple(issue_types)


def _type_names(types: Sequence[IssueType], word: str) -> str:
    """Join the type names for an error message: ``a``, ``a and b``, ``a, b and c``."""
    *others, last = [issue_type.name for issue_type in types]
    return f"{', '.join(others)} {word} {last}" if others else last


def _undeclared(names: Collection[str], types: Sequence[IssueType]) -> str:
    """Return the end of an error message for a key that is no issue type, or nothing."""
    unknown = sorted(set(names) - {issue_type.name for issue_type in types})
    return f" ({unknown[0]!r} has no table under [types])" if unknown else ""


def _route_labels(
    route: Mapping[str, object], where: str, types: Sequence[IssueType]
) -> dict[IssueType, str]:
    labels = _route_value(route, where, "labels")
    error_message = f"{where}.labels must map {_type_names(types, 'and')} to label names"
    if not isinstance(labels, dict):
        raise ConfigError(error_message)
    if set(labels) != {issue_type.name for issue_type in types}:
        raise ConfigError(error_message + _undeclared(labels, types))
    if not all(isinstance(label, str) and label.strip() for label in labels.values()):
        raise ConfigError(error_message)
    return {issue_type: labels[issue_type.name].strip() for issue_type in types}


def _question(table: object, where_q: str) -> Question:
    if not isinstance(table, dict):
        raise ConfigError(f"{where_q} must be a table")
    unknown_keys = sorted(set(table) - QUESTION_KEYS)
    if unknown_keys:
        raise ConfigError(f"{where_q} has unknown key {unknown_keys[0]!r}")
    label = _route_str(table, where_q, "label")
    if len(label) > QUESTION_LABEL_LIMIT:
        raise ConfigError(f"{where_q}.label must be at most {QUESTION_LABEL_LIMIT} characters")
    style = _route_value(table, where_q, "style")
    if not isinstance(style, str) or style not in {member.value for member in QuestionStyle}:
        raise ConfigError(f"{where_q}.style must be short or paragraph")
    required = _route_value(table, where_q, "required")
    if not isinstance(required, bool):
        raise ConfigError(f"{where_q}.required must be true or false")
    return Question(label, QuestionStyle(style), required)


def _route_questions(
    route: Mapping[str, object], where: str, types: Sequence[IssueType]
) -> dict[IssueType, tuple[Question, ...]]:
    questions = _route_value(route, where, "questions")
    error_message = f"{where}.questions must map {_type_names(types, 'and')} to question lists"
    if not isinstance(questions, dict):
        raise ConfigError(error_message)
    if set(questions) != {issue_type.name for issue_type in types}:
        raise ConfigError(error_message + _undeclared(questions, types))
    if not all(isinstance(tables, list) for tables in questions.values()):
        raise ConfigError(error_message)
    route_questions: dict[IssueType, tuple[Question, ...]] = {}
    for issue_type in types:
        tables = questions[issue_type.name]
        where_type = f"{where}.questions.{issue_type}"
        if not 1 <= len(tables) <= MAX_QUESTIONS:
            raise ConfigError(f"{where_type} must have 1 to {MAX_QUESTIONS} questions")
        type_questions = tuple(
            _question(table, f"{where_type}[{number}]")
            for number, table in enumerate(tables, start=1)
        )
        labels = [question.label for question in type_questions]
        if len(set(labels)) != len(labels):
            raise ConfigError(f"{where_type} labels must be unique")
        route_questions[issue_type] = type_questions
    return route_questions


def _route_track_defaults(
    table: Mapping[str, object],
    where_p: str,
    track_field: str | None,
    types: Sequence[IssueType],
) -> tuple[tuple[IssueType, str], ...]:
    if "track_default" not in table:
        return ()
    if track_field is None:
        raise ConfigError(f"{where_p}.track_default needs track_field")
    defaults = table["track_default"]
    error_message = (
        f"{where_p}.track_default must map {_type_names(types, 'or')} to Track option names"
    )
    if not isinstance(defaults, dict) or not defaults:
        raise ConfigError(error_message)
    undeclared = _undeclared(defaults, types)
    if undeclared:
        raise ConfigError(error_message + undeclared)
    for name in defaults.values():
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(error_message)
    return tuple(
        (issue_type, defaults[issue_type.name].strip())
        for issue_type in types
        if issue_type.name in defaults
    )


def _route_project(
    route: Mapping[str, object], where: str, types: Sequence[IssueType]
) -> ProjectConfig | None:
    # The one optional route key: a route may have no Project.
    if "project" not in route:
        return None
    where_p = f"{where}.project"
    table = route["project"]
    if not isinstance(table, dict):
        raise ConfigError(f"{where_p} must be a table")
    unknown_keys = sorted(set(table) - PROJECT_KEYS)
    if unknown_keys:
        raise ConfigError(f"{where_p} has unknown key {unknown_keys[0]!r}")
    number = _route_int(table, where_p, "number")
    status_field = _route_str(table, where_p, "status_field")
    status = _route_str(table, where_p, "status")
    effort_field = _route_str(table, where_p, "effort_field")
    track_field = _route_str(table, where_p, "track_field") if "track_field" in table else None
    return ProjectConfig(
        number=number,
        status_field=status_field,
        status=status,
        effort_field=effort_field,
        track_field=track_field,
        track_defaults=_route_track_defaults(table, where_p, track_field, types),
    )


def _route(name: str, route: object, org: str, types: Sequence[IssueType]) -> TargetConfig:
    where = f"routes.{name}"
    if not isinstance(route, dict):
        raise ConfigError(f"{where} must be a table")
    unknown_keys = sorted(set(route) - set(ROUTE_KEYS))
    if unknown_keys:
        raise ConfigError(f"{where} has unknown key {unknown_keys[0]!r}")
    # Keys are read in ROUTE_KEYS order, so the first bad one is reported.
    channel_id = _route_int(route, where, "channel_id")
    channel_name = _route_str(route, where, "channel_name")
    category = _route_str(route, where, "category")
    github_repo = _route_str(route, where, "repo")
    if not REPO_PATTERN.fullmatch(github_repo) or any(
        segment in DOT_SEGMENTS for segment in github_repo.split("/")
    ):
        raise ConfigError(f"{where}.repo must be owner/name")
    owner = github_repo.split("/")[0]
    if owner.casefold() != org.casefold():
        raise ConfigError(f"{where}.repo must be in GITHUB_ORG")
    github_repo_id = _route_int(route, where, "repo_id")
    labels = _route_labels(route, where, types)
    questions = _route_questions(route, where, types)
    return TargetConfig(
        name=name,
        channel_id=channel_id,
        channel_name=channel_name,
        category=category,
        github_repo=github_repo,
        github_repo_id=github_repo_id,
        labels=labels,
        questions=questions,
        project=_route_project(route, where, types),
    )


def load_routes(
    path: str, org: str
) -> tuple[tuple[IssueType, ...], Mapping[int, TargetConfig]]:
    """Load the route file: its issue types and one ``[routes.<name>]`` table per intake channel.

    Each optional ``[types.<name>]`` table holds ``description`` and ``starting_band``. The
    tables are the whole set of types, for every route; without any, the types are ``bug`` and
    ``feature`` (``DEFAULT_TYPES``).

    Each route table holds ``channel_id``, ``channel_name``, ``category``, ``repo``
    (``owner/name``, owned by ``org``), ``repo_id``, a ``labels`` table
    and ``questions`` arrays, both keyed by every type name, each array of 1-4
    ``label``/``style``/``required`` tables. Every key is required except the optional
    ``project`` table, whose four keys ``number``, ``status_field``, ``status`` and
    ``effort_field`` are then all required; its ``track_field`` (the Track single-select's
    name) and its ``track_default`` table (a type name → a Track option name, allowed only with
    ``track_field``) are optional.
    Returns the types and a read-only mapping of routes keyed by channel id, both in file
    order. Errors name the key, never the value or file text.
    """
    try:
        with open(path, "rb") as file:
            document = tomllib.load(file)
    except (OSError, ValueError):
        raise ConfigError("ROUTES_PATH must name a readable TOML route file") from None
    unknown_keys = sorted(set(document) - {"routes", "types"})
    if unknown_keys:
        raise ConfigError(f"ROUTES_PATH has unknown key {unknown_keys[0]!r}")
    types = _issue_types(document)
    route_tables = document.get("routes")
    if not isinstance(route_tables, dict) or not route_tables:
        raise ConfigError("ROUTES_PATH must define at least one [routes.<name>] table")
    routes: dict[int, TargetConfig] = {}
    seen: dict[int, str] = {}
    for name, route_table in route_tables.items():
        if not ROUTE_NAME_PATTERN.fullmatch(name):
            raise ConfigError("route names must be lowercase letters, digits, - or _")
        route = _route(name, route_table, org, types)
        if route.channel_id in seen:
            raise ConfigError(
                f"routes.{seen[route.channel_id]} and routes.{name} share channel_id"
            )
        seen[route.channel_id] = name
        routes[route.channel_id] = route
    return types, MappingProxyType(routes)


@dataclass(frozen=True)
class Config:
    """Instance-wide settings, the issue types and the routes, keyed by intake channel id.

    Every route has a label and questions for each of ``types``.
    """

    discord_token: str = field(repr=False)
    guild_id: int
    unrouted: UnroutedCommands
    github_org: str
    github_app_id: int
    github_installation_id: int
    github_private_key: RSAPrivateKey = field(repr=False)
    types: tuple[IssueType, ...]
    routes: Mapping[int, TargetConfig]

    def __post_init__(self) -> None:
        if any(set(route.labels) != set(self.types) for route in self.routes.values()):
            raise ConfigError("every route must have the same issue types")
        # Copy before wrapping (dict() keeps file order), so the routes stay read-only.
        object.__setattr__(self, "routes", MappingProxyType(dict(self.routes)))

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> Config:
        # Keys are read in order, so the first bad one is reported.
        discord_token = _required(env, "DISCORD_TOKEN")
        guild_id = _positive_int(env, "DISCORD_GUILD_ID")
        unrouted = _unrouted(env, "UNROUTED_COMMANDS")
        github_org = _owner(env, "GITHUB_ORG")
        github_app_id = _positive_int(env, "GITHUB_APP_ID")
        github_installation_id = _positive_int(env, "GITHUB_APP_INSTALLATION_ID")
        github_private_key = _rsa_private_key(env, "GITHUB_APP_PRIVATE_KEY_PATH")
        types, routes = load_routes(_required(env, "ROUTES_PATH"), github_org)
        return cls(
            discord_token=discord_token,
            guild_id=guild_id,
            unrouted=unrouted,
            github_org=github_org,
            github_app_id=github_app_id,
            github_installation_id=github_installation_id,
            github_private_key=github_private_key,
            types=types,
            routes=routes,
        )
