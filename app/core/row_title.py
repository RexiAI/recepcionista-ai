"""The list-row title limit check for a tenant's slot display format (spec 005)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from app.core.tenant_config import TenantConfig
from app.domain.slot_format import ROW_TITLE_LIMIT, format_slot

SAMPLE_DAYS = range(9, 16)
SAMPLE_TIMES = ((10, 30), (12, 30))


@dataclass(frozen=True)
class RowTitleTooLong:
    """The longest rendering that does not fit a WhatsApp list row title."""

    rendering: str


def check_row_title(display_format: str, config: TenantConfig) -> RowTitleTooLong | None:
    """Render a sample week for every visible staff member; report the longest overflow."""
    zone = ZoneInfo(config.timezone)
    renderings = [
        format_slot(
            display_format,
            member.name,
            datetime(2026, 11, day, hour, minute, tzinfo=zone),
            config.locale,
            zone,
        )
        for member in config.staff
        if member.visible
        for day in SAMPLE_DAYS
        for hour, minute in SAMPLE_TIMES
    ]
    # reversed: on equal length the latest sample is named (the week's last day, 12:30).
    longest = max(reversed(renderings), key=len, default="")
    return RowTitleTooLong(longest) if len(longest) > ROW_TITLE_LIMIT else None
