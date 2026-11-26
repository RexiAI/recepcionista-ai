"""Value objects of the missed-call WhatsApp follow-up (spec 006)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

SEE_SLOTS_ID = "see_slots"
SLOT_PREFIX = "slot:"
YES_PREFIX = "yes:"
NO_PREFIX = "no:"
ANONYMOUS_CALLERS = frozenset({"anonymous", "withheld", "unknown", ""})


class FollowUpReason(str, Enum):
    """Why a follow-up is being considered."""

    MISSED_CALL = "missed_call"
    VOICE_MINUTES_EXHAUSTED = "voice_minutes_exhausted"


class FollowUpOutcome(str, Enum):
    """What the follow-up service did, for callers and tests."""

    SENT = "sent"
    SEND_FAILED = "send_failed"
    NOT_ELIGIBLE = "not_eligible"
    ANONYMOUS = "anonymous"
    DUPLICATE = "duplicate"
    QUOTA_EXHAUSTED = "quota_exhausted"


class FlowOutcome(str, Enum):
    """Where the slot-offer / confirmation flow stands after one customer step."""

    IN_PROGRESS = "in_progress"
    BOOKED = "booked"
    DECLINED = "declined"
    NO_SLOTS = "no_slots"
    FAILED = "failed"


@dataclass(frozen=True)
class InboundReply:
    """One customer button/list reply received on WhatsApp."""

    wamid: str
    phone: str
    reply_id: str
    profile_name: str | None = None


@dataclass(frozen=True)
class InboundMessage:
    """One customer message: free text, or a button/list reply when ``reply_id`` is set."""

    wamid: str
    phone: str
    text: str
    reply_id: str | None = None
    profile_name: str | None = None

    def as_reply(self) -> InboundReply | None:
        if self.reply_id is None:
            return None
        return InboundReply(self.wamid, self.phone, self.reply_id, self.profile_name)


@dataclass(frozen=True)
class InboundEcho:
    """A message the owner sent from the WhatsApp Business app (``smb_message_echoes``)."""

    wamid: str
    phone: str
    text: str


InboundEvent = InboundMessage | InboundEcho
