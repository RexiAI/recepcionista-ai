Condition: Pipeline mode for /home/dbueno/projects/recepcionista-ai/specs/002-bilingual-emergency-keywords
Options: lite, full
Chosen: full
Why: classifier: 16 named path(s) include 'app/', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-24T14:55:30Z


## Human authorization — rewritten test assertions (TESTING.md §Tests That Encode a Defect)

Condition: Coder rewrote 4 spec-001 tests asserting the vendor-reported booking success rate, replaced by spec 002 task 6.
Options: authorize; review diffs first
Chosen: authorize (human, 2026-11-24)
Why: assertions encode the old vendor-sourced rate; task 6 mandates the backend-sourced rate. Tests: test_ac_001_35_report_computes_booking_success_rate, test_ac_001_36_report_is_exposed_over_http_and_cli, tests/unit/services/test_report.py::test_success_rate_counts_only_booked_calls, tests/unit/api/test_reports.py::test_empty_database_reports_zeros. Scenario IDs preserved.
Reversibility: revert the test changes with task 6.
At: 2026-11-24T14:58:47Z

## Human decision — AC-002-28 webhook contract

Condition: end-of-call webhook for a call with no session (no /outcome) returns 404 CALL_SESSION_NOT_FOUND, so it is never logged.
Options: keep 404; accept and log with backend_outcome null
Chosen: keep 404 (human, 2026-11-24)
Why: no API contract change; AC-002-28 is verified at CallLogEntry.from_event.
Reversibility: follow-up spec can accept-and-log.
At: 2026-11-24T14:58:47Z
