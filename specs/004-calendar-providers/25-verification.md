# Verification — spec 004-calendar-providers

Attempt 1, phase 1 (full run). Mode: full. SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0.

## Verdict: PASS

Failing gate IDs: none. Warnings: design-principles 31 WARN (0 FAIL); test-run hash tool error (see test suite block).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 0
at: 2026-11-26T10:44:39Z

{
  "checks": [1, 2],
  "passes": ["AC-001-01 — traced to a test", "AC-001-02 — traced to a test", "AC-001-03 — traced to a test", "AC-001-04 — traced to a test", "AC-002-01 — traced to a test", "AC-002-02 — traced to a test", "AC-002-03 — traced to a test", "AC-002-04 — traced to a test", "AC-002-05 — traced to a test", "AC-002-06 — traced to a test", "AC-002-07 — traced to a test", "AC-002-08 — traced to a test", "AC-002-09 — traced to a test", "AC-002-10 — traced to a test", "AC-002-11 — traced to a test", "AC-003-01 — traced to a test", "AC-003-02 — traced to a test", "AC-003-03 — traced to a test", "AC-003-04 — traced to a test", "AC-003-05 — traced to a test", "AC-003-06 — traced to a test", "AC-003-07 — traced to a test", "AC-004-01 — traced to a test", "AC-004-02 — traced to a test", "AC-005-01 — traced to a test", "AC-005-02 — traced to a test", "AC-005-03 — traced to a test", "AC-005-04 — traced to a test", "AC-005-05 — traced to a test", "AC-005-06 — traced to a test", "AC-005-07 — traced to a test", "AC-006-01 — traced to a test", "AC-006-02 — traced to a test", "AC-006-03 — traced to a test", "AC-006-04 — traced to a test", "AC-006-05 — traced to a test", "AC-006-06 — traced to a test", "AC-007-01 — traced to a test", "AC-007-02 — traced to a test", "AC-007-03 — traced to a test", "AC-007-04 — traced to a test", "AC-007-05 — traced to a test", "AC-007-06 — traced to a test", "AC-007-07 — traced to a test", "AC-008-01 — traced to a test", "AC-008-02 — traced to a test", "AC-008-03 — traced to a test", "AC-008-04 — traced to a test", "AC-008-05 — traced to a test"],
  "fails": []
}

49/49 scenarios traced (AC-001-01..AC-008-05), fails: [].

## Evidence: full test suite

command: uv run pytest -q
exit: 0
at: 2026-11-26T10:44:43Z
Test-run hash: unavailable — `.standards/scripts/test-run-reuse.sh --print-hash` (pre and post) printed: `fatal: Unable to hash .standards 393ecd1ea66990b72ce4aa2baa527dfa1a7ccbe23c53e1afe2e94c0184a5d76d` (dirty submodule pointer bump to 0622521 is intentional; hash helper is not a gate — recorded as warning).

SUMMARY: mode=run exit=0 signal=0 log_lines=12 log=/tmp/opencode/pipeline/004-verifier-suite.log
Progress dots: 5×72 + 14 = 374 tests, 0 failed, 0 skipped. Coder's "374 green" claim confirmed.
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check --select C901 --config 'lint.mccabe.max-complexity=6' app tests
exit: 0
at: 2026-11-26T10:44:52Z

All checks passed!

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-26T10:44:52Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:59): if isinstance(sent, Err): /return sent /try: /)", "file": "./app/adapters/calendar/calcom.py", "line": "59" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/calendar/http_client.py:72): method: str, /url: str, /*, /self,", "file": "./app/adapters/calendar/http_client.py", "line": "72" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/calendar/calcom.py:8): import httpx /from app.adapters.calendar.attendee import Attendee /from app.adapters.calendar.staff_calendar import StaffCalendarGateway, iso_z, parse_utc /from typing import Any", "file": "./app/adapters/calendar/calcom.py", "line": "8" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/domain/call_log.py:5): from dataclasses import dataclass /from datetime import datetime /from app.domain.enums import CallOutcome, Language /from __future__ import annotations", "file": "./app/domain/call_log.py", "line": "5" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/calendar/calcom.py:13): from app.domain.ports import CalendarBookResult, CalendarSlotsResult /from app.domain.result import Err, Ok /BASE_URL = \"https: /from app.domain.events import Slot", "file": "./app/adapters/calendar/calcom.py", "line": "13" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/calendar/calcom.py:11): from app.domain.events import Slot /from app.domain.ports import CalendarBookResult, CalendarSlotsResult /from app.domain.result import Err, Ok /from app.adapters.calendar.staff_calendar import StaffCalendarGateway, iso_z, parse_utc", "file": "./app/adapters/calendar/calcom.py", "line": "11" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/calendar/calcom.py:10): from app.adapters.calendar.staff_calendar import StaffCalendarGateway, iso_z, parse_utc /from app.domain.events import Slot /from app.domain.ports import CalendarBookResult, CalendarSlotsResult /from app.adapters.calendar.attendee import Attendee", "file": "./app/adapters/calendar/calcom.py", "line": "10" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/calendar/calcom.py:9): from app.adapters.calendar.attendee import Attendee /from app.adapters.calendar.staff_calendar import StaffCalendarGateway, iso_z, parse_utc /from app.domain.events import Slot /import httpx", "file": "./app/adapters/calendar/calcom.py", "line": "9" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/domain/call_log.py:16): duration_seconds: int /detected_languages: tuple[Language, ...] /outcome: CallOutcome /call_id: str", "file": "./app/domain/call_log.py", "line": "16" }, { "message": "SRP: possible god file (python) — ./app/core/tenant_factories.py: 127 lines, 16 methods (split by responsibility)", "file": "./app/core/tenant_factories.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_service.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/http_client.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/http_client.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/calendly.py", "line": "" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:25)", "file": "./session-start-check.sh", "line": "25" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:43)", "file": "./session-start-check.sh", "line": "43" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:14)", "file": "./session-end-check.sh", "line": "14" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:38)", "file": "./session-end-check.sh", "line": "38" }, { "message": "Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:33)", "file": "./app/adapters/calendar/calcom.py", "line": "33" }, { "message": "Naming: more than three parameters (_attempt) (./app/adapters/calendar/http_client.py:83)", "file": "./app/adapters/calendar/http_client.py", "line": "83" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:48)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "48" }, { "message": "Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:66)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "66" }, { "message": "Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:108)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "108" }, { "message": "Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)", "file": "./app/adapters/messaging/in_memory.py", "line": "41" }, { "message": "Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)", "file": "./app/adapters/messaging/in_memory.py", "line": "46" }, { "message": "Naming: more than three parameters (SentMessage) (./app/adapters/messaging/in_memory.py:53)", "file": "./app/adapters/messaging/in_memory.py", "line": "53" }, { "message": "Naming: more than three parameters (__init__) (./app/api/errors.py:12)", "file": "./app/api/errors.py", "line": "12" }, { "message": "Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:120)", "file": "./app/core/tenant_factories.py", "line": "120" }, { "message": "Naming: more than three parameters (send_buttons) (./app/domain/ports.py:58)", "file": "./app/domain/ports.py", "line": "58" }, { "message": "Naming: more than three parameters (send_list) (./app/domain/ports.py:60)", "file": "./app/domain/ports.py", "line": "60" }, { "message": "Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)", "file": "./app/services/end_of_call.py", "line": "29" }]
}

0 FAIL, 31 WARN (tier mvp) — matches Refactorer claim. WARNs flagged for the Architect, not a stop.

## Evidence: scenario-to-behavior spot check

command: manual read of AC-004-01, AC-004-02, AC-005-03, AC-005-04 against tests/acceptance/test_s004_ac_004_synthetic_attendee.py and tests/acceptance/test_s004_ac_005_resilient_http.py
exit: 0
at: 2026-11-26T10:45:30Z

- AC-004-01: asserts email == "34600111222@book.example.com", name == "Marta", "+34600111222" in notes — matches Then clauses.
- AC-004-02: phone "600111222" → Err, kind INVALID_ATTENDEE — matches.
- AC-005-03: stub 400 on POST → len(recorder.requests) == 1 — matches.
- AC-005-04: 429 Retry-After "2" then 200 → sleeps == [2.0] — matches.
Property tests present: tests/property/test_calendar_properties.py (ran in suite).

## Evidence: no unaccounted behavior

command: git diff --stat; git status --short -uall; git diff -- tests app/domain/events.py app/adapters/calendar/in_memory.py pyproject.toml
exit: 0
at: 2026-11-26T10:45:40Z

- tests/acceptance/test_s003_ac_001_tenant_schema.py: test_ac_001_12 changed from "calcom rejected" to "booksy rejected", scenario ID AC-001-12 preserved. Legitimate per docs/TESTING.md §Tests That Encode a Defect: not a defect fix but a human-decided spec change — 10-tasks.md line 23 makes calendar.provider ∈ {in_memory, calcom, calendly} and "booksy stays rejected"; human decision recorded in 00-informal "Decisions (human, 2026-11-25)" (cited by 10-tasks.md line 3; informal file not read by Verifier). Record the assertion change in the PR body.
- pyproject.toml: httpx moved dev → runtime deps — required by new adapters (calcom/calendly/http_client, tasks AC-005..007). Accounted.
- Slot.staff_id, list_free_slots(staff_id) — task AC-003 (calendar port staff). Accounted.
- .standards submodule bump to 0622521 — intentional per orchestrator.
- No logic found that traces to no task.

## Raw log: full test suite

command: uv run pytest -q
exit: 0
at: 2026-11-26T10:44:43Z

........................................................................ [ 19%]
........................................................................ [ 38%]
........................................................................ [ 57%]
........................................................................ [ 77%]
........................................................................ [ 96%]
..............                                                           [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/dbueno/projects/recepcionista-ai/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

## Post-PR CI check

### Round 1 (phase 2, attempt 1) — FAIL

PR: https://github.com/RexiAI/recepcionista-ai/pull/12
Head SHA: 90edfeb43b538a0d3c949c17be9bb9b96dc74c67

command: gh pr checks 12 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-26T10:48:20Z

| Check | Workflow | Bucket | Result |
|---|---|---|---|
| Unit Tests | CI | pass | PASS |
| Lint & Format | CI | pass | PASS |
| Typecheck | CI | pass | PASS |
| Integration Tests | CI | pass | PASS |
| Contract Tests | CI | pass | PASS |
| security / CodeQL SAST | Security scans | pass | PASS |
| security / Trivy Filesystem Scan | Security scans | pass | PASS |
| Security Scan | CI | fail | FAIL |
| Build & Release | CI | skipping | not run (not a pass) |
| Docker Build & Push | CI | skipping | not run (not a pass) |

Failing check IDs (gh api repos/RexiAI/recepcionista-ai/commits/90edfeb.../check-runs, conclusion == "failure"):
- Security Scan — 139856178382 (run 45804529230)

Concrete failure reason (gh run view 45804529230 --log-failed), step `uv run bandit -r app/`:

```
>> Issue: [B311:blacklist] Standard pseudo-random generators are not suitable for security/cryptographic purposes.
   Severity: Low   Confidence: High
   CWE: CWE-330 (https://cwe.mitre.org/data/definitions/330.html)
   Location: app/adapters/calendar/http_client.py:43:11
42	def _random_jitter() -> float:
43	    return random.uniform(0.0, JITTER_SECONDS)
##[error]Process completed with exit code 1.
```

Diagnosis: new code in spec 004 (task AC-005 resilient HTTP, retry jitter) uses `random.uniform`; bandit B311 fails CI. Route: Coder/Refactorer (structural/security lint, no behavior change). Verifier does not fix. Phase-2 budget: 1 of 3 rounds used.
