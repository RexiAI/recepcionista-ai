# 30-report — 013-cleanup-followups

Pipeline mode: full. Tier: mvp.

## Verifier verdict (carried forward)
PASS — phase 1, attempt 2 (traceability BLOCK from attempt 1 resolved at attempt 2).

## Mutation score
skipped — mvp tier (mutation testing is a production-tier gate, docs/spec-pipeline/mutation-runner.md; Python project, no scoped run executed).

## Equivalent mutants
none (no mutation run).

## Complexity summary (carried from Refactorer/Verifier)
Complexity gate and design-principles: 0 FAIL, 99 WARN (W5; the "9 WARN" claim was the gate count). No cyclomatic FAIL.

## Final test status
command: uv run pytest -q -rs --junitxml=/tmp/pipeline/013-junit-mut.xml
exit: 0
at: 2026-11-28T09:04:50Z
Test-run hash: 3af0a6100955bb96bcdb280a4053ff62cc546d6d01f751c24030b119216c5c37
Result: 1030 tests, 0 failures, 0 errors, 1 skipped (tests.unit.test_s008_repo_hygiene::test_s008_ac_008_07_recipient_phone_absent_from_tracked_files — E2E_RECIPIENT_PHONE unset; passes with a dummy value).
Note: `test-run-reuse.sh --check` returned `RERUN hash-mismatch` (it matched against the first, attempt-1 evidence block); suite re-run, post-run hash equals attempt-2 hash, no tree change.

## Authorized changes to merged tests (for PR body)
From 10-tasks.md §Authorized changes:
- mypy-flagged tests (test_s008_workflow, test_s008_repo_hygiene, support/admin.py, test_s007_ac_008_web_inbox, test_s005_ac_005_save, selfhosted/test_s010_session_unit, property/test_s008_e2e_properties, test_s008_e2e_harness, e2e/conftest, e2e/test_s008_calendar): annotation/type-only.
- importers of renamed tests/support constants (Task 2): identifier rename only.
- test_s010_ac_001_03_*, test_s010_ac_004_03_*: function rename only.
- test_s005_ac_003_07_logout: added cookie-expiry assertion (stricter).
- CSRF property tests: added @example inputs (stricter).
From 45-decisions.md:
- D1: AC-013-06 grep is word-boundary anchored; E2E_CALCOM_EVENT_TYPE_ID env var name kept.
- D2: ruff UP017 rewrote 4 assert lines (timezone.utc→UTC, equivalent): tests/acceptance/test_s010_ac_007_minute_usage.py:62; tests/property/test_s010_selfhosted_properties.py:89; tests/unit/domain/test_timestamps.py:14; tests/unit/selfhosted/test_s010_booking_tools_unit.py:85.
- D3: `# type: ignore[call-overload]` at tests/unit/test_s008_workflow.py:35 (type-only).
- D4: 74 non-assert UP017 lines across app/ and tests/ plus one I001 reorder (tests/acceptance/test_s011_ac_001_dependencies.py); no runtime effect.

## Warnings carried from 25-verification.md
- W1: 1 skipped test (E2E_RECIPIENT_PHONE env guard, pre-existing spec 008).
- W2: safe_log_value may return 65 chars (64 + "…"); not idempotent at default limit; property test name overstates (checks idempotence only with limit=len(result)).
- W3: type: ignore added in test_s008_workflow.py:35 (resolved by D3).
- W4: non-assert UP017 / I001 test rewrites not in the authorized table (resolved by D4).
- W5: design-principles 0 FAIL / 99 WARN.

## Follow-ups
- safe_log_value returns up to 65 chars (not idempotent at default limit); consider ≤limit total or rename the property test.
- Optional: spec so the E2E_RECIPIENT_PHONE skip never appears.

## Remediation record
Phase 1: one BLOCK (traceability, attempt 1), resolved at phase 1 attempt 2. Phase 2: none. Source: 25-verification.md (SPEC_LOOP_COUNT=1, SPEC_PHASE1_RETRIES=1, SPEC_PHASE2_RETRIES=0).
PR: https://github.com/RexiAI/recepcionista-ai/pull/24 (6 commits)
