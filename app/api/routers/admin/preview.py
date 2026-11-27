"""Admin slot-format preview: renders a sample slot with the chosen display format."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse, Response

from app.api.deps import ContainerDep, SettingsDep
from app.api.errors import ApiError
from app.api.routers.admin.common import PREFIX, AuthDep, current, owned, session_for
from app.core.row_title import check_row_title
from app.domain.slot_format import (
    INVALID_TEMPLATE,
    ROW_TITLE_TOO_LONG,
    format_slot,
    validate_display_format,
)

router = APIRouter(prefix=PREFIX, tags=["admin"])
SAMPLE_SLOT = (2026, 11, 10, 10, 30)


@router.get("/preview")
def preview(
    tenant_id: str,
    request: Request,
    container: ContainerDep,
    settings: SettingsDep,
    auth: AuthDep,
    display_format: Annotated[str | None, Query(alias="format", max_length=200)] = None,
) -> Response:
    session_for(request, tenant_id, auth)
    config = current(settings, owned(container, tenant_id))
    chosen = display_format if display_format is not None else config.slots.display_format
    if validate_display_format(chosen) is not None:
        raise ApiError(422, INVALID_TEMPLATE, "invalid display format")
    if check_row_title(chosen, config) is not None:
        raise ApiError(422, ROW_TITLE_TOO_LONG, "rendered text exceeds 24 characters")
    zone = ZoneInfo(config.timezone)
    first = next(m for m in config.staff if m.visible)
    year, month, day, hour, minute = SAMPLE_SLOT
    start = datetime(year, month, day, hour, minute, tzinfo=zone)
    return PlainTextResponse(format_slot(chosen, first.name, start, config.locale, zone))
