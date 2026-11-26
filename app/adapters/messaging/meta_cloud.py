"""WhatsApp messaging over the Meta Cloud API (Graph ``/<phone_number_id>/messages``).

Only 5xx and transport timeouts are retried (max 3 attempts, exponential backoff); a 4xx is final.
The upstream body is logged server-side and never returned; the bearer token is never logged.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import httpx

from app.core.tenant_config import TenantConfig
from app.domain.message_catalog import messages_for, template_language
from app.domain.messaging import (
    Button,
    ListRow,
    MessagingError,
    MessagingErrorCode,
    validate_buttons,
    validate_rows,
)
from app.domain.ports import MessagingResult
from app.domain.result import Err, Ok

log = logging.getLogger(__name__)

GRAPH_VERSION = "v21.0"
GRAPH_BASE = "https://graph.facebook.com"
TIMEOUT_SECONDS = 5.0
MAX_ATTEMPTS = 3
BASE_DELAY_SECONDS = 0.2

REJECTED = MessagingError(MessagingErrorCode.UPSTREAM_REJECTED, "messaging provider rejected it")
UNAVAILABLE = MessagingError(
    MessagingErrorCode.UPSTREAM_UNAVAILABLE, "messaging provider unavailable"
)


def default_client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_SECONDS)


class MetaCloudMessagingGateway:
    """A ``MessagingGateway`` that talks to the Meta Cloud API for one tenant."""

    def __init__(
        self,
        config: TenantConfig,
        access_token: str,
        client: httpx.Client | None = None,
        *,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._url = f"{GRAPH_BASE}/{GRAPH_VERSION}/{config.whatsapp.phone_number_id}/messages"
        self._token = access_token
        self._client = client or default_client()
        self._sleep = sleep
        self._language = template_language(config.locale)
        self._messages = messages_for(config.locale)

    def send_text(self, to: str, body: str) -> MessagingResult:
        return self._post(to, "text", {"text": {"body": body}})

    def send_buttons(self, to: str, body: str, buttons: Sequence[Button]) -> MessagingResult:
        error = validate_buttons(buttons)
        if error is not None:
            return Err(error)
        action = {"buttons": [{"type": "reply", "reply": _reply(b)} for b in buttons]}
        return self._interactive(to, "button", body, action)

    def send_list(self, to: str, body: str, rows: Sequence[ListRow]) -> MessagingResult:
        error = validate_rows(rows)
        if error is not None:
            return Err(error)
        action = {
            "button": self._messages.list_button,
            "sections": [{"title": self._messages.list_button, "rows": [_row(r) for r in rows]}],
        }
        return self._interactive(to, "list", body, action)

    def send_template(
        self,
        to: str,
        template_name: str,
        params: Mapping[str, str],
        buttons: Sequence[Button] = (),
    ) -> MessagingResult:
        error = validate_buttons(buttons) if buttons else None
        if error is not None:
            return Err(error)
        template = {
            "name": template_name,
            "language": {"code": self._language},
            "components": _components(params, buttons),
        }
        return self._post(to, "template", {"template": template})

    def _interactive(
        self, to: str, kind: str, body: str, action: dict[str, Any]
    ) -> MessagingResult:
        interactive = {"type": kind, "body": {"text": body}, "action": action}
        return self._post(to, "interactive", {"interactive": interactive})

    def _post(self, to: str, kind: str, fields: dict[str, Any]) -> MessagingResult:
        payload = {
            "messaging_product": "whatsapp",
            "to": to.removeprefix("+"),
            "type": kind,
            **fields,
        }
        headers = {"Authorization": f"Bearer {self._token}"}
        for attempt in range(1, MAX_ATTEMPTS + 1):
            outcome = self._attempt(payload, headers)
            if outcome is not None and not _is_retryable(outcome):
                return Ok(None) if outcome.is_success else self._rejected(outcome)
            if attempt < MAX_ATTEMPTS:
                self._sleep(BASE_DELAY_SECONDS * (1 << (attempt - 1)))
        log.error("whatsapp send failed after %d attempts", MAX_ATTEMPTS)
        return Err(UNAVAILABLE)

    def _attempt(self, payload: dict[str, Any], headers: dict[str, str]) -> httpx.Response | None:
        try:
            response = self._client.post(self._url, json=payload, headers=headers)
        except httpx.HTTPError as error:
            log.warning("whatsapp transport error: %s", type(error).__name__)
            return None
        if response.status_code >= 500:
            log.warning("whatsapp upstream %s: %s", response.status_code, response.text)
        return response

    @staticmethod
    def _rejected(response: httpx.Response) -> MessagingResult:
        log.error(
            "whatsapp upstream rejected: status=%s body=%s", response.status_code, response.text
        )
        return Err(REJECTED)


def _is_retryable(response: httpx.Response) -> bool:
    return response.status_code >= 500


def _reply(button: Button) -> dict[str, str]:
    return {"id": button.id, "title": button.title}


def _row(row: ListRow) -> dict[str, str]:
    return {"id": row.id, "title": row.title, "description": row.description}


def _components(params: Mapping[str, str], buttons: Sequence[Button]) -> list[dict[str, Any]]:
    components: list[dict[str, Any]] = []
    if params:
        body = [{"type": "text", "text": value} for value in params.values()]
        components.append({"type": "body", "parameters": body})
    for index, button in enumerate(buttons):
        components.append(
            {
                "type": "button",
                "sub_type": "quick_reply",
                "index": str(index),
                "parameters": [{"type": "payload", "payload": button.id}],
            }
        )
    return components
