# 001-bilingual-demo-receptionist

> Spec pipeline archive. Original source: `specs/001-bilingual-demo-receptionist/` (deleted by this script).
> Archived: 2026-11-24

## Original ask

# 001 — Bilingual demo receptionist (Miami home services)

## Why

We sell a done-for-you English/Spanish AI receptionist to Miami home-service
businesses (plumbing, HVAC, roofing, pest control) at $1,200 setup + $600/month.
Before building a product we need ONE working demo phone number our sales
partner can hand to prospects: "call this number, in English or Spanish, and
watch the booking land." We also need the real cost per minute, because the
monthly minute allowance is priced from it.

This is a demo, not the product. No multi-tenant, no dashboards, no billing,
no Housecall Pro / ServiceTitan integration yet.

## Stack (mirrors how competitors' category is built)

Competitors (Rosie, Dialzara, Goodcall, Frontdesk) don't publish their
internals. The common build pattern in this category is: a phone number from a
telephony provider -> a managed voice-agent platform (speech-to-text, LLM,
text-to-speech, barge-in, language detection) -> tool-call webhooks into a
small backend that does the business actions.

- Telephony: Twilio phone number (Miami area code, 305 or 786).
- Voice agent: a managed voice platform (Retell AI or Vapi) configured with
  one bilingual agent that auto-detects English vs Spanish and replies in the
  caller's language. The voice platform is a vendor; we do not build speech.
- Backend: Python + FastAPI (this repo), receiving the voice platform's
  tool-call and end-of-call webhooks.
- Calendar: Google Calendar (one demo calendar).
- Owner notification: SMS via Twilio to one configured owner number.
- Storage: SQLite for call logs (demo scale).

Keep the voice platform behind a small adapter so we can switch Retell <-> Vapi
without touching business logic.

## What the demo must do

The fictional business is "Plomería Rápida Miami / Rapid Plumbing Miami".

1. Every call starts with a disclosure in English and Spanish that the caller
   is speaking with an AI assistant and the call is recorded (Florida requires
   all-party consent for recording).
2. Caller can speak English, Spanish, or switch mid-call; agent answers in the
   language the caller is using.
3. Agent collects: name, callback phone, service address, problem description,
   urgency (emergency now / soon / just a quote), preferred time window,
   preferred language.
4. If urgent (active leak, flooding, no water, gas smell, no AC in heat), agent
   marks it EMERGENCY. Gas smell: tell caller to leave the house and call 911 /
   the gas company first.
5. Agent offers real free slots from the Google Calendar and books one. The
   booked event contains all collected details.
6. If the booking fails for any reason, the call must not just fail: the
   caller is told someone will call back, and the owner still gets the SMS.
7. After every call, the owner gets one SMS summary (language, name, phone,
   address, problem, urgency, booked time or "NOT BOOKED - call back").
8. Every call is logged with duration, language(s) detected, outcome, and the
   vendor-reported cost, so we can compute cost per minute.
9. A simple endpoint or CLI command reports: number of calls, total minutes,
   total cost, average cost per minute, booking success rate.
10. Webhooks from the voice platform must be authenticated (shared secret /
    signature); unauthenticated requests are rejected and an unconfigured
    secret refuses everything.

## Not in scope

- Real clients, multi-tenant, admin UI, billing, onboarding flows.
- Field-service tool integrations (Housecall Pro, ServiceTitan, Jobber).
- Outbound calling of any kind (TCPA risk; we only answer inbound).
- Mexico / pesos.

## How I'll know it works

- I call the number in English and get a booking on the calendar plus an SMS.
- My partner calls in Spanish, switches to English mid-call, and gets the same.
- An "emergency" call is flagged as EMERGENCY in both the event and the SMS.
- With the calendar credentials broken, the caller still hears a callback
  promise and the owner still gets an SMS marked NOT BOOKED.
- The cost report shows a real cost per minute after 10 test calls.

## Tasks

# 001 — Bilingual demo receptionist: tasks

Informal spec: `00-informal.md`. Stack: Python 3.10+, FastAPI, SQLModel/SQLite,
`mvp` conformance tier. Every external vendor (Twilio telephony/SMS, Retell/Vapi
voice platform, Google Calendar) sits behind an adapter protocol and is faked in
tests — no test touches the real network. Business logic never imports a vendor
SDK type.

## Tasks

### 1. Domain value objects and enums

`Language` and `Urgency` enums and the `CallerDetails` value object holding
name, callback phone, service address, problem description, urgency, preferred
time window, and preferred language.

- `Language` is a closed enum (`EN`, `ES`); parsing any other string fails.
- `Urgency` is a closed enum (`EMERGENCY_NOW`, `SOON`, `QUOTE`); parsing any
  other string fails.
- `CallerDetails` requires every field to be a non-empty string, except the
  preferred time window which may be empty; constructing with a missing/empty
  required field raises a domain validation error naming the field.
- No behavior beyond construction/validation lives here.

### 2. Bilingual disclosure text

A function/constant returning the fixed call-opening disclosure.

- The text contains an English sentence and a Spanish sentence.
- The text states the caller is speaking with an AI assistant and that the call
  is recorded (all-party consent).

### 3. Webhook authentication

A dependency that authenticates every voice-platform webhook with a shared
secret (HMAC signature).

- The signature is computed over the raw request body using the configured
  secret.
- Signature comparison is constant-time.
- Valid signature → request proceeds; missing or invalid signature → HTTP 401.
- Secret unconfigured → HTTP 503 and nothing proceeds (fail closed, never open).

### 4. Voice platform adapter protocol and normalized events

A `VoicePlatform` protocol (the port) plus a vendor-neutral `EndOfCallEvent`.

- The protocol exposes normalization of the two vendor payloads (Retell, Vapi)
  into the same internal `EndOfCallEvent` (call id, duration seconds, cost in
  minor units, detected languages, outcome).
- Business logic (end-of-call handler, orchestration) depends on the protocol,
  never on a vendor-specific type.
- A vendor adapter that cannot parse its payload returns a typed parse error,
  never a silently-defaulted event.

### 5. Calendar adapter protocol

A `CalendarGateway` protocol (the port) over Google Calendar.

- `list_free_slots(start, end)` returns the free slots in the range, sorted by
  start.
- `book(slot, details)` returns the created event id on success.
- Expected failures (slot taken, calendar unavailable) are typed
  `CalendarError` values, not exceptions.

### 6. SMS adapter protocol

An `SmsGateway` protocol (the port) over Twilio.

- `send(to, body)` returns success for a delivered message.
- Delivery failure is a typed `SmsError`, not an exception.

### 7. Urgency classification

A pure function classifying a call as emergency.

- Problem descriptions matching any of "active leak", "flooding", "no water",
  "no AC" in heat, or "gas smell" classify EMERGENCY.
- "Gas smell" additionally returns a safety instruction (leave the house; call
  911 / the gas company first).
- A caller-declared urgency of `EMERGENCY_NOW` classifies EMERGENCY even without
  a keyword.
- Ordinary descriptions with `SOON`/`QUOTE` urgency classify non-emergency.

### 8. Booking service

Business logic that selects a free slot and books it through the calendar port.

- Only slots reported free by the calendar are offered/bookable.
- The created event carries all collected details (name, phone, address,
  problem, urgency, language) in its content.
- A booking failure from the calendar port surfaces as a typed `NOT_BOOKED`
  result, never a crash.

### 9. Call orchestration service

The per-call flow: classify urgency, book a slot, degrade gracefully, and return
a call outcome.

- Happy path returns a `BOOKED` outcome (event id) with the emergency flag.
- When booking fails, returns a `NOT_BOOKED` outcome and still triggers the
  owner notification.
- The returned outcome carries the safety instruction when classification
  produced one.

### 10. Call log model and repository

SQLModel `CallLog` and a repository over SQLite.

- A log row stores: call id, duration seconds, detected languages, outcome,
  vendor-reported cost (minor units), and timestamp.
- The repository exposes `add` and `list_all` (for the report).

### 11. SMS summary composer

A pure function mapping a call outcome to the owner SMS text.

- The summary contains language, name, phone, address, problem, urgency, and
  either the booked time or the literal `NOT BOOKED - call back`.

### 12. End-of-call handler

The operation run when the voice platform reports a call ended.

- Persists one `CallLog` from the normalized end-of-call event.
- Sends exactly one owner SMS summary via the SMS port.
- A failed SMS send does not lose the persisted log (the log is written even
  when SMS fails).

### 13. Cost report

A service and surface (HTTP endpoint + CLI command) computing demo metrics.

- Computes: number of calls, total minutes, total cost, average cost per minute,
  and booking success rate (booked calls / total calls).
- Average cost per minute = total cost / total minutes; zero calls yields a
  zeroed report, never a division by zero.
- An HTTP endpoint returns the report as JSON; a CLI command prints the same
  numbers.

## Open questions

1. Which voice platform ships first — Retell or Vapi? The protocol supports
   both; only one concrete adapter is needed for the demo. (Assumption: one
   vendor adapter is implemented; the other is a documented stub.)
2. Where does the conversational script live — the full agent prompt, field
   prompts, and where the disclosure is actually *spoken*? The backend provides
   the disclosure *text*, but the voice platform's agent prompt is configured in
   the vendor console, not in this repo. Confirm the disclosure task is the only
   script-owned-by-backend piece.
3. Callback phone format: is non-empty sufficient for the demo, or must it be
   E.164-validated? (Assumption: non-empty only.)
4. Preferred time window: free text or structured (start/end)? Is it matched to
   calendar slots or informational only? (Assumption: informational free text;
   slot selection is by actual free slots.)
5. "Someone will call back" on booking failure: is the owner's manual callback
   from the SMS enough, with no auto-scheduling? (Assumption: yes — no outbound
   calling, TCPA.)
6. Vendor-reported cost: which unit/currency does the vendor report, and does
   the end-of-call webhook carry it for both vendors? (Assumption: integer minor
   units, USD cents, present in the end-of-call payload.)
7. Slot length and booking horizon (how far ahead to list free slots)?
   (Assumption: a fixed configurable slot length and horizon — e.g. 1 hour /
   14 days; exact values deferred to config.)
8. Timezone for "preferred time window" and calendar math — assume
   America/New_York (Miami)? (Assumption: yes, configurable.)

## Resolved at human gate (2026-11-23)

1. Voice vendor: Retell AI ships first as the concrete adapter; Vapi is a stub implementing the same protocol.
2. Conversational script lives in the vendor console; backend provides only the bilingual disclosure text.
3. Callback phone: validate as US E.164; if invalid, keep the raw value and mark it unvalidated (never drop it).
4. Preferred time window: free text; booking service offers the 3 nearest free slots from the calendar.
5. "Call back" = manual owner callback from the SMS. No automated outbound calls.
6. Cost: store vendor-reported cost in USD; null when the vendor does not send it; report excludes nulls from cost-per-minute and counts them separately.
7. Slots: 1 hour, horizon 7 days, both configurable.
8. Timezone: America/New_York, configurable.

## Acceptance scenarios

## AC-001-01 — Construct a valid CallerDetails
## AC-001-02 — Reject a missing required field
## AC-001-03 — Reject an unknown enum value
## AC-001-04 — Disclosure is bilingual
## AC-001-05 — Disclosure states AI + recording consent
## AC-001-06 — Valid signature is accepted
## AC-001-07 — Missing or invalid signature is rejected
## AC-001-08 — Unconfigured secret refuses everything
## AC-001-09 — Vendor payloads normalize to one event
## AC-001-10 — Malformed payload yields a typed parse error
## AC-001-11 — List free slots in range
## AC-001-12 — Book a slot returns the event id
## AC-001-13 — Booking failure is a typed error
## AC-001-14 — Send delivers the message
## AC-001-15 — Delivery failure is a typed error
## AC-001-16 — Emergency keywords classify EMERGENCY
## AC-001-17 — Gas smell yields EMERGENCY plus a safety instruction
## AC-001-18 — Ordinary problem is not an emergency
## AC-001-19 — Declared emergency-now forces EMERGENCY
## AC-001-20 — Only free slots are offered
## AC-001-21 — Booked event carries all collected details
## AC-001-22 — Booking failure degrades to NOT_BOOKED
## AC-001-23 — Happy path books a slot
## AC-001-24 — Booking failure still notifies the owner
## AC-001-25 — Gas emergency surfaces the safety instruction
## AC-001-26 — A call is persisted with its fields
## AC-001-27 — Logs are listed for the report
## AC-001-28 — Summary contains every collected field
## AC-001-29 — Booked summary shows the booked time
## AC-001-30 — Not-booked summary says call back
## AC-001-31 — End of call persists the log and sends one SMS
## AC-001-32 — SMS failure does not lose the log
## AC-001-33 — Report counts calls and total minutes
## AC-001-34 — Report totals cost and average cost per minute
## AC-001-35 — Report computes booking success rate
## AC-001-36 — Report is exposed over HTTP and CLI

## Verification

# 25-verification — 001-bilingual-demo-receptionist

Re-verification attempt 1, phase 1 (first full run). Pipeline mode: full. Autopilot: false.
Tier: mvp. Stack: Python/FastAPI.

## Verdict: PASS (attempt 2, phase 1 — scoped re-verification of `traceability`; attempt 1 verdict was FAIL)

Attempt-1 failing gate IDs (resolved at attempt 2): `traceability`
- traceability: `check-scenario-traceability.sh --json` exited 1 with 36 findings (every AC-001-01..36 "no test references it").
  Root-cause evidence (recorded, not a verdict override): the script's reference scan (lines 204-207) only
  `--include`s `*.bats`, `*_test.go`, `*Test.java`, `*PropertyTest.java`, `*.test.{ts,js}`, `*.spec.{ts,js}` — no `test_*.py`.
  An independent `grep -rhoE "AC-001-[0-9]+" tests --include=*.py | sort -u | wc -l` returns 36, equal to the 36 scenario IDs.
  Classification: **tooling** (gate cannot see Python tests) — not behavior, not structural. Fix target is the
  standards script (.standards/, off-limits to pipeline agents) via a follow-up spec; per script-is-authority the gate's
  exit 1 stands and the verdict is FAIL. Not Coder, not Refactorer.

All other gates: test-suite PASS (163 passed, 0 skipped), complexity PASS, design-principles PASS (0 FAIL, 11 WARN), spot-check PASS.

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 1
at: 2026-11-24T08:39:21Z

{"checks":[1,2],"passes":[]}  (fails: 36 entries)
AC-001-01 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-02 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-03 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-04 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-05 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-06 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-07 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-08 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-09 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-10 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-11 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-12 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-13 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-14 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-15 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-16 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-17 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-18 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-19 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-20 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-21 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-22 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-23 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-24 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-25 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-26 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-27 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-28 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-29 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-30 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-31 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-32 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-33 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-34 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-35 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
AC-001-36 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.
stderr: 

## Evidence: full test suite

command: .venv/bin/pytest -q -rs
exit: 0
at: 2026-11-24T08:39:32Z
Test-run hash: c6889c254f40531b73f96dd99dd5eef36d348265ccd7f46bd8d93676ba3d110b
(pre-run hash identical — tree unchanged during run)

SUMMARY: mode=run exit=0 signal=0 log_lines=9 log=/tmp/pipeline/001-verifier-suite.log
Progress lines 72+72+19 = 163 tests, no s/F/E markers; -rs reported no skips.
full log: §Raw log: full test suite

## Evidence: complexity gate

command: .venv/bin/ruff check app tests  (pyproject: select includes C90, lint.mccabe max-complexity = 6)
exit: 0
at: 2026-11-24T08:39:41Z

All checks passed!

command: .venv/bin/ruff check --select C901 --config 'lint.mccabe.max-complexity=6' app tests
exit: 0
at: 2026-11-24T08:39:41Z

All checks passed!

command: .venv/bin/mypy app
exit: 0
at: 2026-11-24T08:39:41Z

Success: no issues found in 55 source files

## Evidence: design-principles gate

Scope note: SOURCE_DIR is a documented positional argument of the script. All tracked .py sources live under
app/ and tests/ (`git ls-files | grep '\.py$' | grep -vE '^(app|tests)/'` is empty); a repo-root run would add only
.venv/ and .standards/ (third-party / submodule, not this change). Scoped runs therefore cover the whole change.
Note: per ADR 0006 D6, .py findings are WARN-only.

command: .standards/scripts/check-code-principles.sh app --tier mvp --json
exit: 0
at: 2026-11-24T08:39:59Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Possible duplication (2x identical 4-line block, first at app/domain/call_log.py:5): from dataclasses import dataclass /from datetime import datetime /from app.domain.enums import CallOutcome, Language /from __future__ import annotations", "file": "app/domain/call_log.py", "line": "5" }, { "message": "Possible duplication (2x identical 4-line block, first at app/adapters/voice/vapi.py:25): from __future__ import annotations /from collections.abc import Mapping /from datetime import datetime /\"\"\"", "file": "app/adapters/voice/vapi.py", "line": "25" }, { "message": "Possible duplication (2x identical 4-line block, first at app/domain/call_log.py:16): duration_seconds: int /detected_languages: tuple[Language, ...] /outcome: CallOutcome /call_id: str", "file": "app/domain/call_log.py", "line": "16" }, { "message": "Possible duplication (2x identical 4-line block, first at app/adapters/voice/retell.py:30): RawEndOfCall, /build_event, /parse_payload, /from app.adapters.voice.normalize import (", "file": "app/adapters/voice/retell.py", "line": "30" }, { "message": "LSP: 3 isinstance checks in one file (python) — app/services/booking_service.py (suggests broken substitutability or type dispatch)", "file": "app/services/booking_service.py", "line": "" }, { "message": "Naming: more than three parameters () (app/adapters/voice/vapi.py:8)", "file": "app/adapters/voice/vapi.py", "line": "8" }, { "message": "Naming: more than three parameters (__init__) (app/api/errors.py:12)", "file": "app/api/errors.py", "line": "12" }, { "message": "Naming: more than three parameters (__init__) (app/services/end_of_call.py:29)", "file": "app/services/end_of_call.py", "line": "29" }]
}

command: .standards/scripts/check-code-principles.sh tests --tier mvp --json
exit: 0
at: 2026-11-24T08:40:30Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Naming: more than three parameters (datetime) (tests/support/builders.py:27)", "file": "tests/support/builders.py", "line": "27" }, { "message": "Naming: more than three parameters (datetime) (tests/support/builders.py:35)", "file": "tests/support/builders.py", "line": "35" }, { "message": "Naming: more than three parameters (post_signed) (tests/support/rig.py:49)", "file": "tests/support/rig.py", "line": "49" }]
}

WARNs (flagged to Architect, not a stop): 4 DRY import/field-block duplications, 1 LSP isinstance x3 in
app/services/booking_service.py, 6 naming >3-params.

## Evidence: scenario-to-behavior spot check

command: manual read of AC-001-05 (AC-001-disclosure.md) vs tests/acceptance test_ac_001_05_*, and AC-001-23 (AC-001-orchestration.md) vs test_ac_001_23_*
exit: 0
at: 2026-11-24T08:41:00Z

AC-001-05 Then: states AI assistant + call recorded → test asserts "ai assistant"/"asistente" and "recorded"/"grabad|grabando" in call_disclosure(). Matches.
AC-001-23 Then: outcome BOOKED with created event id; emergency flag reflects classification → test asserts status BOOKED,
event_id is not None, is_emergency True for "active leak". Matches; minor weakness: event_id asserted non-None rather than
equal to the fake calendar's created id (review hint, not a false green).

## Finding: no unaccounted behavior

Skim of app/ (routers, services, adapters, domain) found no logic outside 10-tasks.md task scope. Uncommitted working-tree
changes (webhooks.py, errors.py, schemas/calls.py, tests) are Refactorer-stage edits; suite above ran against them.

## Raw log: full test suite

command: .venv/bin/pytest -q -rs
exit: 0
at: 2026-11-24T08:39:32Z

........................................................................ [ 44%]
........................................................................ [ 88%]
...................                                                      [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/dbueno/projects/recepcionista-ai/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

## Evidence: scenario traceability (re-verification attempt 2, phase 1)

Scoped re-verification: only `traceability` re-run; attempt-1 results for test-suite, complexity, design-principles, spot-check stand.
Standards submodule at 536d67a (branch fix/traceability-python-tests, "fix(traceability): scan Python test files for scenario IDs"), user-authorized tooling fix.

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 0
at: 2026-11-24T08:44:32Z

{
  "checks": [1, 2],
  "passes": ["AC-001-01 — traced to a test", "AC-001-02 — traced to a test", "AC-001-03 — traced to a test", "AC-001-04 — traced to a test", "AC-001-05 — traced to a test", "AC-001-06 — traced to a test", "AC-001-07 — traced to a test", "AC-001-08 — traced to a test", "AC-001-09 — traced to a test", "AC-001-10 — traced to a test", "AC-001-11 — traced to a test", "AC-001-12 — traced to a test", "AC-001-13 — traced to a test", "AC-001-14 — traced to a test", "AC-001-15 — traced to a test", "AC-001-16 — traced to a test", "AC-001-17 — traced to a test", "AC-001-18 — traced to a test", "AC-001-19 — traced to a test", "AC-001-20 — traced to a test", "AC-001-21 — traced to a test", "AC-001-22 — traced to a test", "AC-001-23 — traced to a test", "AC-001-24 — traced to a test", "AC-001-25 — traced to a test", "AC-001-26 — traced to a test", "AC-001-27 — traced to a test", "AC-001-28 — traced to a test", "AC-001-29 — traced to a test", "AC-001-30 — traced to a test", "AC-001-31 — traced to a test", "AC-001-32 — traced to a test", "AC-001-33 — traced to a test", "AC-001-34 — traced to a test", "AC-001-35 — traced to a test", "AC-001-36 — traced to a test"],
  "fails": []
}
stderr: 

Attempt 2 result: traceability PASS (36 passes, 0 fails). Overall verdict: PASS. Failing gate IDs: none.
Note for Architect/PR Opener: the .standards submodule pointer must be bumped to 536d67a (or its merged successor) in this repo for CI to reproduce this result.

## Evidence: scenario traceability (evidence refresh, attempt 2, phase 1 — standards SHA 536d67a → ce86d78)

Evidence refresh, not a new attempt; counters unchanged. Standards submodule now at ce86d78 (branch fix/traceability-python-tests, PR RexiAI/my-engineering-standards#126: Python test files matched case-insensitively, other languages exact-case). Supersedes the 536d67a run above.

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 0
at: 2026-11-24T09:14:27Z

{
  "checks": [1, 2],
  "passes": ["AC-001-01 — traced to a test", "AC-001-02 — traced to a test", "AC-001-03 — traced to a test", "AC-001-04 — traced to a test", "AC-001-05 — traced to a test", "AC-001-06 — traced to a test", "AC-001-07 — traced to a test", "AC-001-08 — traced to a test", "AC-001-09 — traced to a test", "AC-001-10 — traced to a test", "AC-001-11 — traced to a test", "AC-001-12 — traced to a test", "AC-001-13 — traced to a test", "AC-001-14 — traced to a test", "AC-001-15 — traced to a test", "AC-001-16 — traced to a test", "AC-001-17 — traced to a test", "AC-001-18 — traced to a test", "AC-001-19 — traced to a test", "AC-001-20 — traced to a test", "AC-001-21 — traced to a test", "AC-001-22 — traced to a test", "AC-001-23 — traced to a test", "AC-001-24 — traced to a test", "AC-001-25 — traced to a test", "AC-001-26 — traced to a test", "AC-001-27 — traced to a test", "AC-001-28 — traced to a test", "AC-001-29 — traced to a test", "AC-001-30 — traced to a test", "AC-001-31 — traced to a test", "AC-001-32 — traced to a test", "AC-001-33 — traced to a test", "AC-001-34 — traced to a test", "AC-001-35 — traced to a test", "AC-001-36 — traced to a test"],
  "fails": []
}
stderr: 

Refresh result: traceability PASS. Verdict unchanged: PASS. Submodule pointer bump required to ce86d78 (or merged successor).

## Post-PR CI check

### Round 1 (phase 2, round index 1; SPEC_PHASE2_RETRIES=0 → this is attempt 1 of max 3)

PR: https://github.com/RexiAI/recepcionista-ai/pull/6 — head 8fb3a99be66d357704403a6c9a03957bb29e2954 (spec/001-bilingual-demo-receptionist)

## Evidence: post-PR CI check round 1

command: gh pr checks 6 --watch --interval 30; gh pr checks 6 --json name,state,bucket,workflow,link
exit: 1
at: 2026-11-24T09:18:46Z

| Check | Workflow | bucket | Result |
|---|---|---|---|
| Unit Tests | CI | pass | PASS |
| Lint & Format | CI | pass | PASS |
| Typecheck | CI | pass | PASS |
| Security Scan (bandit) | CI | pass | PASS |
| Contract Tests | CI | pass | PASS |
| Integration Tests | CI | pass | PASS |
| Build & Release | CI | skipping | SKIPPED (main-push only) |
| Docker Build & Push | CI | skipping | SKIPPED (main-push only) |
| security / CodeQL SAST | Security scans | fail | FAIL |
| security / Trivy Filesystem Scan | Security scans | fail | FAIL |

Failing check IDs (gh api repos/RexiAI/recepcionista-ai/commits/8fb3a99…/check-runs, conclusion == "failure"):
- 138339003834 security / CodeQL SAST
- 138339003260 security / Trivy Filesystem Scan

Run: 45363445611 (`gh run view 45363445611 --log-failed`)

Last log excerpt — CodeQL SAST (failed step: github/codeql-action/analyze@v3):
```
languages: javascript-typescript
ERROR: CodeQL could not process any code written in JavaScript/TypeScript. ... no-source-code-seen-during-build
##[error]Encountered a fatal error while running "codeql database finalize ..." Exit code was 32
CodeQL job status was configuration error.
```
Last log excerpt — Trivy (failed step: github/codeql-action/upload-sarif@v3):
```
##[error]Resource not accessible by integration - https://docs.github.com/rest/actions/workflow-runs#get-a-workflow-run
```

Diagnosis / classification:
- CodeQL SAST — **tooling/infra (not code-fixable)**. Workflow configured for `javascript-typescript`; repo tracked sources are 101 `.py`, 0 `.js/.ts`. Language config mismatch in the security-scans caller/bootstrap (`--with-security`), not application behavior or structure. Fix target: CodeQL language input → `python`.
- Trivy Filesystem Scan — **tooling/infra (not code-fixable)**. Scan ran; SARIF upload refused with "Resource not accessible by integration": token lacks required permission (`security-events: write` / `actions: read`) or code scanning unavailable for this repo. Fix target: caller workflow `permissions:` / repo code-scanning settings.
- No behavior (Coder) or structure (Refactorer) failures: all test, lint, typecheck, bandit, contract, integration checks PASS.

Round 1 verdict: **FAIL** (2 checks, both tooling/infra). Route to tooling/workflow config, not Coder/Refactorer.

### Round 2 (phase 2, round index 2; SPEC_PHASE2_RETRIES=1 → attempt 2 of max 3) — scoped re-check

PR: https://github.com/RexiAI/recepcionista-ai/pull/6 — head 64d8d62c4409c9b0b0c3bffeb773557d14c3e191 (rebased onto main 493b3c8; ci-security pinned to standards 6eb2287: codeql-languages: python, actions: read, sarif-upload: false)

## Evidence: post-PR CI check round 2

command: gh pr checks 6 --watch --interval 30; gh pr checks 6 --json name,state,bucket,workflow,link; gh api repos/RexiAI/recepcionista-ai/commits/64d8d62c4409c9b0b0c3bffeb773557d14c3e191/check-runs
exit: 0
at: 2026-11-24T14:25:46Z

Previously failing (scoped re-check), run 45413668124:
| Check ID | Check | bucket | Result |
|---|---|---|---|
| 138513938976 | security / CodeQL SAST | pass | PASS |
| 138513939683 | security / Trivy Filesystem Scan | pass | PASS |

Previously green (confirmation), run 45413667343:
| Check ID | Check | bucket | Result |
|---|---|---|---|
| 138513937156 | Unit Tests | pass | PASS |
| 138513936674 | Lint & Format | pass | PASS |
| 138513936945 | Typecheck | pass | PASS |
| 138513936136 | Security Scan | pass | PASS |
| 138514122566 | Contract Tests | pass | PASS |
| 138514304326 | Integration Tests | pass | PASS |
| 138514451043 | Build & Release | skipping | SKIPPED (main-push only) |
| 138514451991 | Docker Build & Push | skipping | SKIPPED (main-push only) |

Failing check IDs: none. Last log excerpt: n/a (no failures).

Round 2 verdict: **PASS** — phase-2 post-PR CI loop green at attempt 2 of max 3.

### Evidence refresh after dependency-refresh push (not a fix round; counters unchanged — phase 2 attempt stays 2 of max 3)

PR: https://github.com/RexiAI/recepcionista-ai/pull/6 — head 0736f467b07a6a6355bf36dcc1af19903654b4a6 (.standards bumped to merged 898a711). Supersedes round 2 evidence for the current head.

## Evidence: post-PR CI check (evidence refresh, head 0736f46)

command: gh pr checks 6 --watch --interval 30; gh pr checks 6 --json name,bucket,link; gh api repos/RexiAI/recepcionista-ai/commits/0736f467b07a6a6355bf36dcc1af19903654b4a6/check-runs
exit: 0
at: 2026-11-24T14:30:31Z

Runs: CI 45414539612; Security scans 45414539998.
| Check ID | Check | bucket | Result |
|---|---|---|---|
| 138517070418 | security / CodeQL SAST | pass | PASS |
| 138517071110 | security / Trivy Filesystem Scan | pass | PASS |
| 138517069911 | Unit Tests | pass | PASS |
| 138517069826 | Lint & Format | pass | PASS |
| 138517069506 | Typecheck | pass | PASS |
| 138517069872 | Security Scan | pass | PASS |
| 138517284805 | Contract Tests | pass | PASS |
| 138517455320 | Integration Tests | pass | PASS |
| 138517622116 | Build & Release | skipping | SKIPPED (main-push only) |
| 138517621562 | Docker Build & Push | skipping | SKIPPED (main-push only) |

Failing check IDs: none. Last log excerpt: n/a (no failures).

Refresh verdict: **PASS** — phase-2 remains green on head 0736f46.

## Quality gates

# 30-report — 001-bilingual-demo-receptionist

Pipeline mode: full. Autopilot: false. Tier: mvp (README.md line 4). Stack: Python/FastAPI.

## Verdict: GREEN

## Verifier verdict (carried forward)
PASS (`25-verification.md`, phase-1 attempt 2).

## Mutation score
skipped — mvp tier (mutation testing is a production-tier gate per docs/spec-pipeline/coder.md §Conformance tiers). No mutation run performed; no survivors; no scope/score to report.

## Equivalent mutants
none (no mutation run).

## Complexity summary (carried from Refactorer / Verifier)
ruff C901 max-complexity 6 over app, tests: exit 0. mypy app: 55 files, no issues.
Design-principles gate: 0 FAIL, 11 WARN (4 DRY import/field-block duplications, 1 LSP isinstance x3 in app/services/booking_service.py, 6 naming >3-params) — flagged to Architect, not blocking.

## Evidence: final test status

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/001-mut-suite.log -- .venv/bin/pytest -q -rs
exit: 0
at: 2026-11-24T08:45:12Z
Test-run hash: 3881da90b9fe2aa3508f810704d9acd278283c5db1b5f03cc6a3aee402782c41
(pre-run and post-run hash identical)

SUMMARY: mode=run exit=0 signal=0 log_lines=9
Reuse check (`test-run-reuse.sh --check 25-verification.md`) returned `RERUN hash-mismatch` (exit 1), so the suite was re-run rather than reused. The Verifier's own run was 163 passed; the .standards submodule pointer moved since (fix 536d67a), which the hash accounts for.
Note: the hash tool printed `fatal: Unable to hash .standards` on stderr (submodule), non-fatal.

## Remediation record
- Phase 1: one BLOCK (gate `traceability`, tooling: standards script did not scan Python tests) — resolved at phase-1 attempt 2 via user-authorized fix in .standards (536d67a, branch fix/traceability-python-tests) and scoped re-verification. Phase 1 budget used 1 of 3 retries... attempts: 2.
- Phase 2: none. Phase 3: none.

## Notes for PR Opener
- Bump `.standards` submodule pointer to 536d67a (or merged successor) so CI reproduces the traceability pass.

PR: https://github.com/RexiAI/recepcionista-ai/pull/6
Commits: 3 (fix remediation, standards bump, spec docs) + this record commit

Round 2 (phase 2): rebased onto origin/main 493b3c8, re-pinned ci-security to 6eb2287; standards pointer kept at ce86d78.

## 40-deploy.md

# Deploy verification (stage 5c)

Repo classification: non-frontend (Python/FastAPI backend)
Deploy URL: n/a
Build status: skip
Health check status: skip
E2E verdict: skip
Phase-3 attempt count: 0
Timestamp: 2026-11-24T14:36:47Z

## Evidence: classification
command: ls vercel.json package.json
exit: 2
at: 2026-11-24T14:36:47Z
ls: cannot access 'vercel.json': No such file or directory
ls: cannot access 'package.json': No such file or directory

No vercel.json, no package.json with a frontend framework, no Vercel Git integration.
No deployment was created; vercel deploy never run.

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

## 45-decisions.md

Condition: Pipeline mode for /home/dbueno/projects/recepcionista-ai/specs/001-bilingual-demo-receptionist
Options: lite, full
Chosen: full
Why: classifier: 36 acceptance scenarios exceed the lite maximum of 5
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-24T08:24:30Z

