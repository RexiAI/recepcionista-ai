"""Unit tests for the shared timestamp policy."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.domain.timestamps import ensure_utc
from tests.support.builders import TZ


def test_a_naive_timestamp_is_read_as_utc() -> None:
    naive = datetime(2026, 11, 24, 14, 0)

    assert ensure_utc(naive) == datetime(2026, 11, 24, 14, 0, tzinfo=UTC)


def test_an_aware_timestamp_is_converted_to_utc() -> None:
    miami = datetime(2026, 11, 24, 9, 0, tzinfo=TZ)

    actual = ensure_utc(miami)

    expected = datetime(2026, 11, 24, 14, 0, tzinfo=UTC)
    assert actual == expected
    assert actual.utcoffset() == timedelta(0)
