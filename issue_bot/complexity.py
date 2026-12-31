"""The documented S/M/L/XL complexity rules (see docs/COMPLEXITY.md); pure, and never logs."""

from collections.abc import Sequence
from enum import StrEnum


class Complexity(StrEnum):
    """A report's complexity band, smallest first (the order the preview's buttons use)."""

    S = "S"
    M = "M"
    L = "L"
    XL = "XL"


RAISE_ONE_AT = 800  # total answer characters that raise the band one step
RAISE_TWO_AT = 2000  # total answer characters that raise the band two steps


def rate(starting_band: Complexity, answers: Sequence[tuple[str, str]]) -> Complexity:
    """Rate a report from its type's starting band and the total stripped length of its answers,
    capped at XL."""
    length = sum(len(answer.strip()) for _, answer in answers)
    steps = (length >= RAISE_ONE_AT) + (length >= RAISE_TWO_AT)
    bands = list(Complexity)
    position = bands.index(starting_band) + steps
    return bands[min(position, len(bands) - 1)]


def complexity_label(band: Complexity) -> str:
    """Return the GitHub label a band is filed with."""
    return f"complexity:{band}"
