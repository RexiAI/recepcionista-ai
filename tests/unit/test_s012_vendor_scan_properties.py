"""Spec 012 properties: the vendor scan flags vendor tokens and only those."""

from __future__ import annotations

import tempfile
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from tests.support.deploy import VENDOR_TOKENS, vendor_hits, vendor_violations

_ROLE_WORDS = ("CALENDAR", "MESSAGING", "STT", "LLM", "API", "KEY", "TOKEN", "SECRET", "HOST")
_PADDING = st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_", max_size=8)

role_names = st.lists(st.sampled_from(_ROLE_WORDS), min_size=1, max_size=4).map("_".join)
vendor_names = st.builds(
    lambda pre, token, post: f"X{pre}{token.upper()}{post}",
    _PADDING,
    st.sampled_from(VENDOR_TOKENS + ("calcom", "calendly", "meta", "twilio")),
    _PADDING,
)


def _violations_for(name: str) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        sample = Path(tmp) / "sample.env"
        sample.write_text(f"{name}=1\n", encoding="utf-8")
        return vendor_violations([sample])


@given(role_names)
def test_s012_role_named_env_names_are_never_flagged(name: str) -> None:
    assert vendor_hits(name) == []
    assert _violations_for(name) == []


@given(vendor_names)
def test_s012_names_with_a_vendor_token_are_always_flagged(name: str) -> None:
    assert vendor_hits(name) != []
    assert _violations_for(name) == [f"sample.env: {name}"]
