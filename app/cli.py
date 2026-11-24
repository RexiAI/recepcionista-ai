"""Command-line surface: prints the same report numbers the HTTP endpoint returns."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from typing import Any

from sqlmodel import Session

from app.core.config import Settings, load_settings
from app.core.db import engine_for
from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.schemas.reports import CostReportOut
from app.services.report import build_cost_report

USAGE = "usage: python -m app.cli report"


def _report_payload(settings: Settings) -> dict[str, Any]:
    with Session(engine_for(settings.database_url)) as session:
        report = build_cost_report(SqliteCallLogStore(session).list_all())
    return CostReportOut.from_report(report).model_dump(by_alias=True)


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point; returns the process exit code."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] != ["report"]:
        print(USAGE, file=sys.stderr)
        return 2
    print(json.dumps(_report_payload(load_settings())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
