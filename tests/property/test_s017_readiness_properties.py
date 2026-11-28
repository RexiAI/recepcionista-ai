"""Spec 017 property tests: readiness parsing and port ownership hold for arbitrary input.

The unit and acceptance tests pin individual values; these assert the invariants behind
AC-017-01, AC-017-02 and AC-017-06 across generated input: a deadline is accepted exactly when it
is a positive number, and simultaneously open listening sockets never share a port.
"""

from __future__ import annotations

import os
from contextlib import ExitStack
from unittest.mock import patch

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.support import readiness

# No non-empty string from this alphabet can parse as a float: it has no digits, and it lacks the
# letters that spell the one alphabetic value float() accepts (inf, infinity, nan).
NON_NUMERIC_TEXT = st.text(alphabet="abxyz!@# ", min_size=1)
POSITIVE_NUMBERS = st.floats(
    min_value=0, max_value=1e12, exclude_min=True, allow_nan=False, allow_infinity=False
)
ZERO_OR_NEGATIVE = st.floats(max_value=0, allow_nan=False, allow_infinity=False)


@given(POSITIVE_NUMBERS)
def test_s017_deadline_accepts_positive_numbers(value: float) -> None:
    with patch.dict(os.environ, {readiness.DEADLINE_ENV: repr(value)}):
        assert readiness.deadline_seconds() == value


@given(ZERO_OR_NEGATIVE)
def test_s017_deadline_rejects_zero_and_negative_numbers(value: float) -> None:
    with (
        patch.dict(os.environ, {readiness.DEADLINE_ENV: repr(value)}),
        pytest.raises(ValueError) as invalid,
    ):
        readiness.deadline_seconds()

    assert readiness.DEADLINE_ENV in str(invalid.value)
    assert repr(value) in str(invalid.value)


@given(NON_NUMERIC_TEXT)
def test_s017_deadline_rejects_non_numeric_text(raw: str) -> None:
    with (
        patch.dict(os.environ, {readiness.DEADLINE_ENV: raw}),
        pytest.raises(ValueError) as invalid,
    ):
        readiness.deadline_seconds()

    assert readiness.DEADLINE_ENV in str(invalid.value)


@given(st.integers(min_value=2, max_value=12))
def test_s017_simultaneous_listening_sockets_bind_distinct_ports(count: int) -> None:
    with ExitStack() as sockets:
        ports = [
            sockets.enter_context(readiness.listening_socket()).getsockname()[1]
            for _ in range(count)
        ]

    assert len(set(ports)) == count
