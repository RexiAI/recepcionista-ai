"""Property tests: phone-number hygiene scan and skip-reason formatting (008)."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from tests.e2e.support import missing_reason
from tests.unit.test_s008_repo_hygiene import PLACEHOLDER_PREFIXES, foreign_numbers

NOISE = st.text(alphabet=st.characters(blacklist_characters="+", blacklist_categories=("Nd",)))
REAL = st.from_regex(r"\+[2-9][0-9]{9,13}", fullmatch=True).filter(
    lambda n: not n.startswith(PLACEHOLDER_PREFIXES)
)
FAKE = st.sampled_from(PLACEHOLDER_PREFIXES).flatmap(
    lambda prefix: st.from_regex(r"[0-9]{3,6}", fullmatch=True).map(lambda tail: prefix + tail)
)
VARS = st.lists(st.from_regex(r"[A-Z][A-Z0-9_]{0,12}", fullmatch=True), min_size=1)


@given(REAL, NOISE, NOISE)
def test_s008_scan_flags_injected_number(number: str, before: str, after: str) -> None:
    assert number in foreign_numbers(f"{before} {number} {after}")


@given(FAKE, NOISE, NOISE)
def test_s008_scan_never_flags_allowlisted_numbers(number: str, before: str, after: str) -> None:
    assert foreign_numbers(f"{before} {number} {after}") == []


@given(VARS)
def test_s008_skip_reason_lists_every_var_sorted_unique(names: list[str]) -> None:
    listed = missing_reason(names).removeprefix("missing env var(s): ").split(", ")
    assert listed == sorted(set(names))
