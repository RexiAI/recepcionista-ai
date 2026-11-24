"""The cost report endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CallLogStoreDep
from app.schemas.reports import CostReportOut
from app.services.report import build_cost_report

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/cost")
def cost_report(store: CallLogStoreDep) -> CostReportOut:
    """The demo metrics the CLI prints too."""
    return CostReportOut.from_report(build_cost_report(store.list_all()))
