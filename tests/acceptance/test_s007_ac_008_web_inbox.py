"""Acceptance tests for spec 007 AC-008-01 .. AC-008-11 — the tokenised web inbox."""

from __future__ import annotations

from contextlib import AbstractContextManager
from datetime import timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode

from fastapi.testclient import TestClient
from httpx import Response

from app.domain.conversation import ConversationState, MessageDirection
from app.domain.messaging import MessagingError, MessagingErrorCode
from app.domain.result import Err
from tests.support.whatsapp import (
    CALLER,
    TOKEN_A,
    TOKEN_B,
    HttpRig,
    csrf_for,
    hand_off,
    inbox_handoff,
    wa_app,
)

SECOND = {
    "tenant_id": "t2",
    "display_name": "Otra Peluquería",
    "whatsapp": {"provider": "in_memory", "phone_number_id": "222"},
    "handoff": inbox_handoff(TOKEN_B),
}
DIGITS = CALLER.removeprefix("+")
FORM = {"content-type": "application/x-www-form-urlencoded"}


def app(tmp_path: Path) -> AbstractContextManager[HttpRig]:
    return wa_app(tmp_path, handoff=inbox_handoff(TOKEN_A), extra_tenants=[SECOND])


def page(client: TestClient, token: str = TOKEN_A, query: str = "") -> str:
    return str(client.get(f"/v1/inbox/{token}{query}").text)


def conversation_url(token: str = TOKEN_A, phone: str = DIGITS) -> str:
    return f"/v1/inbox/{token}/c/{phone}"


def post(rig: HttpRig, suffix: str, fields: dict[str, str]) -> Response:
    response: Response = rig.client.post(
        conversation_url() + suffix,
        content=urlencode(fields),
        headers=FORM,
        follow_redirects=False,
    )
    return response


def reply(rig: HttpRig, text: str, csrf: str | None = None) -> Response:
    token = csrf if csrf is not None else csrf_for(TOKEN_A, CALLER)
    return post(rig, "/reply", {"text": text, "csrf": token})


def test_ac_008_01_valid_token_lists_only_that_tenants_conversations(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        hand_off(rig.wa, "+34600000001", hours_ago=5)
        hand_off(rig.wa, "+34600000002", hours_ago=1)
        hand_off(rig.others[0], "+34600000003", tenant_id="t2")

        html = page(rig.client)

    assert "34600000001" in html and "34600000002" in html and "34600000003" not in html
    assert html.index("34600000002") < html.index("34600000001")


def test_ac_008_02_unknown_or_missing_token_reveals_nothing(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        hand_off(rig.wa, CALLER)
        wrong = rig.client.get("/v1/inbox/not-a-token")
        missing = rig.client.get("/v1/inbox")
        wrong_conv = rig.client.get(conversation_url("not-a-token"))

    for response in (wrong, missing, wrong_conv):
        assert response.status_code == 404
        assert "Peluquería" not in response.text and DIGITS not in response.text


def test_ac_008_03_unconfigured_token_fails_closed(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        statuses = [
            rig.client.get("/v1/inbox").status_code,
            rig.client.get("/v1/inbox/anything").status_code,
            rig.client.get(conversation_url("anything")).status_code,
        ]

    assert statuses == [503, 503, 503]


def test_ac_008_04_owner_reply_is_sent_and_extends_silence(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        hand_off(rig.wa, CALLER, hours_ago=3)

        response = reply(rig, "Hola, dime")
        conv = rig.wa.conversations.get("t1", CALLER)
        logged = rig.wa.conversations.messages("t1", CALLER)

    assert response.status_code == 303
    assert [(m.kind, m.to, m.body) for m in rig.wa.messaging.messages] == [
        ("text", CALLER, "Hola, dime")
    ]
    assert conv.last_activity_at == rig.wa.now and conv.state is ConversationState.HANDED_OFF
    assert [(m.direction, m.text) for m in logged] == [(MessageDirection.OWNER_REPLY, "Hola, dime")]


def test_ac_008_05_empty_reply_is_rejected_with_a_localised_error(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        hand_off(rig.wa, CALLER)

        response = reply(rig, "   ")

    assert response.status_code == 422
    assert "El mensaje no puede estar vacío" in response.text
    assert rig.wa.messaging.messages == []


def test_ac_008_06_reply_without_valid_csrf_is_forbidden(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        hand_off(rig.wa, CALLER)
        missing = post(rig, "/reply", {"text": "hola"})
        wrong = reply(rig, "hola", csrf="0" * 64)
        other_phone = reply(rig, "hola", csrf=csrf_for(TOKEN_A, "+34699999999"))

    assert [r.status_code for r in (missing, wrong, other_phone)] == [403, 403, 403]
    assert rig.wa.messaging.messages == []


def test_ac_008_07_customer_content_is_escaped(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        hand_off(rig.wa, CALLER)
        rig.wa.conversations.log_message(
            "t1", CALLER, MessageDirection.CUSTOMER, "<script>x</script>", rig.wa.now, "w1"
        )

        html = rig.client.get(conversation_url()).text

    assert "&lt;script&gt;" in html and "<script>x" not in html


class Tap(HTMLParser):
    """Collects interactive elements and the class names they carry."""

    def __init__(self) -> None:
        super().__init__()
        self.interactive: list[dict[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        hidden = tag == "input" and values.get("type") == "hidden"
        if tag in {"a", "button", "input", "textarea"} and not hidden:
            self.interactive.append(values)


def test_ac_008_08_mobile_first_targets(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        hand_off(rig.wa, CALLER)
        pages = [page(rig.client), rig.client.get(conversation_url()).text]

    for html in pages:
        assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in html
        assert "min-height:44px" in html and "min-width:44px" in html
        parser = Tap()
        parser.feed(html)
        assert parser.interactive
        assert all("tap" in (el.get("class") or "").split() for el in parser.interactive)


def test_ac_008_09_bilingual_ui(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        hand_off(rig.wa, CALLER)
        default = page(rig.client)
        english = page(rig.client, query="?lang=en")
        garbage = page(rig.client, query="?lang=xx")

    assert "Conversaciones" in default and "Conversations" not in default
    assert "Conversations" in english and "Conversaciones" not in english
    assert "Conversaciones" in garbage


def test_ac_008_10_meta_rejection_is_shown_and_message_not_recorded(tmp_path: Path) -> None:
    rejected = Err(MessagingError(MessagingErrorCode.UPSTREAM_REJECTED, "outside window"))
    with app(tmp_path) as rig:
        rig.wa.messaging.send_text = lambda to, body: rejected  # type: ignore[method-assign]
        hand_off(rig.wa, CALLER, hours_ago=3)

        response = reply(rig, "Hola")
        conv = rig.wa.conversations.get("t1", CALLER)
        logged = rig.wa.conversations.messages("t1", CALLER)

    assert response.status_code == 502
    assert "No se pudo enviar" in response.text and "outside window" not in response.text
    assert logged == [] and conv.last_activity_at == rig.wa.now - timedelta(hours=3)


def test_ac_008_11_conversation_history_in_timestamp_order(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        hand_off(rig.wa, CALLER)
        log = rig.wa.conversations.log_message
        now = rig.wa.now
        log("t1", CALLER, MessageDirection.OWNER_REPLY, "tercero", now + timedelta(minutes=2), "")
        log("t1", CALLER, MessageDirection.CUSTOMER, "primero", now, "w1")
        log("t1", CALLER, MessageDirection.OWNER_ECHO, "segundo", now + timedelta(minutes=1), "e1")

        html = rig.client.get(conversation_url()).text

    assert html.index("primero") < html.index("segundo") < html.index("tercero")
    for direction in ("customer", "owner_echo", "owner_reply"):
        assert f'data-direction="{direction}"' in html


def test_reset_reactivates_without_sending(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        hand_off(rig.wa, CALLER)

        forged = post(rig, "/reset", {"csrf": "bad"})
        response = post(rig, "/reset", {"csrf": csrf_for(TOKEN_A, CALLER)})
        state = rig.wa.conversations.get("t1", CALLER).state

    assert response.status_code == 303 and state is ConversationState.IDLE
    assert forged.status_code == 403
    assert rig.wa.messaging.messages == []


def test_conversation_of_another_tenant_or_not_handed_off_is_404(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        hand_off(rig.others[0], CALLER, tenant_id="t2")
        not_handed = rig.client.get(conversation_url())
        cross = rig.client.get(conversation_url(TOKEN_A))
        reply_to_idle = reply(rig, "hola")

    assert not_handed.status_code == cross.status_code == 404
    assert reply_to_idle.status_code == 404
    assert rig.wa.messaging.messages == []


def test_malformed_phone_in_path_is_404(tmp_path: Path) -> None:
    with app(tmp_path) as rig:
        assert rig.client.get(conversation_url(phone="abc")).status_code == 404
