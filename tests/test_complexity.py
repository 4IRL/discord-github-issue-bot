from pathlib import Path

import pytest

from issue_bot.complexity import (
    RAISE_ONE_AT,
    RAISE_TWO_AT,
    Complexity,
    complexity_label,
    rate,
)
from issue_bot.issue_type import BUG, DEFAULT_TYPES, FEATURE, IssueType

COMPLEXITY_DOC = Path(__file__).resolve().parent.parent / "docs" / "COMPLEXITY.md"


def test_empty_answers_rate_the_starting_band() -> None:
    assert rate(BUG.starting_band, ()) is Complexity.S
    assert rate(FEATURE.starting_band, ()) is Complexity.M


@pytest.mark.parametrize(
    ("issue_type", "length", "expected"),
    [
        (BUG, 799, Complexity.S),
        (BUG, 800, Complexity.M),
        (BUG, 1999, Complexity.M),
        (BUG, 2000, Complexity.L),
        (FEATURE, 799, Complexity.M),
        (FEATURE, 800, Complexity.L),
        (FEATURE, 2000, Complexity.XL),
        (FEATURE, 5000, Complexity.XL),
    ],
)
def test_rate_boundaries(issue_type: IssueType, length: int, expected: Complexity) -> None:
    assert rate(issue_type.starting_band, (("Q", "x" * length),)) is expected


def test_rate_starts_at_any_declared_band() -> None:
    assert rate(Complexity.L, ()) is Complexity.L
    assert rate(Complexity.L, (("Q", "x" * 800),)) is Complexity.XL
    assert rate(Complexity.XL, (("Q", "x" * 2000),)) is Complexity.XL


def test_length_is_summed_across_answers() -> None:
    assert rate(BUG.starting_band, (("Q1", "x" * 400), ("Q2", "x" * 400))) is Complexity.M


def test_blank_and_whitespace_answers_add_nothing() -> None:
    assert rate(BUG.starting_band, (("Device", ""), ("Q", "x" * 799))) is Complexity.S
    assert rate(BUG.starting_band, (("Q", " " * 900),)) is Complexity.S
    assert rate(BUG.starting_band, (("Q", "x" * 798 + " " * 4),)) is Complexity.S


def test_complexity_label_and_band_order() -> None:
    assert complexity_label(Complexity.XL) == "complexity:XL"
    assert [str(band) for band in Complexity] == ["S", "M", "L", "XL"]


def test_complexity_doc_matches_the_rules() -> None:
    text = COMPLEXITY_DOC.read_text()
    assert f"at least {RAISE_ONE_AT} characters raises the band one step" in text
    assert f"at least {RAISE_TWO_AT} characters raises it two steps" in text
    for issue_type in DEFAULT_TYPES:
        assert f"`{issue_type}` starts at {issue_type.starting_band}" in text
