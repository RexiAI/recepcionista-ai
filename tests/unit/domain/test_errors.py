"""The one error→wire-code mapping every response surface shares."""

from __future__ import annotations

from app.domain.errors import CalendarError, CalendarErrorKind, SmsError, SmsErrorKind, error_code


def test_error_code_returns_the_kind_of_a_calendar_failure() -> None:
    given = CalendarError(CalendarErrorKind.SLOT_TAKEN, "slot is no longer free")

    actual = error_code(given)

    assert actual == "SLOT_TAKEN"


def test_error_code_returns_the_kind_of_an_sms_failure() -> None:
    given = SmsError(SmsErrorKind.INVALID_RECIPIENT, "empty recipient")

    actual = error_code(given)

    assert actual == "INVALID_RECIPIENT"


def test_error_code_returns_none_when_there_was_no_failure() -> None:
    actual = error_code(None)

    assert actual is None
