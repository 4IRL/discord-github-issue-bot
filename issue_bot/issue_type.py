"""The kinds of issue the bot files; each is one slash command and one target label per route.

The set comes from the route file's ``[types.<name>]`` tables (``issue_bot.config``), or is
``DEFAULT_TYPES`` when the file has none.
"""

from dataclasses import dataclass

from issue_bot.complexity import Complexity


@dataclass(frozen=True)
class IssueType:
    """The kind of issue a report files; operator config, not member text.

    ``name`` is the slash command and the key of a route's labels, questions and Track defaults,
    and ``str()`` returns it. ``description`` is the command's description in Discord and in
    ``/help``, and ``starting_band`` is where a report's complexity rating starts.
    """

    name: str
    description: str
    starting_band: Complexity

    def __str__(self) -> str:
        return self.name


# The types of a route file written before [types] existed: it must keep working unchanged.
BUG = IssueType("bug", "Report a bug as a GitHub issue", Complexity.S)
FEATURE = IssueType("feature", "Report a feature as a GitHub issue", Complexity.M)
DEFAULT_TYPES = (BUG, FEATURE)
