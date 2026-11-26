"""The per-tenant configuration schema (loaded once at startup from YAML)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated, Any, Literal, get_args
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pycountry
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_core import InitErrorDetails

from app.domain.e164 import E164_PATTERN
from app.domain.phones import is_valid_for_country

CalendarProvider = Literal["in_memory"]
MessagingProvider = Literal["in_memory"]
VoiceProvider = Literal["in_memory"]
CALENDAR_PROVIDERS: tuple[str, ...] = get_args(CalendarProvider)
MESSAGING_PROVIDERS: tuple[str, ...] = get_args(MessagingProvider)
VOICE_PROVIDERS: tuple[str, ...] = get_args(VoiceProvider)

ContactMode = Literal["ai_voice", "whatsapp_followup"]
PlanId = Literal["es_whatsapp_30", "es_whatsapp_voice_60", "us_premium_600"]

# A secret is only ever referenced by the *name* of an env var, never held here.
EnvName = Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Z0-9_]*$")]
Phone = Annotated[str, StringConstraints(pattern=E164_PATTERN)]
NonEmpty = Annotated[str, StringConstraints(min_length=1)]
PositiveInt = Annotated[int, Field(ge=1)]

_LOCALE_PATTERN = r"^[a-z]{2,3}(-[A-Z][a-z]{3})?(-([A-Z]{2}|[0-9]{3}))?$"
_ALPHA2_REGION = r"^[A-Z]{2}$"


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CalendarSettings(_Strict):
    provider: CalendarProvider
    api_key_env: EnvName | None = None


class WhatsappSettings(_Strict):
    provider: MessagingProvider
    phone_number_id: NonEmpty
    templates: dict[str, str] = Field(default_factory=dict)
    access_token_env: EnvName | None = None


class VoiceSettings(_Strict):
    provider: VoiceProvider
    phone_number: Phone
    api_key_env: EnvName | None = None


class TelephonySettings(_Strict):
    phone_number: Phone | None = None


class StaffMember(_Strict):
    name: NonEmpty
    provider_id: NonEmpty


class SlotSettings(_Strict):
    max_options: PositiveInt
    slot_length_minutes: PositiveInt
    booking_horizon_days: PositiveInt
    display_format: str


class PlanSettings(_Strict):
    id: PlanId
    voice_minutes_per_month: Annotated[int, Field(ge=0)]
    whatsapp_followups_per_month: Annotated[int, Field(ge=0)]


def _error(key: tuple[str, ...], message: str, value: Any) -> ValidationError:
    detail = InitErrorDetails(
        type="value_error", loc=key, input=value, ctx={"error": ValueError(message)}
    )
    return ValidationError.from_exception_data("TenantConfig", [detail])


class TenantConfig(_Strict):
    tenant_id: NonEmpty
    display_name: NonEmpty
    timezone: str
    locale: Annotated[str, StringConstraints(pattern=_LOCALE_PATTERN)]
    country: Annotated[str, StringConstraints(pattern=_ALPHA2_REGION)]
    contact_mode: ContactMode
    calendar: CalendarSettings
    whatsapp: WhatsappSettings
    voice: VoiceSettings | None = None
    telephony: TelephonySettings | None = None
    staff: tuple[StaffMember, ...]
    slots: SlotSettings
    owner_phone: Phone
    plan: PlanSettings

    @field_validator("timezone")
    @classmethod
    def _timezone_exists(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            raise ValueError(f"unknown IANA timezone {value!r}") from None
        return value

    @field_validator("country")
    @classmethod
    def _country_is_iso(cls, value: str) -> str:
        if pycountry.countries.get(alpha_2=value) is None:
            raise ValueError(f"{value!r} is not an ISO-3166-1 country")
        return value

    @field_validator("locale")
    @classmethod
    def _locale_region_is_iso(cls, value: str) -> str:
        region = value.rsplit("-", 1)[-1]
        # Only a 2-letter region subtag is checked; numeric (UN M.49) is shape-only.
        if len(value) > 3 and region.isalpha() and len(region) == 2:
            if pycountry.countries.get(alpha_2=region) is None:
                raise ValueError(f"region {region!r} is not an ISO-3166-1 country")
        return value

    def _phone_fields(self) -> Iterator[tuple[str, str]]:
        yield "owner_phone", self.owner_phone
        if self.voice:
            yield "voice.phone_number", self.voice.phone_number
        if self.telephony and self.telephony.phone_number:
            yield "telephony.phone_number", self.telephony.phone_number

    @model_validator(mode="after")
    def _phones_match_country(self) -> TenantConfig:
        for key, number in self._phone_fields():
            if not is_valid_for_country(number, self.country):
                raise _error(tuple(key.split(".")), f"not a valid {self.country} number", number)
        return self

    @model_validator(mode="after")
    def _coherent(self) -> TenantConfig:
        if self.contact_mode == "ai_voice":
            if self.voice is None:
                raise _error(("voice",), "required when contact_mode is ai_voice", None)
            if self.plan.voice_minutes_per_month <= 0:
                raise _error(
                    ("plan", "voice_minutes_per_month"),
                    "must be > 0 when contact_mode is ai_voice",
                    self.plan.voice_minutes_per_month,
                )
        return self
