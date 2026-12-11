"""Acceptance tests for spec 004 AC-003-01 .. AC-003-07 — calendar port per staff."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import httpx

from app.adapters.calendar.calcom import CalcomCalendarGateway
from app.adapters.calendar.calendly import CalendlyCalendarGateway
from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.domain.errors import CalendarErrorKind
from app.domain.events import Slot
from app.domain.result import Err, Ok
from tests.support.builders import make_details
from tests.support.calendar_stubs import (
    API_KEY,
    Recorder,
    json_reply,
    make_http,
    provider_tenant,
)
from tests.support.dates import future_date

START = datetime.combine(future_date(), time(0, 0), tzinfo=UTC)
DAY = START.date().isoformat()
STAFF = [
    {"name": "Ana", "provider_id": "ana", "event_type_id": "111"},
    {"name": "Luis", "provider_id": "luis", "event_type_id": "222"},
]


def slots_body(*starts: str) -> dict[str, object]:
    return {"status": "success", "data": {DAY: [{"start": s} for s in starts]}}


class ByEventType:
    """Routes Cal.com slot requests to a per-event-type reply."""

    def __init__(self, replies: dict[str, dict[str, object]]) -> None:
        self.replies = replies
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return json_reply(200, self.replies[request.url.params["eventTypeId"]])


def calcom(router: object) -> CalcomCalendarGateway:
    config = provider_tenant("calcom", staff=STAFF)
    return CalcomCalendarGateway(config, API_KEY, make_http(router))  # type: ignore[arg-type]


def test_ac_003_01_filter_by_staff() -> None:
    router = ByEventType(
        {"111": slots_body(f"{DAY}T10:00:00Z"), "222": slots_body(f"{DAY}T09:00:00Z")}
    )

    actual = calcom(router).list_free_slots(START, START + timedelta(days=1), staff_id="ana")

    assert isinstance(actual, Ok)
    assert [s.staff_id for s in actual.value] == ["ana"]
    assert len(router.requests) == 1


def test_ac_003_02_all_staff_merged_and_sorted() -> None:
    router = ByEventType(
        {
            "111": slots_body(f"{DAY}T10:00:00Z"),
            "222": slots_body(f"{DAY}T10:00:00Z", f"{DAY}T09:00:00Z"),
        }
    )

    actual = calcom(router).list_free_slots(START, START + timedelta(days=1))

    assert isinstance(actual, Ok)
    assert [(s.start.hour, s.staff_id) for s in actual.value] == [
        (9, "luis"),
        (10, "ana"),
        (10, "luis"),
    ]


def test_ac_003_03_unknown_staff() -> None:
    recorder = Recorder(json_reply(200, {}))
    gateway = CalendlyCalendarGateway(provider_tenant("calendly"), API_KEY, make_http(recorder))

    actual = gateway.list_free_slots(START, START + timedelta(days=1), staff_id="zoe")

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_STAFF
    assert recorder.requests == []


def test_ac_003_04_range_end_before_start() -> None:
    recorder = Recorder(json_reply(200, {}))
    gateway = CalcomCalendarGateway(provider_tenant("calcom"), API_KEY, make_http(recorder))

    actual = gateway.list_free_slots(START, START)

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.INVALID_RANGE
    assert recorder.requests == []


def test_ac_003_05_range_beyond_horizon() -> None:
    data = provider_tenant("calcom").model_dump()
    data["slots"]["booking_horizon_days"] = 7
    recorder = Recorder(json_reply(200, {}))
    config = type(provider_tenant("calcom")).model_validate(data)
    gateway = CalcomCalendarGateway(config, API_KEY, make_http(recorder))

    actual = gateway.list_free_slots(START, START + timedelta(days=8))

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.INVALID_RANGE
    assert recorder.requests == []


def test_ac_003_06_book_without_staff() -> None:
    recorder = Recorder(json_reply(200, {}))
    gateway = CalendlyCalendarGateway(provider_tenant("calendly"), API_KEY, make_http(recorder))
    slot = Slot(START, START + timedelta(minutes=30))

    actual = gateway.book(slot, make_details(callback_phone="+34600111222"))

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_STAFF
    assert recorder.requests == []


def test_ac_003_07_in_memory_ignores_staff() -> None:
    gateway = InMemoryCalendarGateway(timedelta(minutes=30), ZoneInfo("Europe/Madrid"))
    end = START + timedelta(hours=1)

    with_staff = gateway.list_free_slots(START, end, staff_id="anyone")
    without = gateway.list_free_slots(START, end)

    assert isinstance(with_staff, Ok)
    assert with_staff == without
    assert len(with_staff.value) == 2
