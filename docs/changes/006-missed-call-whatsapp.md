# 006-missed-call-whatsapp

> Spec pipeline archive. Original source: `specs/006-missed-call-whatsapp/` (deleted by this script).
> Archived: 2026-11-26

## Original ask

# 006 — Missed call → WhatsApp follow-up (contact_mode: whatsapp_followup)

## Why
Cheaper plan than AI voice: when a customer calls the business and nobody answers,
we send them a WhatsApp with available slots so they can book themselves.

## What
- Trigger: inbound call to the tenant number not answered (telephony missed-call/no-answer event).
- Only for tenants with `contact_mode: whatsapp_followup`. AI voice tenants never get this.
- Send WhatsApp via Meta WhatsApp Cloud API using an approved **template** (business-initiated,
  outside 24h window), with a button "Ver citas" / "Reservar".
- Customer taps ⇒ we send an interactive **list** of slots (staff + time + date in tenant's
  display format, max `max_options`, ≤10).
- Customer picks a slot ⇒ confirmation message with **Sí / No** buttons
  (see `specs/assets/whatsapp-confirm-buttons.png`: summary — when, where, staff, price — then "¿Contamos contigo?").
- Sí ⇒ booking created automatically in the tenant's calendar provider; confirmation sent.
  No ⇒ re-offer slots. Slot taken meanwhile ⇒ apologise and re-offer.
- Idempotent: same missed call never sends two follow-ups; same button tap never books twice.
- Owner notified of each booking.

## Decisions (human, 2026-11-25 "todo ok")
- Missed-call source: Twilio. Business forwards its line to our Twilio number (`telephony.phone_number`, spec 003),
  which dials the owner's phone; `DialCallStatus` no-answer/busy/failed ⇒ follow-up. Tenant resolved by called Twilio number.
- Over `plan.whatsapp_followups_per_month` ⇒ do NOT send; log it and notify the owner (once per month).
- (round 2, "ok") Optional price per staff/service in YAML, shown only when set; optional `business.address`
  ("Dónde"), fallback `display_name`; all customer messages ES/EN by tenant locale (es* ⇒ ES, else EN).
- (2026-11-26) Human authorized rewriting spec-003 test AC-001-13 (meta_cloud rejected → accepted with access_token_env,
  app_secret_env and follow-up template), scenario ID kept, recorded in PR body (docs/TESTING.md §Tests That Encode a Defect).
- (2026-11-26) All new webhook routes live under `/v1` like the existing voice webhook: `/v1/webhooks/twilio/...`, `/v1/webhooks/meta/...`.

## Tasks

# 006 — Missed call → WhatsApp follow-up: tasks

Source: `00-informal.md` incl. "## Decisions (human, 2026-11-25)"; spec 003 (schema, `MessagingGateway`,
factories, `TenantRegistry`, `plan`, round 6 `telephony.phone_number`); spec 010 decision "010 overrides 006
only for exhausted-minutes case"; `specs/assets/whatsapp-confirm-buttons.png`.
Stack: Python / FastAPI. Expected failures are `Ok | Err` Results, never exceptions.
"Owner notification" = the existing `notify_owner`/`SmsGateway` path to the tenant's `owner_phone`.
"Month" = calendar month in the tenant's `timezone`.

## Task 1 — Schema: `meta_cloud` WhatsApp provider + telephony routing
Scenarios: `20-acceptance/AC-001-schema-meta-cloud.md`
- `whatsapp.provider` enum gains `meta_cloud` (keeps `in_memory`).
- `meta_cloud` requires `whatsapp.access_token_env` and `whatsapp.app_secret_env` (env-var names, spec 003 `*_env` rule)
  and `whatsapp.templates.missed_call_followup` (non-empty template name); missing ⇒ `TenantConfigError` naming the key.
- `contact_mode: whatsapp_followup` requires `telephony.phone_number` (E.164); missing ⇒ error on `telephony.phone_number`.
- Global env settings (not per tenant): `RECEPTIONIST_TWILIO_AUTH_TOKEN`, `RECEPTIONIST_META_VERIFY_TOKEN`,
  `RECEPTIONIST_PUBLIC_BASE_URL`. Unset ⇒ the corresponding webhook answers 503 (fail closed), never open.
- Optional `staff[].price_minor_units` (integer ≥ 0, smallest currency unit); optional `business.address` (non-empty string);
  optional `business.currency` (ISO 4217, e.g. `EUR`). Any `price_minor_units` set without `business.currency` ⇒ error on
  `business.currency`. Negative price ⇒ error on that key.
- Authorized (human, 2026-11-26): spec-003 test AC-001-13 (`meta_cloud` rejected) is rewritten to assert `meta_cloud` is
  accepted with `access_token_env`, `app_secret_env` and `templates.missed_call_followup`; scenario ID `AC-001-13` kept verbatim;
  the PR body records the changed assertion and why (docs/TESTING.md §Tests That Encode a Defect).
- `MessagingProviderFactory` registers `meta_cloud`; `config/tenants/example.yml` documents the new keys.

## Task 1b — Customer message language
Scenarios: `20-acceptance/AC-008-message-language.md`
- Every customer-facing message (template language code, button labels, list texts, apologies, confirmation) is chosen by tenant
  `locale`: primary subtag `es` ⇒ Spanish, anything else ⇒ English. One catalogue per language; no inline literals in handlers.
- Spanish: "Ver citas", "Sí", "No", "¿Contamos contigo?". English: "See slots", "Yes", "No", "Can we count on you?".
- Template language code sent to Meta = tenant `locale` with `-` replaced by `_` (e.g. `es_ES`).

## Task 2 — Meta Cloud API messaging adapter
Scenarios: `20-acceptance/AC-002-meta-cloud-adapter.md`
- `MetaCloudMessagingGateway` implements spec 003 `MessagingGateway` via `POST https://graph.facebook.com/<version>/<phone_number_id>/messages`
  with `Authorization: Bearer <token from access_token_env>`; Graph API version is one module constant.
- `send_template` ⇒ `type: template` (language from tenant `locale`); `send_buttons` ⇒ `type: interactive`, `interactive.type: button`;
  `send_list` ⇒ `interactive.type: list`; `send_text` ⇒ `type: text`. Shared port validation (≤3 buttons, ≤10 rows) runs first.
- HTTP timeout set; retry with exponential backoff on 5xx/timeout only, max 3 attempts; 4xx not retried.
- Non-2xx / timeout ⇒ `Err(MessagingError)` with a code (`UPSTREAM_REJECTED`, `UPSTREAM_UNAVAILABLE`); the upstream body is logged
  server-side and never placed in the error message returned to callers. Token never logged.
- Tests use stubbed HTTP only.

## Task 3 — Twilio inbound call + dial-status webhooks
Scenarios: `20-acceptance/AC-003-twilio-webhooks.md`
- `POST /v1/webhooks/twilio/voice` and `POST /v1/webhooks/twilio/dial-status`.
- `X-Twilio-Signature` (HMAC-SHA1 over public URL + sorted form params, auth token) verified in constant time **before** any processing;
  missing/invalid ⇒ 403; auth token unset ⇒ 503.
- Tenant resolved by form `To` against `telephony.phone_number` (`TenantRegistry.by_telephony_number`); no match ⇒ 404 `UNKNOWN_TENANT`.
- `/voice` returns TwiML `<Dial action="<base>/v1/webhooks/twilio/dial-status">` + tenant `owner_phone`.
- `/dial-status`: `DialCallStatus` ∈ {`no-answer`,`busy`,`failed`} ⇒ invoke follow-up (Task 4) with `CallSid`, caller `From`;
  `completed`/`canceled`/other ⇒ no follow-up. Always returns TwiML `<Response><Hangup/></Response>` 200 after valid signature.

## Task 4 — Missed-call follow-up service (eligibility, idempotency, quota)
Scenarios: `20-acceptance/AC-004-followup-service.md`
- `MissedCallFollowUpService.handle(tenant, call_id, caller, reason)`; `reason` ∈ {`missed_call`, `voice_minutes_exhausted`}.
- Eligible: `contact_mode: whatsapp_followup` (any reason), or `ai_voice` only with reason `voice_minutes_exhausted` (spec 010 caller).
  `ai_voice` + `missed_call` ⇒ no send.
- Caller not E.164 (anonymous/withheld) ⇒ no send, logged.
- Idempotent by `(tenant_id, call_id)`, persisted: a second `handle` for the same call sends nothing.
- Quota: successful follow-ups this month ≥ `plan.whatsapp_followups_per_month` ⇒ no send, log record, and owner notified
  of the exhaustion at most once per tenant per month.
- Otherwise `send_template(caller, templates.missed_call_followup, …)` with a quick-reply button "Ver citas".
  Only `Ok` sends count toward the quota.

## Task 5 — Meta webhook (verification, signature, routing)
Scenarios: `20-acceptance/AC-005-meta-webhook.md`
- `GET /v1/webhooks/meta`: `hub.mode=subscribe` and `hub.verify_token` equal to the env value ⇒ 200 body `hub.challenge`; else 403; env unset ⇒ 503.
- `POST /v1/webhooks/meta`: `X-Hub-Signature-256` (`sha256=` HMAC of raw body, tenant `app_secret`) verified in constant time
  before handling; tenant resolved by `metadata.phone_number_id`. Unknown tenant ⇒ 200 + log (no processing). Bad signature ⇒ 403.
- Button/list replies are dispatched to Task 6/7 handlers by reply id prefix; other message types are ignored here (spec 007).
- Idempotent by inbound message id (`wamid`): a redelivered message is not processed twice.

## Task 6 — Slot offer (interactive list)
Scenarios: `20-acceptance/AC-006-slot-offer.md`
- Tap on "Ver citas" ⇒ calendar port lists available slots for all tenant `staff` within `booking_horizon_days`.
- Sorted ascending by start; first `min(slots.max_options, 10)` sent via `send_list`; each row shows staff name and start
  rendered with `slots.display_format` in tenant `timezone`; row id is an opaque token mapping to (staff, start).
- Zero slots ⇒ `send_text` apology that no slots are available; no list.
- Calendar `Err` ⇒ generic apology text; upstream detail never sent to the customer.

## Task 7 — Confirmation and booking
Scenarios: `20-acceptance/AC-007-confirm-and-book.md`
- Selecting a row ⇒ `send_buttons` with body summarising when (display format), where (`business.address` if set, else
  `display_name`), staff, price (only when that staff member has `price_minor_units`, rendered in full currency precision of
  `business.currency`, never rounded; omitted otherwise), ending with the localized question; buttons localized Yes/No (Task 1b).
- Yes ⇒ calendar `create_booking` (staff, start, customer phone, customer name = WhatsApp profile name, else phone).
  `Ok` ⇒ confirmation text to customer + owner notification of the booking.
- Slot no longer available ⇒ apology text + fresh slot list (Task 6). Other calendar `Err` ⇒ generic apology, no upstream body.
- No ⇒ fresh slot list.
- Same confirmation token confirmed twice ⇒ exactly one booking and one owner notification.
- Unknown/expired token ⇒ fresh slot list.

## Resolved questions
2026-11-26: AC-001-13 rewrite authorized (Task 1); all new webhook routes under `/v1` (Tasks 3, 5).

Round 2 (human, "ok"): price optional per staff, shown only when set (Task 1, 7); `business.address` optional with fallback
`display_name` (Task 1, 7); customer messages ES/EN by locale (Task 1b). Approved defaults: template send `Err` ⇒ call
marked processed, not counted, logged (Task 4); Twilio auth token, Meta verify token, public base URL are global env settings.
Note: currency for price is the new optional `business.currency`, required only when a price is set (inferred; minor-units rule).

## Acceptance scenarios

## AC-001-01 — meta_cloud tenant loads
## AC-001-02 — meta_cloud without app_secret_env
## AC-001-03 — meta_cloud without follow-up template
## AC-001-04 — whatsapp_followup requires telephony number
## AC-001-05 — invalid telephony number
## AC-001-06 — example.yml documents new keys
## AC-001-07 — optional price and address load
## AC-001-08 — price without currency
## AC-001-09 — negative price
## AC-001-10 — no price, no business section
## AC-002-01 — template request shape
## AC-002-02 — list request shape
## AC-002-03 — buttons request shape
## AC-002-04 — limits checked before HTTP
## AC-002-05 — 4xx not retried, body not leaked
## AC-002-06 — 5xx retried up to 3 attempts
## AC-002-07 — recovery after transient 5xx
## AC-002-08 — timeout
## AC-003-01 — inbound call dials owner
## AC-003-02 — no-answer triggers follow-up
## AC-003-03 — busy triggers follow-up
## AC-003-04 — failed triggers follow-up
## AC-003-05 — answered call does nothing
## AC-003-06 — invalid signature rejected first
## AC-003-07 — missing auth token fails closed
## AC-003-08 — unknown called number
## AC-004-01 — whatsapp_followup tenant gets template
## AC-004-02 — ai_voice tenant on plain missed call
## AC-004-03 — ai_voice tenant with exhausted minutes
## AC-004-04 — same call never followed up twice
## AC-004-05 — anonymous caller
## AC-004-06 — last follow-up within quota
## AC-004-07 — quota exhausted
## AC-004-08 — owner notified only once per month
## AC-004-09 — zero quota
## AC-004-10 — month boundary in tenant timezone
## AC-004-11 — failed send not counted
## AC-005-01 — verification challenge
## AC-005-02 — wrong verify token
## AC-005-03 — verify token unset
## AC-005-04 — invalid signature
## AC-005-05 — unknown phone_number_id
## AC-005-06 — duplicate delivery
## AC-005-07 — non-interactive message ignored
## AC-006-01 — list of slots
## AC-006-02 — cap at 10 rows
## AC-006-03 — fewer slots than max
## AC-006-04 — no slots
## AC-006-05 — calendar error
## AC-007-01 — confirmation prompt
## AC-007-02 — Sí books
## AC-007-03 — no profile name
## AC-007-04 — Sí tapped twice
## AC-007-05 — slot taken meanwhile
## AC-007-06 — other calendar error
## AC-007-07 — No re-offers
## AC-007-08 — unknown token
## AC-007-09 — address and price shown
## AC-007-10 — zero-decimal currency
## AC-008-01 — Spanish locale
## AC-008-02 — English locale
## AC-008-03 — non-es, non-en locale falls back to English
## AC-008-04 — apologies localized

## Verification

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

## Post-PR CI check — round 1 (phase 2, attempt 1 of max 3)

PR: https://github.com/RexiAI/recepcionista-ai/pull/13 — head d5f845166ce41a782be2011d863d211fc7921850
Env: SPEC_LOOP_COUNT=1 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0

command: gh pr checks 13 --repo RexiAI/recepcionista-ai --watch --interval 20 ; gh pr checks 13 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-26T11:39:36Z

Run 45812353329 (CI): event pull_request, headSha d5f845166ce41a782be2011d863d211fc7921850, conclusion success.

| Check | Workflow | bucket | Result |
|---|---|---|---|
| Unit Tests | CI | pass | PASS |
| Integration Tests | CI | pass | PASS |
| Contract Tests | CI | pass | PASS |
| Lint & Format | CI | pass | PASS |
| Typecheck | CI | pass | PASS |
| Security Scan (bandit) | CI | pass | PASS |
| security / CodeQL SAST | Security scans | pass | PASS |
| security / Trivy Filesystem Scan | Security scans | pass | PASS |
| Build & Release | CI | skipping | SKIPPED — not run; job is gated `if: github.event_name == 'push' && ref == default branch` (ci-python.yml:176), so it skips on every PR |
| Docker Build & Push | CI | skipping | SKIPPED — not run; same push-to-main gate (ci-python.yml:202) |

Pending: 0. Failing: 0. Failing check IDs: none. Log excerpt: n/a (no failure).
Round 1 verdict: PASS (8/8 PR-applicable checks pass; 2 skipped by design and never counted as passing).

### Route confirmation (Twilio)

command: uv run python -c "from app.main import create_app as c; print(c().openapi()['paths'].keys())"
exit: 0
at: 2026-11-26T11:41:00Z

dict_keys(['/', '/health', '/v1/calls/{call_id}/outcome', '/v1/webhooks/voice/{vendor}/end-of-call', '/v1/reports/cost', '/v1/webhooks/twilio/voice', '/v1/webhooks/twilio/dial-status', '/v1/webhooks/meta'])

Source: app/api/routers/twilio_webhooks.py:20 `PREFIX = "/v1/webhooks/twilio"`, :26 `APIRouter(prefix=PREFIX)`, :57 `@router.post("/voice")`, :67 `@router.post("/dial-status")`; app/main.py:49 `include_router(twilio_webhooks.router)` with no extra prefix. The tests hit the same paths (tests/acceptance/test_s006_ac_003_twilio.py:11-12). Confirmed: POST /v1/webhooks/twilio/voice and POST /v1/webhooks/twilio/dial-status.

## Quality gates

# Report — spec 006 missed-call WhatsApp

Stage 5a (Mutation Runner). Branch: spec/006-missed-call-whatsapp. Mode: full. Tier: mvp.

## Verifier verdict (carried forward)

PASS, attempt 1, phase 1 (`25-verification.md`). Failing gate IDs: none.

## Mutation score

skipped — mvp tier (mutation testing is a production-tier gate; docs/spec-pipeline/mutation-runner.md, coder.md §Conformance tiers). No mutation run, no survivors, no new tests added.

## Equivalent mutants

none (no mutation run).

## Complexity summary (carried from Refactorer / Verifier re-check)

- ruff C901 max-complexity 6: exit 0, "All checks passed!"
- check-code-principles.sh: 0 FAIL, 53 WARN (flagged to Architect). Heuristic CC WARNs on meta_inbound._reply_id (10), _profile_name (7), whatsapp_booking._price_line (7) are approximate; real linter passes. DRY WARNs: meta_webhooks.py:52 JSON-parse block, whatsapp_booking.py:74 choice-lookup block (review hints).
- 5 Hypothesis properties in tests/property/test_whatsapp_properties.py.

## Final test status

command: uv run pytest
exit: 0
at: 2026-11-26T11:35:35Z
Test-run hash: 3320e7d552d79908019a569156b9a358d306ab8dd61afcc3adfa573294378d7c
reused-from: 25-verification.md §Evidence: full test suite (test-run hash 3320e7d552d79908019a569156b9a358d306ab8dd61afcc3adfa573294378d7c)

470 passed, 1 warning. Reuse check: `scripts/test-run-reuse.sh --check specs/006-missed-call-whatsapp/25-verification.md` → exit 0, `REUSE 3320e7d5…78d7c` (tree unchanged; no tests written by this stage).

## Remediation record

none. No BLOCK occurred. `25-verification.md` shows attempt 1 PASS (SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0).

## Out-of-scope findings — proposed follow-up spec (not fixed here)

From the Verifier's security notes:
1. Meta webhook: add a body-size cap before JSON parse (`meta_webhooks.receive` parses before the per-tenant signature check; docs/SECURITY.md §Internal and Machine-Facing Endpoints).
2. Multi-entry payload: a later entry with a bad signature raises 403 after earlier entries were already processed (partial processing); validate all entries before processing any.
3. Sanitize the logged unknown `phone_number_id` (log-injection hygiene).

## PR Opener reminder

Spec-003 test AC-001-13 was legitimately changed (human-authorized, Task 1); the PR/commit body must record which assertion changed and why (TESTING.md §Tests That Encode a Defect step 6).

PR: https://github.com/RexiAI/recepcionista-ai/pull/13 (draft); commits on branch: 9 (8 task commits + this record commit)

## 40-deploy.md

# 40-deploy

Repo classification: non-frontend (Python/FastAPI backend; no vercel.json, no frontend framework in package.json, no .vercel link)

## Classification check
command: ls vercel.json .vercel; grep frontend frameworks in package.json
exit: 2 (none found)
at: 2026-11-26T11:40:17Z

Deploy URL: n/a
Build: skip
Health check: skip
E2E: skip
Phase-3 attempts: 0

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

## 45-decisions.md

Condition: Pipeline mode for /home/dbueno/projects/recepcionista-ai/specs/006-missed-call-whatsapp
Options: lite, full
Chosen: full
Why: classifier: 11 named path(s) include 'config/tenants/example.yml', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-26T10:59:23Z

