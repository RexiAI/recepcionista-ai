"""Property tests: attendee identity, Calendly windowing and retry backoff invariants."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import httpx
from hypothesis import given
from hypothesis import strategies as st

from app.adapters.calendar.attendee import build_attendee
from app.adapters.calendar.calendly import MAX_WINDOW, _windows
from app.adapters.calendar.http_client import MAX_DELAY_SECONDS, ResilientHttpClient
from app.domain.caller import CallerDetails
from app.domain.enums import Language, Urgency
from app.domain.result import Ok

PHONES = st.from_regex(r"\+[1-9][0-9]{1,14}", fullmatch=True)
EMAIL = re.compile(r"[0-9]{2,15}@[a-z0-9.-]+")


def _details(phone: str) -> CallerDetails:
    return CallerDetails("Ana", phone, "1 Main St", "leak", Urgency.SOON, Language.EN)


@given(phone=PHONES)
def test_attendee_email_is_deterministic_and_valid(phone: str) -> None:
    first = build_attendee(_details(phone), "book.example.com")
    second = build_attendee(_details(phone), "book.example.com")
    assert isinstance(first, Ok) and first == second
    assert EMAIL.fullmatch(first.value.email)
    assert first.value.email == f"{phone[1:]}@book.example.com"


@given(
    start=st.datetimes(min_value=datetime(2020, 1, 1), max_value=datetime(2030, 1, 1)),
    span=st.integers(min_value=1, max_value=60 * 24 * 60),
)
def test_windows_cover_range_without_gap_or_overlap(start: datetime, span: int) -> None:
    start = start.replace(tzinfo=timezone.utc)
    end = start + timedelta(minutes=span)
    windows = _windows(start, end)
    assert windows[0][0] == start and windows[-1][1] == end
    assert all(w_end - w_start <= MAX_WINDOW and w_start < w_end for w_start, w_end in windows)
    assert all(a[1] == b[0] for a, b in zip(windows, windows[1:], strict=False))


@given(
    retry_after=st.one_of(st.none(), st.integers(min_value=0, max_value=10**6)),
    jitter=st.floats(min_value=0.0, max_value=1000.0),
)
def test_backoff_never_exceeds_cap(retry_after: int | None, jitter: float) -> None:
    sleeps: list[float] = []
    headers = {} if retry_after is None else {"Retry-After": str(retry_after)}
    transport = httpx.MockTransport(lambda _r: httpx.Response(429, headers=headers))
    client = ResilientHttpClient(transport, sleep=sleeps.append, jitter=lambda: jitter)
    client.request("GET", "https://x.test/")
    assert sleeps and all(0 <= s <= MAX_DELAY_SECONDS for s in sleeps)
