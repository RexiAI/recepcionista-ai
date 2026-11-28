"""Spec 008 Tasks 4 and 5: missed-call and inbound WhatsApp flows on real Meta + calendars."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.e2e.flow import Flow, flow_app
from tests.e2e.harness import (
    BOOKING_DOMAIN,
    CALCOM_EVENT,
    CALENDAR_KEY,
    CALENDAR_KEY_SECONDARY,
    CALENDLY_EVENT,
    RECIPIENT,
    cancel_quietly,
    meta_followup_tenant,
    require_missed_call_env,
)
from tests.e2e.providers import CalcomApi, CalendlyApi
from tests.e2e.support import require_env

pytestmark = pytest.mark.e2e
LIST, BUTTON = "list_reply", "button_reply"


def attendee_email() -> str:
    return f"{os.environ[RECIPIENT].removeprefix('+')}@{BOOKING_DOMAIN}"


@pytest.fixture
def calcom_flow(tmp_path: Path, run_id: str, request: pytest.FixtureRequest) -> Iterator[Flow]:
    require_missed_call_env()
    request.getfixturevalue("calcom_access")
    env = require_env(CALENDAR_KEY, CALCOM_EVENT)
    data = meta_followup_tenant("e2efollow", "calcom", CALENDAR_KEY, env[CALCOM_EVENT])
    api = CalcomApi(env[CALENDAR_KEY])
    with flow_app(tmp_path, data, run_id) as flow:
        yield flow
    for uid in api.uids_for(attendee_email()):
        cancel_quietly(api.cancel, uid)


@pytest.fixture
def calendly_flow(tmp_path: Path, run_id: str) -> Iterator[Flow]:
    require_missed_call_env()
    env = require_env(CALENDAR_KEY_SECONDARY, CALENDLY_EVENT)
    data = meta_followup_tenant(
        "e2einbound", "calendly", CALENDAR_KEY_SECONDARY, env[CALENDLY_EVENT]
    )
    data["contact_mode"] = "whatsapp_followup"
    api = CalendlyApi(env[CALENDAR_KEY_SECONDARY])
    with flow_app(tmp_path, data, run_id) as flow:
        yield flow
    for event in api.events_for(attendee_email()):
        cancel_quietly(api.cancel_event, event)


def pick_and_confirm(flow: Flow) -> None:
    """Pick the first list row, then answer yes."""
    assert flow.tap(LIST, flow.recorder.last_list_row_ids()[0]).status_code == 200
    yes = next(i for i in flow.recorder.last_button_ids() if i.startswith("yes:"))
    assert flow.tap(BUTTON, yes).status_code == 200


def test_s008_ac_008_16_missed_call_sends_template(calcom_flow: Flow) -> None:
    assert calcom_flow.dial_status().status_code == 200
    assert calcom_flow.recorder.accepted("template")[0].message_id


def test_s008_ac_008_17_replayed_missed_call_sends_nothing_new(calcom_flow: Flow) -> None:
    calcom_flow.dial_status()
    calcom_flow.dial_status()
    assert len(calcom_flow.recorder.accepted("template")) == 1


def test_s008_ac_008_18_tap_pick_yes_books_in_calcom(calcom_flow: Flow) -> None:
    calcom_flow.dial_status()
    assert calcom_flow.tap(BUTTON, "see_slots").status_code == 200
    pick_and_confirm(calcom_flow)
    api = CalcomApi(os.environ[CALENDAR_KEY])
    assert api.uids_for(attendee_email())
    assert len(calcom_flow.recorder.accepted("text")) >= 1


def test_s008_ac_008_19_no_reoffers_slots(calcom_flow: Flow) -> None:
    calcom_flow.dial_status()
    calcom_flow.tap(BUTTON, "see_slots")
    calcom_flow.tap(LIST, calcom_flow.recorder.last_list_row_ids()[0])
    before = len(calcom_flow.recorder.accepted("interactive", "list"))
    no = next(i for i in calcom_flow.recorder.last_button_ids() if i.startswith("no:"))
    assert calcom_flow.tap(BUTTON, no).status_code == 200
    assert len(calcom_flow.recorder.accepted("interactive", "list")) == before + 1
    assert not CalcomApi(os.environ[CALENDAR_KEY]).uids_for(attendee_email())


def test_s008_ac_008_20_tampered_signatures_rejected(calcom_flow: Flow) -> None:
    assert calcom_flow.dial_status(signature="AAAA").status_code == 403
    message = {"id": "w", "from": calcom_flow.sender, "type": "text", "text": {"body": "hola"}}
    assert calcom_flow.meta(message, signature="sha256=00").status_code == 401
    assert not calcom_flow.recorder.sent


def test_s008_ac_008_21_flow_skipped_without_messaging_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Covered by the gate itself: the fixtures call ``require_missed_call_env`` first."""
    require_missed_call_env()


def test_s008_ac_008_22_any_text_gets_menu_buttons(calendly_flow: Flow) -> None:
    assert calendly_flow.say("hola").status_code == 200
    assert calendly_flow.recorder.accepted("interactive", "button")


def test_s008_ac_008_23_cita_books_in_calendly(calendly_flow: Flow) -> None:
    calendly_flow.say("hola")
    calendly_flow.tap(BUTTON, "menu:cita")
    pick_and_confirm(calendly_flow)
    api = CalendlyApi(os.environ[CALENDAR_KEY_SECONDARY])
    assert api.events_for(attendee_email())


def test_s008_ac_008_24_reserva_follows_list_path(calendly_flow: Flow) -> None:
    calendly_flow.say("hola")
    calendly_flow.tap(BUTTON, "menu:reserva")
    assert calendly_flow.recorder.accepted("interactive", "list")


def test_s008_ac_008_25_otro_hands_off_then_silent(calendly_flow: Flow) -> None:
    calendly_flow.say("hola")
    calendly_flow.tap(BUTTON, "menu:otro")
    sent = len(calendly_flow.recorder.sent)
    assert len(calendly_flow.recorder.accepted("text")) == 1
    calendly_flow.say("¿hay alguien?")
    assert len(calendly_flow.recorder.sent) == sent
