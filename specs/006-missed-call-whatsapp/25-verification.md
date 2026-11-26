# Verification — spec 006 missed-call WhatsApp

Attempt: 1, phase 1 (full run). Mode: full. Branch: spec/006-missed-call-whatsapp.
Env: SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0.

## Verdict: PASS

Failing gate IDs: none. Every gate ran and exited 0. Design-principles WARNs (53) recorded and flagged to the Architect; none is a FAIL.

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 0
at: 2026-11-26T11:35:04Z

{
  "checks": [1, 2],
  "passes": ["AC-001-01 — traced to a test", "AC-001-02 — traced to a test", "AC-001-03 — traced to a test", "AC-001-04 — traced to a test", "AC-001-05 — traced to a test", "AC-001-06 — traced to a test", "AC-001-07 — traced to a test", "AC-001-08 — traced to a test", "AC-001-09 — traced to a test", "AC-001-10 — traced to a test", "AC-002-01 — traced to a test", "AC-002-02 — traced to a test", "AC-002-03 — traced to a test", "AC-002-04 — traced to a test", "AC-002-05 — traced to a test", "AC-002-06 — traced to a test", "AC-002-07 — traced to a test", "AC-002-08 — traced to a test", "AC-003-01 — traced to a test", "AC-003-02 — traced to a test", "AC-003-03 — traced to a test", "AC-003-04 — traced to a test", "AC-003-05 — traced to a test", "AC-003-06 — traced to a test", "AC-003-07 — traced to a test", "AC-003-08 — traced to a test", "AC-004-01 — traced to a test", "AC-004-02 — traced to a test", "AC-004-03 — traced to a test", "AC-004-04 — traced to a test", "AC-004-05 — traced to a test", "AC-004-06 — traced to a test", "AC-004-07 — traced to a test", "AC-004-08 — traced to a test", "AC-004-09 — traced to a test", "AC-004-10 — traced to a test", "AC-004-11 — traced to a test", "AC-005-01 — traced to a test", "AC-005-02 — traced to a test", "AC-005-03 — traced to a test", "AC-005-04 — traced to a test", "AC-005-05 — traced to a test", "AC-005-06 — traced to a test", "AC-005-07 — traced to a test", "AC-006-01 — traced to a test", "AC-006-02 — traced to a test", "AC-006-03 — traced to a test", "AC-006-04 — traced to a test", "AC-006-05 — traced to a test", "AC-007-01 — traced to a test", "AC-007-02 — traced to a test", "AC-007-03 — traced to a test", "AC-007-04 — traced to a test", "AC-007-05 — traced to a test", "AC-007-06 — traced to a test", "AC-007-07 — traced to a test", "AC-007-08 — traced to a test", "AC-007-09 — traced to a test", "AC-007-10 — traced to a test", "AC-008-01 — traced to a test", "AC-008-02 — traced to a test", "AC-008-03 — traced to a test", "AC-008-04 — traced to a test"],
  "fails": []
}

Spec-006 scenario headings: 63 (AC-001 10, AC-002 8, AC-003 8, AC-004 11, AC-005 7, AC-006 5, AC-007 10, AC-008 4); 63/63 traced, 0 dangling.
Note: a first invocation with an explicit positional arg (`--json specs/006-missed-call-whatsapp`) exited 1 because the positional is SPECS_DIR (expects `specs`), so in-flight 006 IDs resolved against archived docs/changes/004; that was an invocation error, not a finding. The default invocation above is the gate of record.

## Evidence: full test suite

command: uv run pytest
exit: 0
at: 2026-11-26T11:35:35Z
Test-run hash: 3320e7d552d79908019a569156b9a358d306ab8dd61afcc3adfa573294378d7c

SUMMARY: mode=run exit=0 signal=0 log_lines=14 log=/tmp/pipeline/006-verifier-suite.log
470 passed, 1 warning in 18.78s
0 skipped. Pre-run hash equal to post-run hash (tree unchanged during run).
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check --select C901 app tests   (pyproject: [tool.ruff.lint.mccabe] max-complexity = 6)
exit: 0
at: 2026-11-26T11:35:39Z

All checks passed!

Supplementary (same timestamp window, CI-identical):
- `uv run ruff check .` → exit 0, "All checks passed!"
- `uv run ruff format --check .` → exit 0, "197 files already formatted"
- `uv run mypy --strict app` → exit 0, "Success: no issues found in 83 source files"

## Evidence: bandit (CI security gate)

command: uv run bandit -r app/
exit: 0
at: 2026-11-26T11:35:39Z

Test results:
	No issues identified.
Code scanned:
	Total lines of code: 3155
	Total lines skipped (#nosec): 0
Total issues (by severity): Undefined 0, Low 0, Medium 0, High 0

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-26T11:35:43Z

tier: mvp; gates: complexity, dry, yagni, solid, component-per-file, property-tests, comments, naming, null-discipline
fails: [] (0 FAIL)
warns: 53

WARN: Cyclomatic complexity >6 (python): ./app/services/whatsapp_booking.py:43:52:_price_line:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/core/tenant_config.py:223:231:_routing_problems:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:25:34:_reply_id:CC=10 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:34:41:_profile_name:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:50): to: str, /template_name: str, /params: Mapping[str, str], /self,
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:51): template_name: str, /params: Mapping[str, str], /buttons: Sequence[Button] = (), /to: str,
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:49): self, /to: str, /template_name: str, /def send_template(
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:59): if isinstance(sent, Err): /return sent /try: /)
WARN: Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:12): validate_rows, /) /from app.domain.ports import MessagingResult /validate_buttons,
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/meta_webhooks.py:52): raise ApiError(400, "INVALID_PAYLOAD", "body is not valid JSON") from None /if not isinstance(payload, dict): /raise ApiError(400, "INVALID_PAYLOAD", "body must be a JSON object") /except ValueError:
WARN: Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:52): params: Mapping[str, str], /buttons: Sequence[Button] = (), /) -> MessagingResult: /template_name: str,
WARN: Possible duplication (2x identical 4-line block, first at ./app/adapters/calendar/http_client.py:72): method: str, /url: str, /*, /self,
WARN: Possible duplication (2x identical 4-line block, first at ./app/adapters/calendar/calcom.py:8): import httpx /from app.adapters.calendar.attendee import Attendee /from app.adapters.calendar.staff_calendar import StaffCalendarGateway, iso_z, parse_utc /from typing import Any
WARN: Possible duplication (2x identical 4-line block, first at ./app/services/whatsapp_booking.py:74): if choice is None: /self._offers.offer(tenant, phone) /return /choice = self._store.get_choice(tenant.config.tenant_id, phone, token)
WARN: SRP: possible god file (python) — ./app/core/tenant_factories.py: 139 lines, 17 methods (split by responsibility)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/http_client.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)
WARN: Comments: comment restates the following line (./session-start-check.sh:25)
WARN: Comments: comment restates the following line (./session-start-check.sh:43)
WARN: Comments: comment restates the following line (./session-end-check.sh:14)
WARN: Comments: comment restates the following line (./session-end-check.sh:38)
WARN: Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:33)
WARN: Naming: more than three parameters (_attempt) (./app/adapters/calendar/http_client.py:83)
WARN: Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:48)
WARN: Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:66)
WARN: Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:108)
WARN: Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)
WARN: Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)
WARN: Naming: more than three parameters (send_buttons) (./app/adapters/messaging/meta_cloud.py:68)
WARN: Naming: more than three parameters (send_list) (./app/adapters/messaging/meta_cloud.py:75)
WARN: Naming: more than three parameters (_post) (./app/adapters/messaging/meta_cloud.py:108)
WARN: Naming: more than three parameters (__init__) (./app/api/errors.py:12)
WARN: Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:131)
WARN: Naming: more than three parameters (send_buttons) (./app/domain/ports.py:58)
WARN: Naming: more than three parameters (send_list) (./app/domain/ports.py:60)
WARN: Naming: more than three parameters (record_followup) (./app/repositories/whatsapp_store.py:38)
WARN: Naming: more than three parameters (create_token) (./app/repositories/whatsapp_store.py:71)
WARN: Naming: more than three parameters (get_choice) (./app/repositories/whatsapp_store.py:84)
WARN: Naming: more than three parameters (_set_booked) (./app/repositories/whatsapp_store.py:98)
WARN: Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)
WARN: Naming: more than three parameters (_quota_exhausted) (./app/services/followup.py:55)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/followup.py:62)
WARN: Naming: more than three parameters (record_followup) (./app/services/followup.py:77)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/outbound.py:23)
WARN: Naming: more than three parameters (_row) (./app/services/slot_offer.py:59)
WARN: Naming: more than three parameters (create_token) (./app/services/slot_offer.py:61)
WARN: Naming: more than three parameters (select) (./app/services/whatsapp_booking.py:72)
WARN: Naming: more than three parameters (decline) (./app/services/whatsapp_booking.py:83)
WARN: Naming: more than three parameters (_book) (./app/services/whatsapp_booking.py:96)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_booking.py:116)
WARN: Naming: more than three parameters (_apologise) (./app/services/whatsapp_booking.py:118)

Flag to Architect: heuristic CC WARNs on meta_inbound._reply_id (CC=10), _profile_name (7), whatsapp_booking._price_line (7) are the script's approximate heuristic; the real linter (ruff C901, max 6) passes. Two DRY WARNs (meta_webhooks.py:52 JSON-parse block; whatsapp_booking.py:74 choice-lookup block) are review hints.
Property tests: tests/property/test_whatsapp_properties.py has 5 @given properties (`grep -c "@given"` = 5) — Coder claim confirmed.

## Evidence: scenario-to-behavior spot check

command: manual read of 20-acceptance scenarios vs tests (AC-002-06, AC-005-05, AC-007-07, AC-002-05)
exit: 0
at: 2026-11-26T11:37:00Z

- AC-002-06 (Graph 503 every request ⇒ exactly 3 requests, Err UPSTREAM_UNAVAILABLE): test_ac_002_06_5xx_retried_three_times asserts len(wire.requests)==3 and code UPSTREAM_UNAVAILABLE. Matches.
- AC-005-05 (signed POST, unknown phone_number_id ⇒ 200, log names id, no message sent): test asserts status 200, a log record containing "999", messaging.messages == []. Matches.
- AC-007-07 (tap "No" ⇒ no booking, fresh slot list): test asserts calendar.booked == [] and last message kind "list". Matches.
- AC-002-05 (4xx not retried, body not leaked): asserts 1 request, UPSTREAM_REJECTED, "secret-detail" absent from error detail but present in server log. Matches Task 2.
No false greens found.

## Finding: no unaccounted behavior

Coder deviations judged:
1. Optional `buttons` param on MessagingGateway.send_template (ports.py, in_memory.py) — ACCOUNTED: Task 4 "send_template(... ) with a quick-reply button 'Ver citas'" and AC-004-01 ("with a 'Ver citas' button") require a button on the template; default `()` keeps spec-003 callers source-compatible; buttons validated by the shared port validator.
2. Separate Meta retry loop (meta_cloud.py MAX_ATTEMPTS=3, 5xx/timeout only) — ACCOUNTED: Task 2 mandates it; AC-002-05..08. No other retry helper exists in app/ (grep "retry|backoff"), so no duplication.
3. Meta unknown phone_number_id ⇒ 200 + log — ACCOUNTED: Task 5 "Unknown tenant ⇒ 200 + log (no processing)", AC-005-05.

Notes (out of scope, not gate findings; propose follow-up review):
- meta_webhooks.receive parses JSON before signature check (needed: secret is per-tenant, resolved from metadata.phone_number_id). docs/SECURITY.md §Internal and Machine-Facing Endpoints prefers auth before body parsing; consider a body-size cap.
- Multi-entry payload: tenants processed sequentially; a later entry with bad signature raises 403 after earlier entries already handled.
- Unknown phone_number_id logged unsanitised (log-injection hygiene).

## Finding: spec-003 test AC-001-13 change

Changed: tests/acceptance/test_s003_ac_001_tenant_schema.py, `test_ac_001_13_meta_cloud_rejected_until_implemented` → `test_ac_001_13_meta_cloud_accepted_when_complete`; assertion flipped from "whatsapp.provider in failed keys" to "meta_cloud with access_token_env, app_secret_env, templates.missed_call_followup validates".
Legitimacy per docs/TESTING.md §Tests That Encode a Defect: the old assertion encoded a "not yet implemented" placeholder (archived docs/changes/003 heading "AC-001-13 — meta_cloud rejected until implemented"); spec 006 implements it. Human authorization recorded in 10-tasks.md Task 1 ("Authorized (human, 2026-11-26)") and §Resolved questions. Scenario ID AC-001-13 kept verbatim (step 5 ✓). Step 6 (record in commit/PR body) is pending — PR Opener must include it. LEGITIMATE.

## Claims re-checked

| Claim | Result |
|---|---|
| 470 green | 470 passed, 0 skipped ✓ |
| CC ≤6 | ruff C901 max 6 exit 0 ✓ (heuristic WARNs only) |
| principles 0 FAIL / 53 WARN | 0 FAIL / 53 WARN ✓ |
| bandit -r app/ clean | exit 0, no issues ✓ |
| 5 Hypothesis properties | 5 @given ✓ |
| 63 scenarios traced | 63/63 ✓ |

## Raw log: full test suite

command: uv run pytest
exit: 0
at: 2026-11-26T11:35:35Z

........................................................................ [ 15%]
........................................................................ [ 30%]
........................................................................ [ 45%]
........................................................................ [ 61%]
........................................................................ [ 76%]
........................................................................ [ 91%]
......................................                                   [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/dbueno/projects/recepcionista-ai/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
470 passed, 1 warning in 18.78s
