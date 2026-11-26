"""The owner's web inbox: handed-off conversations, replies and bot reset (spec 007)."""

from __future__ import annotations

import re
from typing import Annotated
from urllib.parse import parse_qsl

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.api.deps import ContainerDep, ConversationStoreDep
from app.api.errors import ApiError
from app.api.inbox_pages import render_conversation, render_list
from app.core.tenants import TenantContainer
from app.domain.conversation import Conversation, ConversationState
from app.domain.inbox_catalog import InboxStrings, inbox_strings
from app.repositories.conversation_store import ConversationStore
from app.services.inbox import (
    InboxService,
    ReplyResult,
    csrf_token,
    inbox_configured,
    tenant_for_token,
    token_digest,
    valid_csrf,
)

router = APIRouter(prefix="/v1/inbox", tags=["inbox"])

LangQuery = Annotated[str | None, Query(max_length=5)]
PHONE_DIGITS = re.compile(r"^[0-9]{6,15}$")
BASE = "/v1/inbox"


def _tenant(container: ContainerDep, token: str) -> TenantContainer:
    """503 while no tenant has an inbox token; otherwise 404 for anything but a known token."""
    if not inbox_configured(container.tenants):
        raise ApiError(503, "INBOX_NOT_CONFIGURED", "web inbox is not configured")
    tenant = tenant_for_token(container.tenants, token)
    if tenant is None:
        raise ApiError(404, "NOT_FOUND", "not found")
    return tenant


def _handed_off(store: ConversationStore, tenant: TenantContainer, digits: str) -> Conversation:
    phone = f"+{digits}"
    found = store.get(tenant.config.tenant_id, phone) if PHONE_DIGITS.match(digits) else None
    if found is None or found.state is not ConversationState.HANDED_OFF:
        raise ApiError(404, "NOT_FOUND", "not found")
    return found


async def _form(request: Request) -> dict[str, str]:
    body = (await request.body()).decode("utf-8", errors="replace")
    return dict(parse_qsl(body, keep_blank_values=True))


def _strings(tenant: TenantContainer, lang: str | None) -> InboxStrings:
    return inbox_strings(lang, tenant.config.locale)


def _conversation_page(
    store: ConversationStore,
    tenant: TenantContainer,
    token: str,
    conv: Conversation,
    lang: str | None,
    error: str | None = None,
) -> str:
    csrf = csrf_token(token_digest(token), conv.phone)
    messages = store.messages(tenant.config.tenant_id, conv.phone)
    strings = _strings(tenant, lang)
    return render_conversation(
        strings, token, conv, messages, csrf, error=error, explicit=lang is not None
    )


def _back(token: str, digits: str, lang: str | None) -> RedirectResponse:
    suffix = f"?lang={lang}" if lang in ("es", "en") else ""
    return RedirectResponse(f"{BASE}/{token}/c/{digits}{suffix}", status_code=303)


@router.get("")
def no_token(container: ContainerDep) -> Response:
    _tenant(container, "")
    raise ApiError(404, "NOT_FOUND", "not found")


@router.get("/{token}", response_class=HTMLResponse)
def conversations(
    token: str, container: ContainerDep, store: ConversationStoreDep, lang: LangQuery = None
) -> str:
    tenant = _tenant(container, token)
    listed = store.handed_off(tenant.config.tenant_id)
    return render_list(_strings(tenant, lang), token, listed, explicit=lang is not None)


@router.get("/{token}/c/{digits}", response_class=HTMLResponse)
def conversation(
    token: str,
    digits: str,
    container: ContainerDep,
    store: ConversationStoreDep,
    lang: LangQuery = None,
) -> str:
    tenant = _tenant(container, token)
    return _conversation_page(store, tenant, token, _handed_off(store, tenant, digits), lang)


@router.post("/{token}/c/{digits}/reply")
async def reply(
    token: str,
    digits: str,
    request: Request,
    container: ContainerDep,
    store: ConversationStoreDep,
    lang: LangQuery = None,
) -> Response:
    tenant = _tenant(container, token)
    conv = _handed_off(store, tenant, digits)
    form = await _form(request)
    if not valid_csrf(token_digest(token), conv.phone, form.get("csrf")):
        raise ApiError(403, "INVALID_CSRF", "invalid form token")
    result = InboxService(store, container.clock).reply(tenant, conv.phone, form.get("text", ""))
    if result is ReplyResult.SENT:
        return _back(token, digits, lang)
    strings = _strings(tenant, lang)
    error, status = (
        (strings.empty_error, 422) if result is ReplyResult.EMPTY else (strings.send_failed, 502)
    )
    page = _conversation_page(store, tenant, token, conv, lang, error)
    return HTMLResponse(page, status_code=status)


@router.post("/{token}/c/{digits}/reset")
async def reset(
    token: str,
    digits: str,
    request: Request,
    container: ContainerDep,
    store: ConversationStoreDep,
    lang: LangQuery = None,
) -> Response:
    tenant = _tenant(container, token)
    conv = _handed_off(store, tenant, digits)
    form = await _form(request)
    if not valid_csrf(token_digest(token), conv.phone, form.get("csrf")):
        raise ApiError(403, "INVALID_CSRF", "invalid form token")
    InboxService(store, container.clock).reset(tenant, conv.phone)
    return _back(token, digits, lang)
