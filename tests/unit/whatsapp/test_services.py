"""Unit tests for the WhatsApp services' internal branches."""

from __future__ import annotations

import httpx

from app.adapters.messaging.meta_cloud import MetaCloudMessagingGateway
from app.core.tenant_config import TenantConfig
from app.domain.messaging import Button, MessagingErrorCode
from app.domain.result import Err
from app.domain.whatsapp import FollowUpOutcome, FollowUpReason, InboundReply
from app.services.followup import MissedCallFollowUpService
from app.services.whatsapp_inbound import InboundReplyRouter
from tests.support.whatsapp import CALLER, WaRig, slot, wa_data


def reply(rid: str, wamid: str = "w1", name: str | None = "María") -> InboundReply:
    return InboundReply(wamid, CALLER, rid, name)


def test_router_runs_the_whole_booking_conversation(wa: WaRig) -> None:
    wa.calendar.slots = [slot(2, 10)]
    router = InboundReplyRouter(wa.store, wa.clock)

    router.handle(wa.tenant, reply("see_slots", "w1"))
    row_id = wa.messaging.messages[-1].rows[0].id
    router.handle(wa.tenant, reply(row_id, "w2"))
    yes_id = wa.messaging.messages[-1].buttons[0].id
    router.handle(wa.tenant, reply(yes_id, "w3"))

    assert len(wa.calendar.booked) == 1
    assert wa.calendar.booked[0][1].name == "María"


def test_router_no_button_reoffers_and_unknown_id_is_ignored(wa: WaRig) -> None:
    wa.calendar.slots = [slot(2, 10)]
    router = InboundReplyRouter(wa.store, wa.clock)

    router.handle(wa.tenant, reply("no:whatever", "w1"))
    router.handle(wa.tenant, reply("garbage", "w2"))

    assert [m.kind for m in wa.messaging.messages] == ["list"]


def test_followup_without_template_is_a_send_failure(wa: WaRig) -> None:
    wa.with_config(whatsapp=wa.tenant.config.whatsapp.model_copy(update={"templates": {}}))

    outcome = MissedCallFollowUpService(wa.store, wa.clock).handle(
        wa.tenant, "CA1", CALLER, FollowUpReason.MISSED_CALL
    )

    assert outcome is FollowUpOutcome.SEND_FAILED
    assert wa.messaging.messages == []


def test_followup_outcomes_are_reported(wa: WaRig) -> None:
    service = MissedCallFollowUpService(wa.store, wa.clock)

    assert (
        service.handle(wa.tenant, "CA1", CALLER, FollowUpReason.MISSED_CALL) is FollowUpOutcome.SENT
    )
    assert (
        service.handle(wa.tenant, "CA1", CALLER, FollowUpReason.MISSED_CALL)
        is FollowUpOutcome.DUPLICATE
    )
    assert (
        service.handle(wa.tenant, "CA2", "anonymous", FollowUpReason.MISSED_CALL)
        is FollowUpOutcome.ANONYMOUS
    )


def test_meta_template_with_too_many_buttons_is_rejected_before_http() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200)

    config = TenantConfig.model_validate(wa_data())
    gateway = MetaCloudMessagingGateway(
        config, "tok", httpx.Client(transport=httpx.MockTransport(handler))
    )

    result = gateway.send_template(CALLER, "t", {}, [Button(str(i), "x") for i in range(4)])

    assert isinstance(result, Err) and result.error.code is MessagingErrorCode.TOO_MANY_BUTTONS
    assert calls == []
