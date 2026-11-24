"""Unit tests for the domain value objects beyond the acceptance scenarios."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.domain.caller import CallerDetails
from app.domain.enums import Language, Urgency
from app.domain.errors import DomainValidationError
from app.domain.events import Slot
from tests.support.builders import TZ, make_details

REQUIRED_TEXT_FIELDS = (
    "name",
    "callback_phone",
    "service_address",
    "problem_description",
)


@pytest.mark.parametrize("field", REQUIRED_TEXT_FIELDS)
def test_every_required_text_field_is_validated(field: str) -> None:
    with pytest.raises(DomainValidationError) as excinfo:
        make_details(**{field: ""})

    assert excinfo.value.field == field


@pytest.mark.parametrize("field", REQUIRED_TEXT_FIELDS)
def test_whitespace_only_is_treated_as_missing(field: str) -> None:
    with pytest.raises(DomainValidationError):
        make_details(**{field: "   "})


def test_error_message_names_the_field() -> None:
    with pytest.raises(DomainValidationError) as excinfo:
        make_details(name="")

    assert "name" in str(excinfo.value)


def test_preferred_time_window_may_be_empty() -> None:
    assert make_details(preferred_time_window="").preferred_time_window == ""


def test_preferred_time_window_is_kept_verbatim() -> None:
    window = "weekday mornings, before 10"

    assert make_details(preferred_time_window=window).preferred_time_window == window


def test_caller_details_is_immutable() -> None:
    details = make_details()

    with pytest.raises(AttributeError):
        details.name = "someone else"  # type: ignore[misc]


def test_us_e164_phone_is_flagged_valid() -> None:
    assert make_details(callback_phone="+13055550100").phone_validated is True


@pytest.mark.parametrize(
    "phone",
    ["3055550100", "+44 20 7946 0958", "305-555-0100", "+1305555010", "call me"],
)
def test_invalid_phone_is_kept_raw_and_flagged_unvalidated(phone: str) -> None:
    details = make_details(callback_phone=phone)

    assert details.callback_phone == phone
    assert details.phone_validated is False


def test_language_parse_accepts_the_closed_set_only() -> None:
    assert Language.parse("EN") is Language.EN
    assert Language.parse("es") is Language.ES


def test_urgency_parse_rejects_an_unknown_value() -> None:
    with pytest.raises(DomainValidationError):
        Urgency.parse("YESTERDAY")


def test_language_is_a_closed_set() -> None:
    values = {member.value for member in Language}

    assert values == {"EN", "ES"}


def test_slot_rejects_an_empty_window() -> None:
    start = datetime(2026, 11, 24, 9, 0, tzinfo=TZ)

    with pytest.raises(DomainValidationError):
        Slot(start=start, end=start)


def test_slot_must_be_ordered() -> None:
    start = datetime(2026, 11, 24, 9, 0, tzinfo=TZ)

    with pytest.raises(DomainValidationError):
        Slot(start=start, end=start - timedelta(hours=1))


def test_caller_details_defaults_to_no_preferred_window() -> None:
    details = CallerDetails(
        name="Pat",
        callback_phone="+13055550100",
        service_address="1 Main St",
        problem_description="leaky faucet",
        urgency=Urgency.QUOTE,
        preferred_language=Language.ES,
    )

    assert details.preferred_time_window == ""
