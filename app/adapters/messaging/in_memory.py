"""In-memory messaging gateway: records what would have been sent, in order."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.domain.messaging import (
    Button,
    ListRow,
    MessagingError,
    validate_buttons,
    validate_rows,
)
from app.domain.ports import MessagingResult
from app.domain.result import Err, Ok


@dataclass(frozen=True)
class SentMessage:
    """One recorded outbound message."""

    kind: str
    to: str
    body: str = ""
    template_name: str | None = None
    params: Mapping[str, str] = field(default_factory=dict)
    buttons: Sequence[Button] = ()
    rows: Sequence[ListRow] = ()


class InMemoryMessagingGateway:
    """A messaging provider whose outbox lives in this process."""

    def __init__(self) -> None:
        self.messages: list[SentMessage] = []

    def send_text(self, to: str, body: str) -> MessagingResult:
        return self._record(None, SentMessage("text", to, body))

    def send_buttons(self, to: str, body: str, buttons: Sequence[Button]) -> MessagingResult:
        return self._record(
            validate_buttons(buttons), SentMessage("buttons", to, body, buttons=tuple(buttons))
        )

    def send_list(self, to: str, body: str, rows: Sequence[ListRow]) -> MessagingResult:
        return self._record(validate_rows(rows), SentMessage("list", to, body, rows=tuple(rows)))

    def send_template(
        self,
        to: str,
        template_name: str,
        params: Mapping[str, str],
        buttons: Sequence[Button] = (),
    ) -> MessagingResult:
        return self._record(
            validate_buttons(buttons) if buttons else None,
            SentMessage(
                "template",
                to,
                template_name=template_name,
                params=dict(params),
                buttons=tuple(buttons),
            ),
        )

    def _record(self, error: MessagingError | None, message: SentMessage) -> MessagingResult:
        if error is not None:
            return Err(error)
        self.messages.append(message)
        return Ok(None)
