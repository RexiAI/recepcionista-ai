"""The per-tenant configuration schema (loaded once at startup from YAML)."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Annotated, Any, Literal, get_args
from urllib.parse import urlsplit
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

from app.core.env_names import EnvName, NonEmpty
from app.core.selfhosted_config import SelfHostedSettings
from app.domain.e164 import E164_PATTERN
from app.domain.phones import is_valid_for_country
from app.domain.slot_format import validate_display_format

CalendarProvider = Literal["in_memory", "calcom", "calendly"]
MessagingProvider = Literal["in_memory", "meta_cloud"]
VoiceProvider = Literal["in_memory", "selfhosted"]
CALENDAR_PROVIDERS: tuple[str, ...] = get_args(CalendarProvider)
MESSAGING_PROVIDERS: tuple[str, ...] = get_args(MessagingProvider)
VOICE_PROVIDERS: tuple[str, ...] = get_args(VoiceProvider)

FOLLOWUP_TEMPLATE = "missed_call_followup"
ContactMode = Literal["ai_voice", "whatsapp_followup"]
PlanId = Literal["es_whatsapp_30", "es_whatsapp_voice_60", "us_premium_600"]

Phone = Annotated[str, StringConstraints(pattern=E164_PATTERN)]
PositiveInt = Annotated[int, Field(ge=1)]

_LOCALE_PATTERN = r"^[a-z]{2,3}(-[A-Z][a-z]{3})?(-([A-Z]{2}|[0-9]{3}))?$"
_ALPHA2_REGION = r"^[A-Z]{2}$"


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# Lowercase hostname with at least two labels; the synthetic-attendee mailbox domain.
BookingEmailDomain = Annotated[
    str,
    StringConstraints(pattern=r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$"),
]
# Providers whose calendar lives in a third-party account the tenant must authorise.
REMOTE_CALENDARS: frozenset[str] = frozenset({"calcom", "calendly"})
# Per-provider shape of the staff ``event_type_id`` (Cal.com numeric id, Calendly URI).
EVENT_TYPE_ID_PATTERNS: dict[str, str] = {
    "calcom": r"^[0-9]+$",
    "calendly": r"^https://api\.calendly\.com/event_types/.+$",
}


class CalendarSettings(_Strict):
    # The domain pattern needs a look-ahead, which the default Rust regex engine lacks.
    model_config = ConfigDict(frozen=True, extra="forbid", regex_engine="python-re")

    provider: CalendarProvider
    api_key_env: EnvName | None = None
    booking_email_domain: BookingEmailDomain | None = None


class WhatsappSettings(_Strict):
    provider: MessagingProvider
    phone_number_id: NonEmpty
    templates: dict[str, str] = Field(default_factory=dict)
    access_token_env: EnvName | None = None


HandoffTransport = Literal["coexistence_app", "web_inbox"]
DEFAULT_QUIET_HOURS = 24


class HandoffSettings(_Strict):
    """What happens after the customer picks "Otro": silence window, owner channel, inbox access."""

    quiet_hours: PositiveInt = DEFAULT_QUIET_HOURS
    transport: HandoffTransport = "web_inbox"
    # SHA-256 hex of the opaque inbox token; the token itself is never stored.
    inbox_token_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None = None


class VoiceSettings(_Strict):
    provider: VoiceProvider
    phone_number: Phone
    api_key_env: EnvName | None = None
    selfhosted: SelfHostedSettings | None = None


class TelephonySettings(_Strict):
    phone_number: Phone | None = None


class StaffMember(_Strict):
    name: NonEmpty
    provider_id: NonEmpty
    event_type_id: NonEmpty | None = None
    price_minor_units: Annotated[int, Field(ge=0)] | None = None
    visible: bool = True


class BusinessSettings(_Strict):
    address: NonEmpty | None = None
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")] | None = None

    @field_validator("currency")
    @classmethod
    def _currency_is_iso(cls, value: str | None) -> str | None:
        if value is not None and pycountry.currencies.get(alpha_3=value) is None:
            raise ValueError(f"{value!r} is not an ISO-4217 currency")
        return value


MAX_LIST_OPTIONS = 10  # WhatsApp list row limit


class AdminSettings(_Strict):
    """Opt-in tenant admin page: the env var NAME holding the Argon2id password hash."""

    password_hash_env: EnvName


class SlotSettings(_Strict):
    max_options: Annotated[int, Field(ge=1, le=MAX_LIST_OPTIONS)]
    slot_length_minutes: PositiveInt
    booking_horizon_days: PositiveInt
    display_format: str

    @field_validator("display_format")
    @classmethod
    def _display_format_is_usable(cls, value: str) -> str:
        code = validate_display_format(value)
        if code is not None:
            raise ValueError(f"{code}: use preset:<es|us|iso|mx_ar> or a template with {{time}}")
        return value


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
    # The tenant's own booking page; any https host is valid (spec 012: no vendor literal here).
    booking_url: str | None = None
    calendar: CalendarSettings
    whatsapp: WhatsappSettings
    voice: VoiceSettings | None = None
    telephony: TelephonySettings | None = None
    business: BusinessSettings | None = None
    handoff: HandoffSettings = Field(default_factory=HandoffSettings)
    admin: AdminSettings | None = None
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

    @field_validator("booking_url")
    @classmethod
    def _booking_url_is_absolute_https(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("must be an absolute https URL with a non-empty host")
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

    def _calendar_problems(self) -> Iterator[tuple[tuple[str, ...], str, Any]]:
        """Every way a remote calendar block or its staff list is incomplete."""
        if self.calendar.provider not in REMOTE_CALENDARS:
            return
        for field_name in ("api_key_env", "booking_email_domain"):
            if getattr(self.calendar, field_name) is None:
                yield ("calendar", field_name), "required for this calendar provider", None
        if not self.staff:
            yield ("staff",), "at least one staff member is required", None
        yield from self._event_type_problems()

    def _event_type_problems(self) -> Iterator[tuple[tuple[str, ...], str, Any]]:
        provider = self.calendar.provider
        for index, member in enumerate(self.staff):
            key = ("staff", str(index), "event_type_id")
            if member.event_type_id is None:
                yield key, "required for this calendar provider", None
            elif re.match(EVENT_TYPE_ID_PATTERNS[provider], member.event_type_id) is None:
                yield key, f"not a valid {provider} event type id", member.event_type_id

    @model_validator(mode="after")
    def _calendar_is_complete(self) -> TenantConfig:
        for key, message, value in self._calendar_problems():
            raise _error(key, message, value)
        return self

    def _meta_cloud_problems(self) -> Iterator[tuple[tuple[str, ...], str, Any]]:
        wa = self.whatsapp
        if wa.provider != "meta_cloud":
            return
        if wa.access_token_env is None:
            yield ("whatsapp", "access_token_env"), "required for meta_cloud", None
        if not wa.templates.get(FOLLOWUP_TEMPLATE):
            yield ("whatsapp", "templates", FOLLOWUP_TEMPLATE), "required for meta_cloud", None

    def _routing_problems(self) -> Iterator[tuple[tuple[str, ...], str, Any]]:
        """A whatsapp_followup tenant needs a number to receive the customer's reply."""
        number = self.telephony.phone_number if self.telephony else None
        if self.contact_mode == "whatsapp_followup" and number is None:
            yield ("telephony", "phone_number"), "required for whatsapp_followup", None

    def _price_problems(self) -> Iterator[tuple[tuple[str, ...], str, Any]]:
        """A staff price is quoted to the customer, so its currency must be set."""
        priced = any(member.price_minor_units is not None for member in self.staff)
        if priced and not (self.business and self.business.currency):
            yield ("business", "currency"), "required when a staff price is set", None

    def _whatsapp_problems(self) -> Iterator[tuple[tuple[str, ...], str, Any]]:
        """Every way a meta_cloud block, follow-up routing, or a price is incomplete."""
        yield from self._meta_cloud_problems()
        yield from self._routing_problems()
        yield from self._price_problems()

    @model_validator(mode="after")
    def _whatsapp_is_complete(self) -> TenantConfig:
        for key, message, value in self._whatsapp_problems():
            raise _error(key, message, value)
        return self

    @model_validator(mode="after")
    def _someone_is_visible(self) -> TenantConfig:
        if self.staff and not any(member.visible for member in self.staff):
            raise _error(("staff",), "at least one staff member must be visible", None)
        return self

    @model_validator(mode="after")
    def _selfhosted_block_matches_provider(self) -> TenantConfig:
        if self.voice is None:
            return self
        wants_block = self.voice.provider == "selfhosted"
        if wants_block != (self.voice.selfhosted is not None):
            raise _error(
                ("voice", "selfhosted"),
                "required exactly when voice.provider is selfhosted",
                self.voice.selfhosted,
            )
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
