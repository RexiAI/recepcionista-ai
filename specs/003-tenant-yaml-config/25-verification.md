# Verification — spec 003-tenant-yaml-config

Attempt 1, phase 1 (SPEC_LOOP_COUNT=0, SPEC_PHASE1_RETRIES=0). Mode: full.

## Verdict: FAIL

Failing gate IDs: `traceability`

Reasons:
1. `traceability` exit 1, 20 findings. Two belong to spec 003: **AC-008-02** and **AC-008-04** have no test whose name carries the ID. Behavior is exercised by `test_ac_008_01_02_vendor_adapter_modules_are_gone` and `test_ac_008_03_04_old_vendor_paths_are_404` (combined-ID names), but the script matches per-ID and the gate is authoritative. Fix: name each test (or parametrize ids) so `AC-008-02`/`ac_008_02` and `AC-008-04`/`ac_008_04` appear.
2. The other 18 findings (AC-004-08..11, AC-005-08..13, AC-007-08..10, AC-008-06..10) are headings in untracked in-flight folders specs/004..010, whose IDs collide with spec 003's per-task ID namespace (`AC-<task>-<n>` not `AC-<spec>-<n>`). Not code defects of spec 003, but they make the gate exit 1 on this tree; resolve by keeping those folders out of the scan (e.g. run on a tree without them) or renumbering IDs. Recorded, routed to orchestrator.

All other gates clean: test-suite 313 passed exit 0; complexity (ruff C901, max 6) exit 0; design-principles 0 FAIL / 15 WARN exit 0; spot-check 2/2 correct.

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 1
at: 2026-11-26T09:14:24Z

{
  "checks": [1, 2],
  "passes": ["AC-001-01 — traced to a test", "AC-001-02 — traced to a test", "AC-001-03 — traced to a test", "AC-001-04 — traced to a test", "AC-001-05 — traced to a test", "AC-001-06 — traced to a test", "AC-001-07 — traced to a test", "AC-001-08 — traced to a test", "AC-001-09 — traced to a test", "AC-001-10 — traced to a test", "AC-001-11 — traced to a test", "AC-001-12 — traced to a test", "AC-001-13 — traced to a test", "AC-001-14 — traced to a test", "AC-001-15 — traced to a test", "AC-001-16 — traced to a test", "AC-001-17 — traced to a test", "AC-001-18 — traced to a test", "AC-001-19 — traced to a test", "AC-001-20 — traced to a test", "AC-001-21 — traced to a test", "AC-001-22 — traced to a test", "AC-001-23 — traced to a test", "AC-001-24 — traced to a test", "AC-001-25 — traced to a test", "AC-001-26 — traced to a test", "AC-001-27 — traced to a test", "AC-001-28 — traced to a test", "AC-001-29 — traced to a test", "AC-001-30 — traced to a test", "AC-002-01 — traced to a test", "AC-002-02 — traced to a test", "AC-002-03 — traced to a test", "AC-002-04 — traced to a test", "AC-002-05 — traced to a test", "AC-002-06 — traced to a test", "AC-002-07 — traced to a test", "AC-002-08 — traced to a test", "AC-002-09 — traced to a test", "AC-002-10 — traced to a test", "AC-002-11 — traced to a test", "AC-002-12 — traced to a test", "AC-002-13 — traced to a test", "AC-002-14 — traced to a test", "AC-002-15 — traced to a test", "AC-002-16 — traced to a test", "AC-003-01 — traced to a test", "AC-003-02 — traced to a test", "AC-003-03 — traced to a test", "AC-003-04 — traced to a test", "AC-003-05 — traced to a test", "AC-003-06 — traced to a test", "AC-003-07 — traced to a test", "AC-003-08 — traced to a test", "AC-004-01 — traced to a test", "AC-004-02 — traced to a test", "AC-004-03 — traced to a test", "AC-004-04 — traced to a test", "AC-004-05 — traced to a test", "AC-004-06 — traced to a test", "AC-004-07 — traced to a test", "AC-005-01 — traced to a test", "AC-005-02 — traced to a test", "AC-005-03 — traced to a test", "AC-005-04 — traced to a test", "AC-005-05 — traced to a test", "AC-005-06 — traced to a test", "AC-005-07 — traced to a test", "AC-006-01 — traced to a test", "AC-006-02 — traced to a test", "AC-006-03 — traced to a test", "AC-006-04 — traced to a test", "AC-006-05 — traced to a test", "AC-006-06 — traced to a test", "AC-007-01 — traced to a test", "AC-007-02 — traced to a test", "AC-007-03 — traced to a test", "AC-007-04 — traced to a test", "AC-007-05 — traced to a test", "AC-007-06 — traced to a test", "AC-007-07 — traced to a test", "AC-008-01 — traced to a test", "AC-008-03 — traced to a test", "AC-008-05 — traced to a test", "AC-009-01 — traced to a test", "AC-009-02 — traced to a test", "AC-009-03 — traced to a test", "AC-009-04 — traced to a test", "AC-009-05 — traced to a test", "AC-009-06 — traced to a test", "AC-009-07 — traced to a test", "AC-009-08 — traced to a test", "AC-009-09 — traced to a test", "AC-010-01 — traced to a test", "AC-010-02 — traced to a test"],
  "fails": ["AC-004-08 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-004-09 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-004-10 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-004-11 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-08 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-09 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-10 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-11 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-12 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-13 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-007-08 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-007-09 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-007-10 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-02 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-04 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-06 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-07 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-08 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-09 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-10 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced."]
}

Spec-003 scenario headings: 95; spec-003 untraced: AC-008-02, AC-008-04 (93/95 traced).

## Evidence: full test suite

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T09:14:10Z
Test-run hash: cf59a1159c71ae82b8fe6cb470beba4ba63b95705791b8291066ede6ef8ffa88

SUMMARY: mode=run exit=0 signal=0 log_lines=11 log=/tmp/opencode/v3/suite.log
Progress lines: 5 rows of dots, 313 tests, 100%; no failures, no skips (-rs reported none). Pre-run hash == post-run hash.
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check --select C901 app tests
exit: 0
at: 2026-11-26T09:14:44Z

All checks passed!
(pyproject [tool.ruff.lint.mccabe] max-complexity = 6; full `uv run ruff check app tests` also exit 0: All checks passed!)

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-26T09:14:44Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Possible duplication (2x identical 4-line block, first at ./app/domain/call_log.py:5): from dataclasses import dataclass /from datetime import datetime /from app.domain.enums import CallOutcome, Language /from __future__ import annotations", "file": "./app/domain/call_log.py", "line": "5" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/domain/call_log.py:16): duration_seconds: int /detected_languages: tuple[Language, ...] /outcome: CallOutcome /call_id: str", "file": "./app/domain/call_log.py", "line": "16" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_service.py", "line": "" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:25)", "file": "./session-start-check.sh", "line": "25" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:43)", "file": "./session-start-check.sh", "line": "43" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:14)", "file": "./session-end-check.sh", "line": "14" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:38)", "file": "./session-end-check.sh", "line": "38" }, { "message": "Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)", "file": "./app/adapters/messaging/in_memory.py", "line": "41" }, { "message": "Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)", "file": "./app/adapters/messaging/in_memory.py", "line": "46" }, { "message": "Naming: more than three parameters (SentMessage) (./app/adapters/messaging/in_memory.py:53)", "file": "./app/adapters/messaging/in_memory.py", "line": "53" }, { "message": "Naming: more than three parameters (__init__) (./app/api/errors.py:12)", "file": "./app/api/errors.py", "line": "12" }, { "message": "Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:97)", "file": "./app/core/tenant_factories.py", "line": "97" }, { "message": "Naming: more than three parameters (send_buttons) (./app/domain/ports.py:56)", "file": "./app/domain/ports.py", "line": "56" }, { "message": "Naming: more than three parameters (send_list) (./app/domain/ports.py:58)", "file": "./app/domain/ports.py", "line": "58" }, { "message": "Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)", "file": "./app/services/end_of_call.py", "line": "29" }]
}

0 FAIL, 15 WARN (flagged to Architect, not a stop).

## Evidence: scenario-to-behavior spot check

command: manual read of tests/acceptance/test_s003_ac_002_tenant_loader.py and tests/acceptance/test_s003_ac_008_remove_retell_vapi.py against 20-acceptance
exit: 0
at: 2026-11-26T09:15:08Z

- AC-002-03 (malformed YAML names file): test writes "tenant_id: [unclosed" to acme.yml, asserts TenantConfigError match "acme.yml" — matches Given/When/Then.
- AC-008-04 (old Vapi path 404): parametrized vendor="vapi" posts signed JSON to /v1/webhooks/voice/vapi/end-of-call, asserts 404 and code UNKNOWN_VOICE_VENDOR — matches (path carries the app's /v1 prefix).
Result: 2/2 correct assertions.

## Finding: no unaccounted behavior

Skim of diff (voice adapters retell/vapi deleted, config/deps/webhooks/sms changes) maps to tasks 1–10; no unaccounted logic identified. Not a command-backed check.

## Raw log: full test suite

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T09:14:10Z

........................................................................ [ 23%]
........................................................................ [ 46%]
........................................................................ [ 69%]
........................................................................ [ 92%]
.........................                                                [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/dbueno/projects/recepcionista-ai/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

---

# Re-verification — attempt 2, phase 1

Scoped: re-ran `traceability` (checks 1 and 2, default) and `test-suite`. Unchanged gates stand from attempt 1: complexity exit 0, design-principles exit 0 (0 FAIL / 15 WARN), spot-check 2/2.
Changes since attempt 1: AC-008-01..04 split into individually named tests; specs/004..010 moved out of the repo (specs/ = 003-tenant-yaml-config, assets).

## Verdict (attempt 2): PASS

## Evidence: scenario traceability (attempt 2)

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 0
at: 2026-11-26T10:24:46Z

{"checks": [1, 2], "passes_count": 95, "fails": []}
Delta: 95/95 spec-003 scenarios traced (was 93/95 + 18 cross-spec findings); fails [].

## Evidence: full test suite (attempt 2)

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T10:24:47Z
Test-run hash: 7ae4fd381c6b04557f13fe8d5c1c045ed4fb2238aa84e3a28eba6811098a5fe6

SUMMARY: mode=run exit=0 signal=0 log_lines=11 log=/tmp/opencode/v3/suite2.log
313 tests, 100%, no failures, no skips. Pre-run hash == post-run hash.
full log: §Raw log: full test suite (attempt 2)

## Raw log: full test suite (attempt 2)

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T10:24:47Z

........................................................................ [ 23%]
........................................................................ [ 46%]
........................................................................ [ 69%]
........................................................................ [ 92%]
.........................                                                [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/dbueno/projects/recepcionista-ai/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
