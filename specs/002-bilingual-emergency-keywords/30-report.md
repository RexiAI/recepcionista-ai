# 002 — Report (stage 5a, Mutation Runner)

Pipeline mode: full. Autopilot: false. Tier: mvp. Stack: Python/FastAPI.
Branch: spec/002-bilingual-emergency-keywords.

## Verifier verdict (carried forward)

PASS — `25-verification.md`, phase 1, attempt 1, 211 passed, 0 findings.

## Mutation score

skipped — mvp tier (mutation testing is a production-tier gate per
`docs/spec-pipeline/coder.md §Conformance tiers`; no mutation run performed,
no survivors, no mutation-kill tests written).

## Complexity summary

Gate: ruff mccabe max-complexity = 6 (C901) over app/ and tests/, plus mypy
over 55 source files — all passed (Verifier evidence). Refactorer output
unchanged. Design-principles gate: 0 FAIL, 11 WARN (8 app, 3 tests;
duplication/isinstance/>3-parameter hints, Python WARN-only per ADR 0006 D6),
flagged here for the human reviewer; none block.

## Equivalent mutants

none — mutation skipped.

## Final test status

command: uv run pytest -rs
exit: 0
at: 2026-11-24T14:59:55Z
Test-run hash: 762aa112c1c1beb13529991356de4c44daee4f0149836776a425c438ebd5e477
reused-from: 25-verification.md §Evidence: full test suite (test-run hash 762aa112c1c1beb13529991356de4c44daee4f0149836776a425c438ebd5e477)

Result: 211 passed, 1 warning (third-party Starlette deprecation).

Reuse check:

command: .standards/scripts/test-run-reuse.sh --check specs/002-bilingual-emergency-keywords/25-verification.md
exit: 0
at: 2026-11-24T15:01:03Z

REUSE 762aa112c1c1beb13529991356de4c44daee4f0149836776a425c438ebd5e477

## Remediation record

none — no BLOCK occurred. `25-verification.md` shows a single phase-1
attempt (attempt 1) resolving as PASS; no phase-2 or phase-3 attempts yet.

## Human decisions (from `45-decisions.md`)

- Pipeline mode: full (classifier; app/ paths changed). At 2026-11-24T14:55:30Z.
- Four authorized test-assertion rewrites (TESTING.md §Tests That Encode a
  Defect), human-authorized 2026-11-24: `test_ac_001_35_report_computes_booking_success_rate`,
  `test_ac_001_36_report_is_exposed_over_http_and_cli`,
  `tests/unit/services/test_report.py::test_success_rate_counts_only_booked_calls`,
  `tests/unit/api/test_reports.py::test_empty_database_reports_zeros`.
  Reason: old assertions encoded the vendor-reported booking success rate;
  task 6 mandates the backend-sourced rate. Scenario IDs preserved.
  Revert with task 6.
- AC-002-28 webhook contract: kept 404 CALL_SESSION_NOT_FOUND for end-of-call
  without a session (never logged); verified at `CallLogEntry.from_event`.
  Follow-up spec may accept-and-log with `backend_outcome` null.

## Verdict

GREEN. Nothing committed or pushed; no thresholds changed.

PR: https://github.com/RexiAI/recepcionista-ai/pull/9
Commits: 5 (+ this record commit)
