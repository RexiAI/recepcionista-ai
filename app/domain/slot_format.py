"""How a free slot is shown to a customer: presets and custom templates (spec 005)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

INVALID_TEMPLATE = "INVALID_TEMPLATE"
ROW_TITLE_TOO_LONG = "ROW_TITLE_TOO_LONG"
# Meta WhatsApp Cloud API: a list row title holds at most 24 characters.
ROW_TITLE_LIMIT = 24
MAX_TEMPLATE_LENGTH = 100
PRESET_PREFIX = "preset:"

_PLACEHOLDER = re.compile(r"\{(staff|time|date|weekday)\}")
_ANY_TOKEN = re.compile(r"\{(\w+)\}")


@dataclass(frozen=True)
class _Style:
    template: str
    twelve_hour: bool = False
    date: str = "{d:02d}/{m:02d}/{y}"


PRESETS: dict[str, _Style] = {
    "es": _Style("{staff} {time} {date}"),
    "us": _Style("{staff} {time} {date}", twelve_hour=True, date="{m:02d}/{d:02d}/{y}"),
    "iso": _Style("{staff} {date} {time}", date="{y}-{m:02d}-{d:02d}"),
    "mx_ar": _Style("{staff} {time} hs {date}"),
}
_CUSTOM = _Style("")

WEEKDAYS = {
    "es": ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"),
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
}


def validate_display_format(display_format: str) -> str | None:
    """``None`` when usable, else ``INVALID_TEMPLATE``."""
    if display_format.startswith(PRESET_PREFIX):
        return None if display_format.removeprefix(PRESET_PREFIX) in PRESETS else INVALID_TEMPLATE
    return None if _valid_template(display_format) else INVALID_TEMPLATE


def _valid_template(template: str) -> bool:
    if not template.strip() or len(template) > MAX_TEMPLATE_LENGTH:
        return False
    leftover = _PLACEHOLDER.sub("", template)
    return "{" not in leftover and "}" not in leftover and "{time}" in template


def _time(local: datetime, twelve_hour: bool) -> str:
    if not twelve_hour:
        return f"{local.hour:02d}:{local.minute:02d}"
    suffix = "AM" if local.hour < 12 else "PM"
    return f"{local.hour % 12 or 12}:{local.minute:02d} {suffix}"


def _style_for(display_format: str) -> tuple[_Style, str]:
    if display_format.startswith(PRESET_PREFIX):
        style = PRESETS[display_format.removeprefix(PRESET_PREFIX)]
        return style, style.template
    return _CUSTOM, display_format


def format_slot(
    display_format: str,
    staff_name: str,
    start: datetime,
    locale: str,
    tz: ZoneInfo | None = None,
) -> str:
    """The customer-facing text of one slot, in ``tz`` (default: the slot's own zone)."""
    if validate_display_format(display_format) is not None:
        raise ValueError(f"invalid display_format {display_format!r}")
    local = start.astimezone(tz) if tz is not None else start
    style, template = _style_for(display_format)
    language = "es" if locale.split("-")[0].lower() == "es" else "en"
    values = {
        "staff": staff_name,
        "time": _time(local, style.twelve_hour),
        "date": (style.date or _CUSTOM.date).format(d=local.day, m=local.month, y=local.year),
        "weekday": WEEKDAYS[language][local.weekday()],
    }
    return _ANY_TOKEN.sub(lambda found: values[found.group(1)], template)
