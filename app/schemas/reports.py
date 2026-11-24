"""The cost report's wire shape — one mapper for both HTTP and CLI."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.services.report import CostReport


class CostReportOut(BaseModel):
    """The report as JSON; the CLI prints exactly ``model_dump(by_alias=True)``."""

    model_config = ConfigDict(populate_by_name=True)

    calls: int
    total_minutes: float = Field(alias="totalMinutes")
    total_cost_minor_units: int = Field(alias="totalCostMinorUnits")
    average_cost_per_minute_minor_units: float = Field(alias="averageCostPerMinuteMinorUnits")
    calls_without_cost: int = Field(alias="callsWithoutCost")
    booking_success_rate: float = Field(alias="bookingSuccessRate")
    calls_without_outcome: int = Field(alias="callsWithoutOutcome")

    @classmethod
    def from_report(cls, report: CostReport) -> CostReportOut:
        return cls(
            calls=report.calls,
            total_minutes=report.total_minutes,
            total_cost_minor_units=report.total_cost_minor_units,
            average_cost_per_minute_minor_units=report.average_cost_per_minute_minor_units,
            calls_without_cost=report.calls_without_cost,
            booking_success_rate=report.booking_success_rate,
            calls_without_outcome=report.calls_without_outcome,
        )
