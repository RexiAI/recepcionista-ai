"""Request/response DTOs for the call surface (camelCase on the wire)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.domain.caller import CallerDetails
from app.domain.enums import CallOutcome, Language, Urgency
from app.domain.errors import error_code
from app.domain.outcomes import CallResult


class CallerDetailsIn(BaseModel):
    """What the voice agent collected, as the backend receives it."""

    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(min_length=1)
    callback_phone: str = Field(alias="callbackPhone", min_length=1)
    service_address: str = Field(alias="serviceAddress", min_length=1)
    problem_description: str = Field(alias="problemDescription", min_length=1)
    urgency: Urgency
    preferred_language: Language = Field(alias="preferredLanguage")
    preferred_time_window: str = Field(default="", alias="preferredTimeWindow")

    gas_leak_suspected: bool | None = Field(default=None, alias="gasLeakSuspected")

    def to_domain(self) -> CallerDetails:
        return CallerDetails(
            name=self.name,
            callback_phone=self.callback_phone,
            service_address=self.service_address,
            problem_description=self.problem_description,
            urgency=self.urgency,
            preferred_language=self.preferred_language,
            preferred_time_window=self.preferred_time_window,
            gas_leak_suspected=self.gas_leak_suspected,
        )


class CallResultOut(BaseModel):
    """One call's outcome as the voice agent receives it."""

    model_config = ConfigDict(populate_by_name=True)

    status: CallOutcome
    event_id: str | None = Field(default=None, alias="eventId")
    slot_start: datetime | None = Field(default=None, alias="slotStart")
    is_emergency: bool = Field(default=False, alias="isEmergency")
    safety_instruction: str | None = Field(default=None, alias="safetyInstruction")
    booking_error: str | None = Field(default=None, alias="bookingError")
    notification_error: str | None = Field(default=None, alias="notificationError")

    @classmethod
    def from_result(cls, result: CallResult) -> CallResultOut:
        return cls(
            status=result.status,
            event_id=result.event_id,
            slot_start=result.slot.start if result.slot is not None else None,
            is_emergency=result.is_emergency,
            safety_instruction=result.safety_instruction,
            booking_error=error_code(result.booking_error),
            notification_error=error_code(result.notification_error),
        )


class EndOfCallOut(BaseModel):
    """What the webhook answers with."""

    model_config = ConfigDict(populate_by_name=True)

    call_id: str = Field(alias="callId")
    sms_sent: bool = Field(alias="smsSent")
    sms_error: str | None = Field(default=None, alias="smsError")
