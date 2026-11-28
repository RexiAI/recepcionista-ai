"""Property tests: the booking_url contract and the link-only offer invariant (spec 014)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import urlunsplit

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError
from sqlmodel import Session

from app.core.tenant_config import TenantConfig
from app.domain.message_catalog import ENGLISH, SPANISH
from app.domain.whatsapp import FlowOutcome, FollowUpOutcome, FollowUpReason
from app.services.followup import MissedCallFollowUpService
from app.services.slot_offer import SlotOfferService
from tests.support.builders import make_tenant_data
from tests.support.db import make_engine
from tests.support.whatsapp import CALLER, WaRig, build_rig

HOSTS = st.from_regex(r"[a-z][a-z0-9-]{0,15}(\.[a-z][a-z0-9-]{0,15}){1,2}", fullmatch=True)
PATH = st.from_regex(r"(/[a-z0-9-]{1,12}){0,3}", fullmatch=True)
PARAM = st.from_regex(r"[a-z0-9-]{1,10}", fullmatch=True)


@st.composite
def https_urls(draw: st.DrawFn) -> str:
    """An absolute https URL with a real host, an optional port, path and query."""
    netloc = draw(HOSTS)
    if draw(st.booleans()):
        netloc = f"{netloc}:{draw(st.integers(min_value=1, max_value=65535))}"
    query = draw(st.one_of(st.just(""), st.builds(lambda k, v: f"{k}={v}", PARAM, PARAM)))
    return urlunsplit(("https", netloc, draw(PATH), query, ""))


def booking_url_of(url: str) -> str | None:
    return TenantConfig.model_validate(make_tenant_data(booking_url=url)).booking_url


def rejected_keys(value: str) -> set[tuple[object, ...]]:
    with pytest.raises(ValidationError) as caught:
        TenantConfig.model_validate(make_tenant_data(booking_url=value))
    return {tuple(err["loc"]) for err in caught.value.errors()}


@given(url=https_urls())
def test_an_https_url_with_a_host_is_kept_verbatim(url: str) -> None:
    assert booking_url_of(url) == url


@given(scheme=st.sampled_from(["http", "ftp", "ws", "tel"]), host=HOSTS, path=PATH)
def test_a_non_https_scheme_is_never_accepted(scheme: str, host: str, path: str) -> None:
    assert ("booking_url",) in rejected_keys(urlunsplit((scheme, host, path, "", "")))


@given(host=HOSTS, path=PATH)
def test_a_value_without_a_scheme_or_a_host_is_never_accepted(host: str, path: str) -> None:
    assert ("booking_url",) in rejected_keys(host + path)
    assert ("booking_url",) in rejected_keys(urlunsplit(("https", "", path, "", "")))


@given(url=https_urls())
def test_the_message_renders_the_link_once_and_leaves_no_placeholder(url: str) -> None:
    for catalogue in (SPANISH, ENGLISH):
        assert catalogue.booking_link.count("{booking_url}") == 1
        rendered = catalogue.booking_link.format(booking_url=url)
        assert url in rendered
        assert "{" not in rendered and "}" not in rendered


@contextmanager
def link_rig(url: str) -> Iterator[WaRig]:
    """A whatsapp_followup tenant with ``booking_url`` set, on an in-memory store."""
    engine = make_engine("sqlite://")
    with Session(engine) as session:
        yield build_rig(session, booking_url=url)
    engine.dispose()


@settings(max_examples=25, deadline=None)
@given(url=https_urls())
def test_a_link_tenant_never_lists_calendar_slots(url: str) -> None:
    with link_rig(url) as rig:
        outcome = SlotOfferService(rig.store, rig.clock).offer(rig.tenant, CALLER)

        assert outcome is FlowOutcome.NO_SLOTS
        assert rig.calendar.listed == []
        (sent,) = rig.messaging.messages
        assert sent.kind == "text" and url in sent.body


@settings(max_examples=25, deadline=None)
@given(url=https_urls())
def test_a_link_followup_sends_the_url_as_the_only_template_parameter(url: str) -> None:
    with link_rig(url) as rig:
        outcome = MissedCallFollowUpService(rig.store, rig.clock).handle(
            rig.tenant, "CA1", CALLER, FollowUpReason.MISSED_CALL
        )

        assert outcome is FollowUpOutcome.SENT
        (sent,) = rig.messaging.messages
        assert sent.kind == "template"
        assert list(sent.params.values()) == [url]
        assert sent.buttons == ()
