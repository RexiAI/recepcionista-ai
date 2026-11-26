# 004-calendar-providers

> Spec pipeline archive. Original source: `specs/004-calendar-providers/` (deleted by this script).
> Archived: 2026-11-26

## Original ask

# 004 — Calendar providers: Cal.com and Calendly (Booksy deferred)

## Why
Tenants book through the scheduling tool they already use. Slots offered to the
customer must be real availability, and choosing one must create the booking
automatically in that tool.

## What
- Implement the calendar port for **Cal.com** (API v2) and **Calendly** (API v2),
  registered in the factory from spec 003.
- Operations: list available slots per staff member within horizon; create booking
  for chosen slot + customer name/phone; handle "slot no longer available" as a
  Result error (re-offer slots), never an exception.
- Cal.com target (MVP): Cal.com **cloud free plan**, API v2. Free-tier API access is unverified
  (docs/research/booking-providers.md) — first task verifies it; if blocked, report, do not pay.
  Self-hosting (Cal.diy, VPS+Docker, not Vercel) is a later spec.
- Calendly: verify which plan allows booking creation via API; if paid-only, document it
  and mark adapter accordingly.
- Booksy: NOT implemented. A research spike (separate) decides if its API is reachable.
- Resilience: timeouts + retry with backoff on provider calls (docs/RESILIENCE.md).
- Upstream error bodies never reach the customer (docs/SECURITY.md).

## Testing
Contract-style tests with recorded/stubbed HTTP; E2E against real sandboxes in spec 008.

## Decisions (human, 2026-11-25 "todo ok")
- Attendee email: synthetic address derived from the phone, e.g. `34600111222@<tenant booking domain>` (configurable domain),
  real phone in booking notes. Customer is never asked for an email. Confirmations go via WhatsApp.
- YAML holds provider event-type id per staff member. Calendly Free = 1 event type; multi-staff tenants need paid plan (document).
- (2026-11-26) Calendly: do NOT send the customer phone to Calendly in any field (no `text_reminder_number`).
  Reason: Calendly sends SMS to that number (Automations text reminders via Twilio on paid plans, and an SMS opt-in
  confirmation text when a host books on behalf) — https://calendly.com/help/how-to-send-text-messages-with-automations ,
  https://community.calendly.com/how-do-i-40/reminder-text-to-invitee-now-requires-text-reminders-6007 .
  Booking is identified by the synthetic email (which embeds the phone digits). Cal.com: phone stays in booking notes only.

## Tasks

# 004 — Calendar providers: Cal.com and Calendly: tasks

Source: `00-informal.md` incl. "## Decisions (human, 2026-11-25)". Builds on spec 003
(`TenantConfig`, `TenantConfigError`, `CalendarProviderFactory`, `CalendarGateway` port).
Stack: Python / FastAPI, pydantic v2. Booksy is NOT implemented (stays rejected by the schema).
Tests use recorded/stubbed HTTP only; no test calls a real provider (real sandboxes: spec 008).

## Task 1 — Provider access verification record
Scenarios: `20-acceptance/AC-001-provider-access-record.md`
- `docs/research/calendar-provider-access.md` exists with one section per provider (`Cal.com`, `Calendly`).
- Each section has a line `Verdict: AVAILABLE` or `Verdict: BLOCKED`, a `Checked:` ISO date, the plan
  checked (Cal.com: cloud free plan, API v2; Calendly: Free), and at least one source URL.
- Cal.com section states whether a free-plan API key can call the slots and create-booking endpoints.
  If `BLOCKED`: the section says so, no paid plan is purchased, and Task 6 stays implemented against
  recorded fixtures but the doc names the blocker (the adapter is not removed).
- Calendly section states the Free-plan limit of one event type and that multi-staff tenants need a paid plan.
- The doc lists, per provider, the HTTP status + error body shape that means "slot no longer available";
  those shapes are the ones the recorded fixtures for Tasks 6/7 use.
- No API key, token or real tenant id appears in the doc or in any committed fixture.

## Task 2 — Schema: `calcom` / `calendly` calendar settings
Scenarios: `20-acceptance/AC-002-calendar-schema.md`
- `calendar.provider` ∈ {`in_memory`, `calcom`, `calendly`}. `booksy` stays rejected (error on `calendar.provider`).
- For `calcom` and `calendly`, `calendar` requires `api_key_env` (env var name, spec 003 rule) and
  `booking_email_domain` (lowercase hostname, ≥2 labels, matching
  `^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$`); missing/invalid ⇒ error naming the key.
- For `in_memory`, `api_key_env` and `booking_email_domain` are optional (extra keys still forbidden).
- Each `staff` entry gains `event_type_id` (non-empty string). Required for every staff entry when
  provider is `calcom` or `calendly`; error names `staff.<index>.event_type_id`.
  For `calcom` it must be all digits (`^[0-9]+$`); for `calendly` it must start with
  `https://api.calendly.com/event_types/`.
- `calcom`/`calendly` tenant with an empty `staff` list ⇒ error on `staff`.

## Task 3 — Calendar port: per-staff slots
Scenarios: `20-acceptance/AC-003-calendar-port-staff.md`
- `Slot` gains optional `staff_id: str | None = None` (the staff `provider_id`); existing construction rule unchanged.
- `CalendarGateway.list_free_slots(start, end, staff_id: str | None = None)`: with `staff_id`, only that
  staff member's slots; with `None`, slots of every configured staff member, merged and sorted by `start`
  (ties by `staff_id`). Every returned slot from `calcom`/`calendly` carries its `staff_id`.
- Unknown `staff_id` ⇒ `Err` with new kind `UNKNOWN_STAFF`, no HTTP call. New kinds `UNKNOWN_STAFF` and `INVALID_ATTENDEE` are added to `CalendarErrorKind`.
- `end <= start`, or `end - start` greater than `slots.booking_horizon_days` ⇒ `Err` kind `INVALID_RANGE`, no HTTP call.
- `book(slot, details)` books with the staff member named by `slot.staff_id`; `staff_id is None` on a
  `calcom`/`calendly` gateway ⇒ `Err` `UNKNOWN_STAFF`, no HTTP call.
- `InMemoryCalendarGateway` accepts and ignores `staff_id`; existing in-memory behavior and tests unchanged.
- `BookingService` keeps compiling against the port (passes no `staff_id`); no other service behavior changes.

## Task 4 — Synthetic attendee identity
Scenarios: `20-acceptance/AC-004-synthetic-attendee.md`
- One pure function builds the attendee for both adapters from `CallerDetails` + `booking_email_domain`:
  - `email` = E.164 phone without `+`, `@`, domain (e.g. `+34600111222` + `book.example.com` ⇒
    `34600111222@book.example.com`).
  - `name` = caller name.
  - `notes` contains the real E.164 phone verbatim. `notes` is used by the Cal.com adapter only;
    the Calendly adapter never sends `notes` (decision 2026-11-26).
- The customer is never asked for an email: no new email field on `CallerDetails` or any inbound flow.
- Phone not E.164 ⇒ `Err` kind `INVALID_ATTENDEE`, no HTTP call.

## Task 5 — Shared resilient HTTP client for calendar providers
Scenarios: `20-acceptance/AC-005-resilient-http.md`
- One client used by both adapters (no per-adapter retry copy). Per-request timeout 5 s
  (`docs/RESILIENCE.md` external default).
- Retries: max 3 attempts total. Retried: 5xx, 429, connection error, timeout. Never retried: any other 4xx.
- Backoff before attempt n (n=2,3): `100 ms * 2^(n-2)` + jitter in `[0, 100 ms)`, capped at 10 s;
  on 429 with a numeric `Retry-After` (seconds), wait that value instead, capped at 10 s.
- Sleep and jitter source are injectable so tests assert delays without real sleeping.
- After the last failed attempt the client returns an error value; it never raises to the adapter's caller.
- `POST` create-booking calls are retried only on 5xx/429/timeout/connection error, same budget.
- Authorization header value is never logged.

## Task 6 — Cal.com adapter (API v2)
Scenarios: `20-acceptance/AC-006-calcom-adapter.md`
- `CalcomCalendarGateway` implements `CalendarGateway`; bearer auth with the value of the env var named by
  `calendar.api_key_env` (read at build time).
- `list_free_slots` calls the Cal.com v2 slots endpoint once per staff `event_type_id` in range, parses
  slots into `Slot(start, start + slot_length, staff_id)` as timezone-aware UTC datetimes.
- `book` calls Cal.com v2 create-booking with the staff's `event_type_id`, slot start (UTC),
  attendee name/email from Task 4, attendee time zone = tenant `timezone`, and the notes; success ⇒
  `Ok(<booking uid>)`.
- Slot-unavailable response (per Task 1 record) ⇒ `Err` kind `SLOT_TAKEN`.
- Any other failure (non-retryable 4xx, exhausted retries, unparsable body) ⇒ `Err` kind `UNAVAILABLE`
  with a static `detail` that contains no upstream body text; full upstream body logged server-side with
  the Authorization header masked.
- No exception escapes either method.

## Task 7 — Calendly adapter (API v2)
Scenarios: `20-acceptance/AC-007-calendly-adapter.md`
- `CalendlyCalendarGateway` implements `CalendarGateway`; bearer auth from `calendar.api_key_env`.
- `list_free_slots` calls `GET /event_type_available_times` per staff `event_type_id`; ranges longer than
  7 days are split into consecutive ≤7-day windows (Calendly limit), results concatenated without duplicates.
- `book` calls `POST /invitees` with `event_type` (staff URI), `start_time` (UTC ISO-8601),
  `invitee` {name, email (Task 4), timezone = tenant `timezone`}; 201 ⇒ `Ok(<invitee uri>)`.
- The customer phone is never sent to Calendly (decision 2026-11-26; Calendly texts that number):
  no `text_reminder_number`, no `questions_and_answers`/notes/location carrying it, and the phone digits
  appear in the request body only inside the synthetic `invitee.email`.
- Slot-unavailable response (per Task 1 record) ⇒ `Err` `SLOT_TAKEN`; "event type requires payment" 400 and
  every other failure ⇒ `Err` `UNAVAILABLE` with static detail, no upstream text; full body logged masked.
- No exception escapes either method.

## Task 8 — Factory registration, example config, docs
Scenarios: `20-acceptance/AC-008-registration-docs.md`
- Default `CalendarProviderFactory` registers `calcom` and `calendly` (one `register` call each);
  spec 003's "every schema-accepted provider is registered" check stays green.
- Building a `calcom`/`calendly` gateway whose `api_key_env` is unset is already a startup
  `TenantConfigError` (spec 003 loader); the builder reads the value once.
- `config/tenants/example.yml` documents (as comments) a `calcom` and a `calendly` calendar block,
  including `booking_email_domain` and per-staff `event_type_id`; the active block stays `in_memory` so it validates.
- README states: Cal.com and Calendly supported; customer emails are synthetic
  (`<digits>@<booking_email_domain>`; real phone in Cal.com booking notes only, never sent to Calendly;
  confirmations via WhatsApp);
  Calendly Free allows one event type, so multi-staff tenants need a paid Calendly plan; Booksy unsupported.

## Open questions (non-blocking)
1. `BookingService` still books "next available, any staff"; letting the customer choose staff is left to the
   flow specs (005/006/007). Default: no service change here beyond compiling.
2. Synthetic-domain mailbox: whether `booking_email_domain` must receive mail (provider confirmation emails)
   is an ops concern; default: not handled in this spec.

## Acceptance scenarios

## AC-001-01 — Record has a verdict per provider
## AC-001-02 — Slot-unavailable shape is recorded
## AC-001-03 — Calendly Free limit documented
## AC-001-04 — No secrets committed
## AC-002-01 — calcom tenant accepted
## AC-002-02 — calendly tenant accepted
## AC-002-03 — booksy still rejected
## AC-002-04 — Missing api_key_env
## AC-002-05 — Missing booking_email_domain
## AC-002-06 — Invalid booking_email_domain
## AC-002-07 — in_memory needs no provider settings
## AC-002-08 — Missing event_type_id on a staff entry
## AC-002-09 — calcom event_type_id must be numeric
## AC-002-10 — calendly event_type_id must be an event type URI
## AC-002-11 — Provider tenant needs staff
## AC-003-01 — Filter by staff
## AC-003-02 — All staff merged and sorted
## AC-003-03 — Unknown staff
## AC-003-04 — Range end before start
## AC-003-05 — Range beyond horizon
## AC-003-06 — Book without staff
## AC-003-07 — In-memory ignores staff
## AC-004-01 — Email derived from phone
## AC-004-02 — Non-E.164 phone rejected
## AC-005-01 — 5xx retried then succeeds
## AC-005-02 — Max 3 attempts
## AC-005-03 — 4xx not retried
## AC-005-04 — 429 honors Retry-After
## AC-005-05 — Retry-After capped
## AC-005-06 — Timeout retried
## AC-005-07 — Authorization never logged
## AC-006-01 — List slots
## AC-006-02 — Create booking
## AC-006-03 — Slot no longer available
## AC-006-04 — Upstream error not leaked
## AC-006-05 — Exhausted retries
## AC-006-06 — Unparsable body
## AC-007-01 — List slots
## AC-007-02 — Range over 7 days split
## AC-007-03 — Create booking
## AC-007-04 — Slot no longer available
## AC-007-05 — Paid event type
## AC-007-06 — Exhausted retries
## AC-007-07 — Customer phone never sent to Calendly
## AC-008-01 — calcom registered
## AC-008-02 — calendly registered
## AC-008-03 — Missing secret stops startup
## AC-008-04 — example.yml documents both providers and still validates
## AC-008-05 — README documents providers

## Verification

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

### Round 2 (phase 2, attempt 2) — PASS

Head SHA: 86b0928e07a62ce22372bfe49daa9d499e9b0ec3 (fix: bandit B311 → secrets.SystemRandom). Scoped re-check target: Security Scan (previously failing); all checks recorded.

command: gh pr checks 12 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-26T10:51:11Z

Cross-checked: gh api repos/RexiAI/recepcionista-ai/commits/86b0928e07a62ce22372bfe49daa9d499e9b0ec3/check-runs — every run status=completed, no conclusion=failure.

| Check | Workflow | Bucket | Result |
|---|---|---|---|
| Security Scan | CI | pass | PASS (was FAIL in round 1) |
| Unit Tests | CI | pass | PASS |
| Lint & Format | CI | pass | PASS |
| Typecheck | CI | pass | PASS |
| Integration Tests | CI | pass | PASS |
| Contract Tests | CI | pass | PASS |
| security / CodeQL SAST | Security scans | pass | PASS |
| security / Trivy Filesystem Scan | Security scans | pass | PASS |
| Build & Release | CI | skipping | skipped (not run; not a pass) |
| Docker Build & Push | CI | skipping | skipped (not run; not a pass) |

Failing check IDs: none. Phase-2 budget: 2 of 3 rounds used; loop resolved at round 2.

## Quality gates

# Report — spec 004-calendar-providers

Mode: full. Branch: spec/004-calendar-providers. Tier: mvp.

## Verifier verdict (carried forward)

PASS, attempt 1, phase 1 (`25-verification.md`). Failing gates: none.

## Mutation score

skipped — mvp tier (mutation testing is a production-tier gate; docs/TESTING.md §Mutation Testing).

command: (not run — mvp tier)
exit: n/a
at: 2026-11-26T10:46:06Z

## Equivalent mutants

none (no mutation run).

## Complexity summary (carried from Refactorer / Verifier)

Cyclomatic ≤6 gate: `uv run ruff check --select C901 --config 'lint.mccabe.max-complexity=6' app tests` exit 0, all passed.
Design-principles: 0 FAIL, 31 WARN (mvp), mostly duplicated import/guard blocks in app/adapters/calendar/calcom.py, http_client.py, app/domain/call_log.py. Flagged to reviewers; not blocking.

## Final test status

Reuse check: `test-run-reuse.sh --check` -> `RERUN hash-missing` (exit 1; Verifier's hash was unavailable). Suite re-run by Mutation Runner. No mutation-kill tests were added.

command: uv run pytest -q
exit: 0
at: 2026-11-26T10:46:11Z
Test-run hash: unavailable (Verifier recorded the `.standards` submodule hash error; pointer bump is intentional). 374 tests passed in the Verifier's run; this run exit 0.

## Remediation record

none (no BLOCK; Verifier attempt 1; SPEC_LOOP_COUNT=0, phase 1 retries 0, phase 2 retries 0).

## Notes for PR body

tests/acceptance/test_s003_ac_001_tenant_schema.py: AC-001-12 changed from "calcom rejected" to "booksy rejected" (human decision, 10-tasks.md); scenario ID preserved.

PR: https://github.com/RexiAI/recepcionista-ai/pull/12 (draft); commits on branch for this spec: 9 (1 chore + 8 task)

## 40-deploy.md

# Deploy verification — 004-calendar-providers

Repo classification: non-frontend (Python/FastAPI; no vercel.json, no frontend framework in package.json, no .vercel link)
PR: https://github.com/RexiAI/recepcionista-ai/pull/12
Timestamp: 2026-11-26T10:51:36Z
Phase-3 attempt: 0 (not run)
Deploy URL: n/a
Build: n/a | Health: n/a | E2E: n/a

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

## 45-decisions.md

Condition: Pipeline mode for /home/dbueno/projects/recepcionista-ai/specs/004-calendar-providers
Options: lite, full
Chosen: full
Why: classifier: 12 named path(s) include 'config/tenants/example.yml', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-26T10:35:49Z

