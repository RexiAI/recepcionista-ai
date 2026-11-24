"""Owner notification: one summary per call, its failure returned as a value.

Both call paths (the live call flow and the vendor's end-of-call webhook) tell the
owner the same thing the same way, so the "send once, never raise" policy lives
here instead of once per service.
"""

from __future__ import annotations

import logging

from app.domain.errors import SmsError
from app.domain.outcomes import CallResult
from app.domain.ports import SmsGateway
from app.domain.result import Err
from app.domain.sms_summary import compose_owner_summary

log = logging.getLogger(__name__)


def notify_owner(sms: SmsGateway, owner_phone: str, result: CallResult) -> SmsError | None:
    """Send the owner the call summary; return the delivery failure instead of raising."""
    sent = sms.send(owner_phone, compose_owner_summary(result))
    if isinstance(sent, Err):
        log.warning("owner notification failed: %s", sent.error.kind.value)
        return sent.error
    return None
