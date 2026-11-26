# 007-whatsapp-inbound-booking

> Spec pipeline archive. Original source: `specs/007-whatsapp-inbound-booking/` (deleted by this script).
> Archived: 2026-11-26

## Original ask

# 007 — Inbound WhatsApp: cita / reserva / otro

## What
- Customer writes to the tenant WhatsApp number (any text).
- Bot replies with buttons: **Cita / Reserva** (same flow) and **Otro**.
- Cita/Reserva ⇒ same slot list → Sí/No confirmation → automatic booking as spec 006
  (reuse, do not duplicate; see `specs/assets/whatsapp-confirm-buttons.png`).
- Otro ⇒ bot says the owner will answer, then goes **silent** for that conversation
  (owner reads it in WhatsApp themselves). Bot resumes only after a configurable
  quiet period or when the owner resets it — choose conservative default: silent until
  next conversation after 24h of inactivity.
- Works for both contact modes.
- Webhook signature verification (Meta X-Hub-Signature-256), fail closed.

## Decisions (human, 2026-11-25 "todo ok")
- "Otro" handoff, option C: per-tenant `handoff.transport`: `coexistence_app` (owner keeps answering from the WhatsApp
  Business app via Meta Coexistence, docs/research/whatsapp-coexistence.md) or `web_inbox` (tokenised mobile web inbox
  where the owner reads and replies). If coexistence onboarding fails (Meta errors 3441042/3441045) ⇒ fall back to web_inbox.
- Message echoes from the owner's app must never be processed as customer input. Owner is notified of each "Otro".
- (round 2, "ok") Handoff texts approved: ES «El responsable te responderá en breve.» EN «The owner will reply to you shortly.»
  All specifier assumptions approved (default web_inbox, any coexistence error ⇒ web_inbox, inbox in both modes, non-expiring link).
- (2026-11-26, round 3) Meta webhook signature (human chose option A):
  - One platform-wide Meta App Secret (env, e.g. `RECEPTIONIST_META_APP_SECRET`) — Meta signs `X-Hub-Signature-256`
    with the app's secret and we are one Tech Provider app for all tenants. Signature verified on the raw body
    BEFORE JSON parsing and BEFORE tenant lookup. Unset secret ⇒ 503, nothing processed. Bad/missing/malformed ⇒ 401.
  - Per-tenant `whatsapp.app_secret_env` from spec 006 is removed from the tenant schema (and example.yml);
    `access_token_env` stays per tenant.
  - Human authorized changing merged spec-006 tests AC-005-04 and AC-005-04b (403 → 401) and any spec-006 schema test
    that requires `app_secret_env`; scenario IDs kept, changes recorded in the PR body (docs/TESTING.md §Tests That Encode a Defect).
  - Coder's proposed approaches for Tasks 2–8 approved: outcome return from booking/offer services; coexistence as a pure
    error-code→transport function; message log storing customer text for the web inbox (personal data — retention must be bounded
    and documented).
- (2026-11-26, round 4) Human confirmed: fixture-only change in spec-003 test AC-001-13 is authorized (assertion unchanged);
  message-log retention default 90 days (configurable 1–365) is the human's decision; owner reply after 24h window → show
  translated Meta error in inbox (approved earlier).
- (2026-11-26, round 5) Human authorized changing merged spec-006 test AC-005-07 (`test_ac_005_07_plain_text_ignored`):
  idle conversation + plain text ⇒ 200 and exactly one buttons message (Cita/Reserva/Otro menu), no calendar activity.
  Name and ID kept; recorded in PR body. AC-008-03 interpretation approved: inbox 503 when no tenant has
  `handoff.inbox_token_sha256`, 404 for wrong/missing token otherwise.

## Tasks

# 007 — Inbound WhatsApp: cita / reserva / otro — Tasks

Sources: `00-informal.md` (incl. Decisions 2026-11-25), spec 003 (`TenantConfig`, factories,
WhatsApp port), spec 004 (calendar providers), spec 006 (slot list → Sí/No → booking flow,
`meta_cloud` provider, owner notification), `docs/research/whatsapp-coexistence.md`,
`specs/assets/whatsapp-confirm-buttons.png`.

Scope note: "both contact modes" = `contact_mode` ∈ {`ai_voice`, `whatsapp_followup`} (spec 003).
Inbound WhatsApp handling is identical for both; no branch on `contact_mode` exists in this feature.

## Task 1 — Webhook signature verification (global Meta App Secret, fail closed)
- One platform-wide Meta App Secret read from env `RECEPTIONIST_META_APP_SECRET` (round 3, option A).
  No per-tenant secret is consulted.
- `X-Hub-Signature-256` must equal `sha256=` + lowercase hex HMAC-SHA256 of the **raw request
  body bytes** keyed with that secret; comparison via `hmac.compare_digest`.
- Order in `POST /v1/webhooks/meta`: (1) secret present? (2) signature valid? (3) JSON parse
  (4) tenant lookup by `phone_number_id`. Steps 3–4 never run when 1 or 2 fails.
- Env var unset or empty ⇒ HTTP 503, nothing processed.
- Missing, malformed (not `sha256=<64 hex>`), or mismatched header ⇒ HTTP 401, nothing processed.
- Valid signature ⇒ HTTP 200 and payload dispatched.
- `GET` verification challenge (spec 006 AC-005-01..03) is unchanged.

## Task 2 — Inbound message classification (customer vs. echo vs. ignored)
- Runs only after Task 1 has accepted the request.
- Tenant resolved by `metadata.phone_number_id` = `whatsapp.phone_number_id` (spec 003);
  unknown id ⇒ 200, logged, nothing sent.
- `smb_message_echoes` entries (owner messages sent from the Business app) are never treated as
  customer input: no bot reply, no state transition except Task 6's owner-activity rule.
- Status updates (`statuses`) produce no reply.
- A duplicate inbound message id (same `messages[].id` already processed) produces no second reply.

## Task 3 — Menu: Cita / Reserva / Otro
- A customer text message in a conversation in state `idle` ⇒ bot sends one interactive
  reply-button message with exactly three buttons: `Cita`, `Reserva`, `Otro`
  (labels localised from tenant `locale`: ES `Cita`/`Reserva`/`Otro`, EN `Appointment`/`Booking`/`Other`).
- Conversation state becomes `awaiting_choice`.
- Free text (not a button reply) while `awaiting_choice` ⇒ the menu is re-sent; state unchanged.

## Task 4 — Cita/Reserva reuses spec 006 booking flow
- Approved approach (round 3): the spec 006 booking/offer services return an explicit outcome
  value (`booked` | `declined` | `no_slots` | `in_progress`, or equivalent typed union) instead of
  only sending; the 007 conversation layer reads that outcome to move state. Spec 006 behaviour
  and its tests are otherwise unchanged.
- Button `Cita` or `Reserva` ⇒ invokes the spec 006 booking-flow entry point (slot list →
  Sí/No → automatic booking via tenant calendar, spec 004). Both buttons call the same entry
  point with identical arguments; no slot/confirmation/booking logic is defined in spec 007 code.
- After the 006 flow ends (booked, declined, or no slots) conversation state returns to `idle`.

## Task 5 — Otro ⇒ handoff and silence
- Button `Otro` ⇒ bot sends one localised message stating the owner will answer
  (ES "El responsable te responderá en breve." / EN "The owner will reply to you shortly.").
- Owner is notified once per `Otro` via the owner-notification port used by spec 006, with the
  customer number and the handoff transport.
- Conversation state becomes `handed_off` with `handed_off_at` timestamp.
- While `handed_off`, inbound customer messages produce no bot message of any kind.

## Task 6 — Resume after quiet period or owner reset
- Per-tenant `handoff.quiet_hours` (int, default 24, must be ≥ 1; else config validation error).
- `last_activity_at` = latest of: customer inbound message, owner echo (Task 2), owner web-inbox reply (Task 8).
- A customer message arriving while `handed_off` when `now - last_activity_at ≥ quiet_hours`
  ⇒ state reset to `idle` and handled as Task 3 (menu sent). If `< quiet_hours` ⇒ silent and
  `last_activity_at` updated.
- Owner reset (web-inbox "Reactivar bot / Resume bot" action) ⇒ state `idle` immediately; no
  message sent until the next customer message.

## Task 7 — Handoff transport config and coexistence fallback
- Approved approach (round 3): effective transport is a pure function
  `(configured_transport, onboarding_result) → transport` with no I/O; recording the error is
  done by the caller.
- Per-tenant `handoff.transport` ∈ {`coexistence_app`, `web_inbox`}; other value ⇒ validation
  error. Default when `handoff` omitted: `web_inbox`.
- Coexistence onboarding result with Meta error code `3441042` or `3441045` ⇒ the tenant's
  effective transport is `web_inbox`; the error code and timestamp are recorded.
- Any other onboarding error ⇒ effective transport `web_inbox`, error recorded (fail safe).
- Effective transport is what Task 5's notification reports.

## Task 8 — Web inbox (tokenised, mobile-first, ES/EN)
- Approved approach (round 3): a message log stores customer inbound text, owner echoes and
  owner inbox replies per conversation (tenant id, customer number, direction, text, timestamp,
  Meta message id); the inbox reads only from it. Retention: Task 10.
- Access via URL carrying an opaque per-tenant token (≥ 128 bits random); stored only as its
  SHA-256 hex in per-tenant `handoff.inbox_token_sha256`; compared in constant time.
  Interpretation (round 5): no tenant has `handoff.inbox_token_sha256` ⇒ 503; otherwise a
  missing or wrong token ⇒ 404 with no tenant data.
- Lists the tenant's `handed_off` conversations (newest activity first) and the messages of a
  selected conversation; only that tenant's data.
- Owner can send a text reply; it is sent through the WhatsApp port to that customer and
  updates `last_activity_at`. Empty reply ⇒ rejected, nothing sent.
- Owner can trigger reset (Task 6).
- UI: viewport meta `width=device-width`; every interactive element (links, buttons, inputs)
  has min 44×44 CSS px target; all user-facing strings come from ES and EN locale dictionaries
  (no literal UI strings in templates); language from tenant `locale`, switchable via `?lang=es|en`.
- User content rendered HTML-escaped. Reply POST is protected (token in path + CSRF token in form).
- Available regardless of effective transport (owner may also use it in coexistence mode).

## Task 9 — Remove per-tenant `whatsapp.app_secret_env`; authorized changes to merged tests
- `whatsapp.app_secret_env` removed from `TenantConfig` (`app/core/tenant_config.py`); with
  `extra="forbid"` a tenant YAML containing it fails validation naming `whatsapp.app_secret_env`.
- `meta_cloud` still requires `whatsapp.access_token_env` (per tenant, unchanged) and
  `templates.missed_call_followup`.
- `config/tenants/example.yml` no longer mentions `app_secret_env`; it documents that the
  webhook secret is the platform env var `RECEPTIONIST_META_APP_SECRET`.
- `app/api/routers/meta_webhooks.py` no longer reads a tenant secret.
- Authorized changes to merged tests (round 3; scenario IDs kept verbatim; each change recorded
  in the PR body per docs/TESTING.md §Tests That Encode a Defect):
  1. `tests/acceptance/test_s006_ac_005_meta_webhook.py::test_ac_005_04_invalid_signature` — expected status 403 → 401.
  2. `tests/acceptance/test_s006_ac_005_meta_webhook.py::test_ac_005_04b_missing_signature` — expected status 403 → 401.
  3. `tests/acceptance/test_s006_ac_001_schema.py::test_ac_001_02_meta_cloud_without_app_secret_env` —
     was "missing app_secret_env is an error"; becomes "meta_cloud without app_secret_env loads" (ID AC-001-02 kept).
  4. `tests/acceptance/test_s006_ac_001_schema.py::test_ac_001_06_example_documents_new_keys` —
     `"app_secret_env"` removed from expected keys; `RECEPTIONIST_META_APP_SECRET` added.
  5. `tests/acceptance/test_s006_ac_001_schema.py` base fixture (line ~28) — `app_secret_env` key removed.
  6. `tests/support/whatsapp.py` helper (line ~65) — `app_secret_env` key removed (helper, not an assertion).
  7. `tests/acceptance/test_s003_ac_001_tenant_schema.py::test_ac_001_13_meta_cloud_accepted_when_complete` —
     `app_secret_env` dropped from the fixture; assertion unchanged. See open question 3.
  8. `tests/acceptance/test_s006_ac_005_meta_webhook.py::test_ac_005_07_plain_text_ignored` (round 5) —
     was "plain text ignored"; becomes: idle conversation + plain text ⇒ 200 and exactly one buttons
     message (Cita/Reserva/Otro menu), no calendar activity. Name and ID kept.
- Webhook tests that sign payloads use the global env var instead of the tenant one.

## Task 10 — Message-log retention (personal data)
- Entries older than `RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS` days are deleted.
  **Default 90 days** — human-approved (round 4);
  must be an integer 1–365, otherwise startup fails with an error naming the variable.
- Purge runs at application startup and at least once every 24 h; it deletes only entries with
  `timestamp < now − retention`.
- Purge removes text from the inbox view; conversation state (Tasks 3–6) is not affected.
- Retention value and purpose are documented in `config/tenants/example.yml` or the README
  (one place, referenced by the other).

## Resolved decisions (human, round 2 "ok", see 00-informal.md)
- Handoff texts approved: ES "El responsable te responderá en breve." / EN "The owner will reply to you shortly." (Task 5).
- Default `handoff.transport` when omitted: `web_inbox` (Task 7) — approved.
- Any coexistence onboarding error (not only 3441042/3441045) ⇒ `web_inbox` (Task 7) — approved.
- Web inbox available in both transport modes (Task 8) — approved.
- "Both contact modes" = `ai_voice` and `whatsapp_followup` (spec 003) — approved.

- (round 3) Single platform Meta App Secret; per-tenant `app_secret_env` removed; authorized
  merged-test changes listed in Task 9; approaches for Tasks 2–8 approved (outcome return,
  pure transport function, message log with bounded retention).

## Open questions
1. ~~Web inbox token rotation/expiry~~ — RESOLVED (round 2): non-expiring link, rotatable via config change.
2. ~~Owner reply outside Meta's 24h window~~ — RESOLVED (round 4): send attempt; on Meta rejection show a
   translated error in the inbox; templates out of scope (AC-008-10).
3. ~~Spec-003 test AC-001-13 fixture change~~ — RESOLVED (round 4): fixture-only change authorized, assertion unchanged.
4. ~~Retention default~~ — RESOLVED (round 4): 90 days (configurable 1–365) is the human's decision.

## Acceptance scenarios

## AC-001-01 — Valid signature is accepted
## AC-001-02 — Mismatched signature is rejected
## AC-001-03 — Missing header is rejected
## AC-001-04 — Malformed header is rejected
## AC-001-05 — Unconfigured secret fails closed
## AC-001-06 — Signature checked before tenant lookup
## AC-001-07 — Signature checked before JSON parsing
## AC-001-08 — One global secret serves all tenants
## AC-001-09 — Signature over raw bytes, not re-serialised JSON
## AC-001-10 — Empty secret fails closed
## AC-002-01 — Unknown phone_number_id is ignored
## AC-002-02 — Owner echo is not customer input
## AC-002-03 — Status updates produce no reply
## AC-002-04 — Duplicate message id produces one reply
## AC-003-01 — Any text in idle sends the menu (ES)
## AC-003-02 — Menu labels in English
## AC-003-03 — Free text while awaiting choice re-sends menu
## AC-003-04 — Same behaviour for both contact modes
## AC-004-01 — Cita starts the 006 flow
## AC-004-02 — Reserva starts the identical flow
## AC-004-03 — State returns to idle after the flow ends
## AC-004-04 — 007 state follows the 006 outcome
## AC-005-01 — Otro sends handoff message and notifies owner
## AC-005-02 — English handoff message
## AC-005-03 — Silent while handed off
## AC-006-01 — Resume at exactly quiet_hours
## AC-006-02 — Still silent just before quiet_hours
## AC-006-03 — Owner echo extends the silence
## AC-006-04 — Owner reset reactivates without sending
## AC-006-05 — Default quiet_hours is 24
## AC-006-06 — quiet_hours 0 is rejected
## AC-007-01 — Default transport is web_inbox
## AC-007-02 — Invalid transport is rejected
## AC-007-03 — Region gate falls back to web_inbox
## AC-007-04 — Ineligible number falls back to web_inbox
## AC-007-05 — Unknown onboarding error also falls back
## AC-007-06 — Successful coexistence keeps coexistence_app
## AC-007-07 — Web inbox configured ignores onboarding result
## AC-008-01 — Valid token lists handed-off conversations
## AC-008-02 — Invalid token reveals nothing
## AC-008-03 — Unconfigured token fails closed
## AC-008-04 — Owner reply is sent and extends silence
## AC-008-05 — Empty reply rejected
## AC-008-06 — Reply without CSRF token rejected
## AC-008-07 — Customer content is escaped
## AC-008-08 — Mobile-first targets
## AC-008-09 — Bilingual UI
## AC-008-10 — Meta rejects reply outside window
## AC-008-11 — Inbox shows logged conversation history
## AC-009-01 — app_secret_env is rejected
## AC-009-02 — meta_cloud loads without app_secret_env
## AC-009-03 — access_token_env still required
## AC-009-04 — example.yml documents the global secret
## AC-010-01 — Default retention is 90 days
## AC-010-02 — Entry older than retention is purged
## AC-010-03 — Entry at the boundary is kept
## AC-010-04 — Out-of-range retention rejected
## AC-010-05 — Retention above max rejected
## AC-010-06 — Purge does not change conversation state
## AC-010-07 — Purge runs at startup

## Verification

# 25-verification — 007-whatsapp-inbound-booking

Stage 4 (Verifier). Attempt 1, phase 1. Pipeline mode: full. Branch spec/007-whatsapp-inbound-booking, worktree /tmp/opencode/ra-007.

## Verdict: FAIL

Failing gate IDs: `traceability`

- traceability — exit 1: scenario AC-010-05 ("Retention above max rejected", RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS=366) has no test referencing its ID. 59/60 scenarios traced.

All other gates green (test-suite, complexity, design-principles 0 FAIL / 61 WARN, bandit, spot-check). Route: Coder (missing test for AC-010-05). Phase-1 budget: 1 of 3 used.

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 1
at: 2026-11-26T19:59:53Z

{
  "checks": [1, 2],
  "passes": ["AC-001-01 — traced to a test", "AC-001-02 — traced to a test", "AC-001-03 — traced to a test", "AC-001-04 — traced to a test", "AC-001-05 — traced to a test", "AC-001-06 — traced to a test", "AC-001-07 — traced to a test", "AC-001-08 — traced to a test", "AC-001-09 — traced to a test", "AC-001-10 — traced to a test", "AC-002-01 — traced to a test", "AC-002-02 — traced to a test", "AC-002-03 — traced to a test", "AC-002-04 — traced to a test", "AC-003-01 — traced to a test", "AC-003-02 — traced to a test", "AC-003-03 — traced to a test", "AC-003-04 — traced to a test", "AC-004-01 — traced to a test", "AC-004-02 — traced to a test", "AC-004-03 — traced to a test", "AC-004-04 — traced to a test", "AC-005-01 — traced to a test", "AC-005-02 — traced to a test", "AC-005-03 — traced to a test", "AC-006-01 — traced to a test", "AC-006-02 — traced to a test", "AC-006-03 — traced to a test", "AC-006-04 — traced to a test", "AC-006-05 — traced to a test", "AC-006-06 — traced to a test", "AC-007-01 — traced to a test", "AC-007-02 — traced to a test", "AC-007-03 — traced to a test", "AC-007-04 — traced to a test", "AC-007-05 — traced to a test", "AC-007-06 — traced to a test", "AC-007-07 — traced to a test", "AC-008-01 — traced to a test", "AC-008-02 — traced to a test", "AC-008-03 — traced to a test", "AC-008-04 — traced to a test", "AC-008-05 — traced to a test", "AC-008-06 — traced to a test", "AC-008-07 — traced to a test", "AC-008-08 — traced to a test", "AC-008-09 — traced to a test", "AC-008-10 — traced to a test", "AC-008-11 — traced to a test", "AC-009-01 — traced to a test", "AC-009-02 — traced to a test", "AC-009-03 — traced to a test", "AC-009-04 — traced to a test", "AC-010-01 — traced to a test", "AC-010-02 — traced to a test", "AC-010-03 — traced to a test", "AC-010-04 — traced to a test", "AC-010-06 — traced to a test", "AC-010-07 — traced to a test"],
  "fails": ["AC-010-05 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced."]
}

Note: invoking with a spec-folder argument (`--json specs/007-whatsapp-inbound-booking`) returned exit 0 with empty passes/fails — argument not honoured; the no-argument repo-wide run above is the verdict.

## Evidence: full test suite

command: uv run pytest -q
exit: 0
at: 2026-11-26T19:59:54Z
Test-run hash: 50b0734ddc8c3fd27cd630ba850d897d7519283bc7ba66d7594da2beaa472a1f

SUMMARY: mode=run exit=0 signal=0 log_lines=15 log=/tmp/opencode/pl/suite.log
582 passed (8×72 + 6 progress dots), 0 skipped, 0 failed; 1 StarletteDeprecationWarning (httpx testclient).
Pre-run hash equals post-run hash (tree unchanged during run).
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check app tests && uv run ruff check --select C90 app tests
exit: 0
at: 2026-11-26T20:01:42Z

All checks passed!
All checks passed!
(pyproject: select includes C90, [tool.ruff.lint.mccabe] max-complexity = 6)

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-26T20:01:42Z

fails: 0, warns: 61 (WARNs recorded and flagged to the Architect, not a stop). Verbatim JSON:

```json
{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Cyclomatic complexity >6 (python): ./app/services/whatsapp_booking.py:43:52:_price_line:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/services/whatsapp_booking.py", "line": "43" }, { "message": "Cyclomatic complexity >6 (python): ./app/core/tenant_config.py:235:243:_routing_problems:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/core/tenant_config.py", "line": "235" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:25:37:_reply:CC=12 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "25" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:37:44:_profile_name:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "37" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:69:82:inbound_events:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "69" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:50): to: str, /template_name: str, /params: Mapping[str, str], /self,", "file": "./app/adapters/messaging/in_memory.py", "line": "50" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:51): template_name: str, /params: Mapping[str, str], /buttons: Sequence[Button] = (), /to: str,", "file": "./app/adapters/messaging/in_memory.py", "line": "51" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:49): self, /to: str, /template_name: str, /def send_template(", "file": "./app/adapters/messaging/in_memory.py", "line": "49" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:59): if isinstance(sent, Err): /return sent /try: /)", "file": "./app/adapters/calendar/calcom.py", "line": "59" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:12): validate_rows, /) /from app.domain.ports import MessagingResult /validate_buttons,", "file": "./app/adapters/messaging/in_memory.py", "line": "12" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:119): tenant = _tenant(container, token) /conv = _handed_off(store, tenant, digits) /form = await _form(request) /) -> Response:", "file": "./app/api/routers/inbox.py", "line": "119" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:116): store: ConversationStoreDep, /lang: LangQuery = None, /) -> Response: /container: ContainerDep,", "file": "./app/api/routers/inbox.py", "line": "116" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:114): request: Request, /container: ContainerDep, /store: ConversationStoreDep, /digits: str,", "file": "./app/api/routers/inbox.py", "line": "114" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/meta_webhooks.py:54): raise ApiError(400, \"INVALID_PAYLOAD\", \"body is not valid JSON\") from None /if not isinstance(payload, dict): /raise ApiError(400, \"INVALID_PAYLOAD\", \"body must be a JSON object\") /except ValueError:", "file": "./app/api/routers/meta_webhooks.py", "line": "54" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:52): params: Mapping[str, str], /buttons: Sequence[Button] = (), /) -> MessagingResult: /template_name: str,", "file": "./app/adapters/messaging/in_memory.py", "line": "52" }, { "message": "SRP: possible god file (python) — ./app/core/tenant_factories.py: 139 lines, 17 methods (split by responsibility)", "file": "./app/core/tenant_factories.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_service.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/http_client.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/http_client.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/calendly.py", "line": "" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:25)", "file": "./session-start-check.sh", "line": "25" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:43)", "file": "./session-start-check.sh", "line": "43" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:14)", "file": "./session-end-check.sh", "line": "14" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:38)", "file": "./session-end-check.sh", "line": "38" }, { "message": "Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:33)", "file": "./app/adapters/calendar/calcom.py", "line": "33" }, { "message": "Naming: more than three parameters (_attempt) (./app/adapters/calendar/http_client.py:83)", "file": "./app/adapters/calendar/http_client.py", "line": "83" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:48)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "48" }, { "message": "Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:66)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "66" }, { "message": "Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:108)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "108" }, { "message": "Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)", "file": "./app/adapters/messaging/in_memory.py", "line": "41" }, { "message": "Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)", "file": "./app/adapters/messaging/in_memory.py", "line": "46" }, { "message": "Naming: more than three parameters (send_buttons) (./app/adapters/messaging/meta_cloud.py:68)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "68" }, { "message": "Naming: more than three parameters (send_list) (./app/adapters/messaging/meta_cloud.py:75)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "75" }, { "message": "Naming: more than three parameters (_post) (./app/adapters/messaging/meta_cloud.py:108)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "108" }, { "message": "Naming: more than three parameters (__init__) (./app/api/errors.py:12)", "file": "./app/api/errors.py", "line": "12" }, { "message": "Naming: more than three parameters (_forms) (./app/api/inbox_pages.py:72)", "file": "./app/api/inbox_pages.py", "line": "72" }, { "message": "Naming: more than three parameters (_conversation_page) (./app/api/routers/inbox.py:132)", "file": "./app/api/routers/inbox.py", "line": "132" }, { "message": "Naming: more than three parameters (InboundConversationService) (./app/api/routers/meta_webhooks.py:74)", "file": "./app/api/routers/meta_webhooks.py", "line": "74" }, { "message": "Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:131)", "file": "./app/core/tenant_factories.py", "line": "131" }, { "message": "Naming: more than three parameters (send_buttons) (./app/domain/ports.py:58)", "file": "./app/domain/ports.py", "line": "58" }, { "message": "Naming: more than three parameters (send_list) (./app/domain/ports.py:60)", "file": "./app/domain/ports.py", "line": "60" }, { "message": "Naming: more than three parameters (record_activity) (./app/repositories/conversation_store.py:63)", "file": "./app/repositories/conversation_store.py", "line": "63" }, { "message": "Naming: more than three parameters (LoggedMessage) (./app/repositories/conversation_store.py:113)", "file": "./app/repositories/conversation_store.py", "line": "113" }, { "message": "Naming: more than three parameters (record_onboarding) (./app/repositories/conversation_store.py:126)", "file": "./app/repositories/conversation_store.py", "line": "126" }, { "message": "Naming: more than three parameters (record_followup) (./app/repositories/whatsapp_store.py:38)", "file": "./app/repositories/whatsapp_store.py", "line": "38" }, { "message": "Naming: more than three parameters (create_token) (./app/repositories/whatsapp_store.py:71)", "file": "./app/repositories/whatsapp_store.py", "line": "71" }, { "message": "Naming: more than three parameters (get_choice) (./app/repositories/whatsapp_store.py:84)", "file": "./app/repositories/whatsapp_store.py", "line": "84" }, { "message": "Naming: more than three parameters (_set_booked) (./app/repositories/whatsapp_store.py:98)", "file": "./app/repositories/whatsapp_store.py", "line": "98" }, { "message": "Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)", "file": "./app/services/end_of_call.py", "line": "29" }, { "message": "Naming: more than three parameters (_quota_exhausted) (./app/services/followup.py:55)", "file": "./app/services/followup.py", "line": "55" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/followup.py:62)", "file": "./app/services/followup.py", "line": "62" }, { "message": "Naming: more than three parameters (record_followup) (./app/services/followup.py:77)", "file": "./app/services/followup.py", "line": "77" }, { "message": "Naming: more than three parameters (reply) (./app/services/inbox.py:62)", "file": "./app/services/inbox.py", "line": "62" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/outbound.py:23)", "file": "./app/services/outbound.py", "line": "23" }, { "message": "Naming: more than three parameters (_row) (./app/services/slot_offer.py:60)", "file": "./app/services/slot_offer.py", "line": "60" }, { "message": "Naming: more than three parameters (create_token) (./app/services/slot_offer.py:62)", "file": "./app/services/slot_offer.py", "line": "62" }, { "message": "Naming: more than three parameters (select) (./app/services/whatsapp_booking.py:72)", "file": "./app/services/whatsapp_booking.py", "line": "72" }, { "message": "Naming: more than three parameters (decline) (./app/services/whatsapp_booking.py:83)", "file": "./app/services/whatsapp_booking.py", "line": "83" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_booking.py:115)", "file": "./app/services/whatsapp_booking.py", "line": "115" }, { "message": "Naming: more than three parameters (_route) (./app/services/whatsapp_conversation.py:101)", "file": "./app/services/whatsapp_conversation.py", "line": "101" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_conversation.py:135)", "file": "./app/services/whatsapp_conversation.py", "line": "135" }]
}
```

## Evidence: security scan (bandit)

command: uv run bandit -q -r app/
exit: 0
at: 2026-11-26T20:01:49Z

(no issues reported)

## Evidence: scenario-to-behavior spot check

command: scratch-copy mutation of app/api/routers/meta_webhooks.py (rsync to /tmp/opencode/m7, m8; worktree untouched) + .venv/bin/python -m pytest -q tests/acceptance/test_s007_ac_001_webhook_signature.py
exit: 1
at: 2026-11-26T20:00:30Z

Mandatory AC-001-06..AC-001-10 — tests read against Given/When/Then:
- AC-001-06: test_ac_001_06 posts phone_number_id=999 (no tenant) with sig sha256=00; asserts 401 (not the unknown-tenant 200) and no "999" warning log → discriminating.
- AC-001-07: test_ac_001_07 posts raw b"{not json" with sig sha256=00; asserts 401. Route's _payload raises 400 INVALID_PAYLOAD on non-JSON, so parse-first would yield 400 → discriminating.
- AC-001-08: two tenants (111, 222), global secret, both 200, one message each → matches.
- AC-001-09: indent=4 JSON signed over exact bytes → 200 → matches.
- AC-001-10: app_secret="" → 503 → matches.

Mutation proof (exit 1 above = mutants killed, the intended result):
Mutant A (parse JSON before signature):
FAILED tests/acceptance/test_s007_ac_001_webhook_signature.py::test_ac_001_07_signature_checked_before_json_parsing
Mutant B (signature check moved after tenant lookup/dispatch):
FAILED ...::test_ac_001_07_signature_checked_before_json_parsing
FAILED ...::test_ac_001_02_mismatched_signature_rejected
FAILED ...::test_ac_001_05_unconfigured_secret_fails_closed
FAILED ...::test_ac_001_06_signature_checked_before_tenant_lookup
Refactorer's claim "no test checks before-parsing ordering" is refuted: AC-001-07 kills the reorder mutant. Spot check: PASS.

Merged-test diff (git diff origin/main -- tests/): modified files are exactly test_s003_ac_001_tenant_schema.py (item 7, fixture only), test_s006_ac_001_schema.py (items 3, 4, 5), test_s006_ac_005_meta_webhook.py (items 1, 2, 8; plus removal of autouse WA_APP_SECRET fixture per Task 9 bullet "webhook tests that sign payloads use the global env var"), tests/support/whatsapp.py (item 6 plus helper extension: app_secret param → meta_app_secret, extra_tenants rig). No other merged test changed; all other tests/ changes are additions. Matches Task 9 items 1–8.
WARN (flag, not stop): item 8 test asserts one "buttons" message and calendar.booked == [] but does not assert the Cita/Reserva/Otro labels nor absence of availability queries.

## Finding: no unaccounted behavior

Skimmed router diff: signature → payload → tenant lookup → InboundConversationService; all traces to Tasks 1–9. tests/support/whatsapp.py helper growth (extra_tenants, app_secret) traces to AC-001-05/08/10. No unaccounted production behavior found.

## Raw log: full test suite

command: uv run pytest -q
exit: 0
at: 2026-11-26T19:59:54Z

........................................................................ [ 12%]
........................................................................ [ 24%]
........................................................................ [ 37%]
........................................................................ [ 49%]
........................................................................ [ 61%]
........................................................................ [ 74%]
........................................................................ [ 86%]
........................................................................ [ 98%]
......                                                                   [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /tmp/opencode/ra-007/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

---

# Re-verification — attempt 2, phase 1 (scoped: traceability, test-suite)

## Verdict (attempt 2): PASS

Failing gate IDs: none. Prior failing gate `traceability` now clean. Unchanged gates from attempt 1 stand (complexity exit 0, design-principles 0 FAIL / 61 WARN, bandit exit 0, spot-check PASS). Phase-1 budget: 2 of 3 used.

## Evidence: scenario traceability (attempt 2)

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 0
at: 2026-11-26T20:03:58Z

{
  "checks": [1, 2],
  "passes": ["AC-001-01 — traced to a test", "AC-001-02 — traced to a test", "AC-001-03 — traced to a test", "AC-001-04 — traced to a test", "AC-001-05 — traced to a test", "AC-001-06 — traced to a test", "AC-001-07 — traced to a test", "AC-001-08 — traced to a test", "AC-001-09 — traced to a test", "AC-001-10 — traced to a test", "AC-002-01 — traced to a test", "AC-002-02 — traced to a test", "AC-002-03 — traced to a test", "AC-002-04 — traced to a test", "AC-003-01 — traced to a test", "AC-003-02 — traced to a test", "AC-003-03 — traced to a test", "AC-003-04 — traced to a test", "AC-004-01 — traced to a test", "AC-004-02 — traced to a test", "AC-004-03 — traced to a test", "AC-004-04 — traced to a test", "AC-005-01 — traced to a test", "AC-005-02 — traced to a test", "AC-005-03 — traced to a test", "AC-006-01 — traced to a test", "AC-006-02 — traced to a test", "AC-006-03 — traced to a test", "AC-006-04 — traced to a test", "AC-006-05 — traced to a test", "AC-006-06 — traced to a test", "AC-007-01 — traced to a test", "AC-007-02 — traced to a test", "AC-007-03 — traced to a test", "AC-007-04 — traced to a test", "AC-007-05 — traced to a test", "AC-007-06 — traced to a test", "AC-007-07 — traced to a test", "AC-008-01 — traced to a test", "AC-008-02 — traced to a test", "AC-008-03 — traced to a test", "AC-008-04 — traced to a test", "AC-008-05 — traced to a test", "AC-008-06 — traced to a test", "AC-008-07 — traced to a test", "AC-008-08 — traced to a test", "AC-008-09 — traced to a test", "AC-008-10 — traced to a test", "AC-008-11 — traced to a test", "AC-009-01 — traced to a test", "AC-009-02 — traced to a test", "AC-009-03 — traced to a test", "AC-009-04 — traced to a test", "AC-010-01 — traced to a test", "AC-010-02 — traced to a test", "AC-010-03 — traced to a test", "AC-010-04 — traced to a test", "AC-010-05 — traced to a test", "AC-010-06 — traced to a test", "AC-010-07 — traced to a test"],
  "fails": []
}

Delta vs attempt 1: AC-010-05 now traced (tests/acceptance/test_s007_ac_config.py::test_ac_010_05_retention_above_max_rejected, value "366", asserts error names RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS). 60/60 traced, fails [].

## Evidence: full test suite (attempt 2)

command: uv run pytest -q
exit: 0
at: 2026-11-26T20:03:59Z
Test-run hash: 24b82c6a076d5b4a90c93abb142baeb69e492c47490179394ae550e57f2b3a00

SUMMARY: mode=run exit=0 signal=0 log_lines=15 log=/tmp/opencode/pl/suite2.log
582 passed (progress-dot count), 0 skipped, 0 failed. Pre-run hash equals post-run hash.
Count reconciliation: 582 equals attempt 1 because the fix split a parametrized test rather than adding a test case. Current file has test_ac_010_04 ("0"), test_ac_010_05 ("366") and test_retention_negative_or_non_numeric_rejected parametrized over ["-5","abc"] = 4 items, consistent with a former 4-value parametrization (the pre-fix version was uncommitted, so it is inferred, not diffed). AC-005-07 strengthening edits an existing test (now asserts button titles == ["Cita","Reserva","Otro"]); adds no test. Net +0.
Attempt-1 WARN on item 8 (menu labels not asserted) resolved.
full log: §Raw log: full test suite (attempt 2)

## Raw log: full test suite (attempt 2)

command: uv run pytest -q
exit: 0
at: 2026-11-26T20:03:59Z

........................................................................ [ 12%]
........................................................................ [ 24%]
........................................................................ [ 37%]
........................................................................ [ 49%]
........................................................................ [ 61%]
........................................................................ [ 74%]
........................................................................ [ 86%]
........................................................................ [ 98%]
......                                                                   [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /tmp/opencode/ra-007/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

---

# Post-PR CI check — phase 2, round 1 (of max 3)

PR: https://github.com/RexiAI/recepcionista-ai/pull/16 — head b48d8eb169e056894b4a8122f760a7c56e9ba0d9 (equals local HEAD)

## Verdict (phase 2, round 1): PASS

Failing check IDs: none. Pending: none. All checks terminal.

## Evidence: post-PR CI checks (round 1)

command: gh pr checks 16 --watch --interval 30; gh pr checks 16 --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-26T20:16:14Z

| Check | Workflow | bucket | state |
|---|---|---|---|
| Lint & Format | CI | pass | SUCCESS |
| Typecheck | CI | pass | SUCCESS |
| Unit Tests | CI | pass | SUCCESS |
| Contract Tests | CI | pass | SUCCESS |
| Integration Tests | CI | pass | SUCCESS |
| Security Scan | CI | pass | SUCCESS |
| security / CodeQL SAST | Security scans | pass | SUCCESS |
| security / Trivy Filesystem Scan | Security scans | pass | SUCCESS |
| Build & Release | CI | skipping | SKIPPED |
| Docker Build & Push | CI | skipping | SKIPPED |

Skipped = push-to-main-only jobs (Build & Release, Docker Build & Push); not run on pull_request, not counted as pass.

## Evidence: workflow runs for head commit (round 1)

command: gh run list --commit b48d8eb169e056894b4a8122f760a7c56e9ba0d9 --json databaseId,workflowName,status,conclusion,event
exit: 0
at: 2026-11-26T20:16:14Z

[{"conclusion":"success","databaseId":45889637651,"event":"pull_request","status":"completed","workflowName":"Security scans"},{"conclusion":"success","databaseId":45889637203,"event":"pull_request","status":"completed","workflowName":"CI"}]

No zero-job or startup_failure runs. (Short SHA `--commit b48d8eb` returned [] — gh requires the full SHA; full-SHA query above is authoritative.)
Check-runs API (commits/<sha>/check-runs): 8 completed/success, 2 completed/skipped, 0 failure.
Last log excerpt: n/a (no failures).

## Quality gates

# 30-report — 007-whatsapp-inbound-booking

Pipeline mode: full. Tier: mvp. Branch: spec/007-whatsapp-inbound-booking.

| Row | Value |
|---|---|
| Verifier verdict | PASS (25-verification.md, phase-1 attempt 2; traceability BLOCK from attempt 1 resolved at attempt 2) |
| Mutation score | skipped — mvp tier (mutation testing is a production-tier gate; no tests added by this stage) |
| Complexity summary (from Refactorer/Verifier) | complexity gate exit 0; design-principles 0 FAIL / 61 WARN (CC>6 heuristic warnings e.g. meta_inbound.py `_reply`, flagged to Architect) |
| Equivalent mutants | none (no mutation run) |
| Final test status | PASS, 582 passed |

## Evidence: final test status

command: uv run pytest -q
exit: 0
at: 2026-11-26T20:12:06Z
Test-run hash: 24b82c6a076d5b4a90c93abb142baeb69e492c47490179394ae550e57f2b3a00
(RERUN hash-mismatch vs Verifier record, so suite was re-run; pre-run hash == post-run hash. Log: /tmp/opencode/pl/final.log)

## Evidence: mutation score

command: none — skipped, mvp tier
exit: 0
at: 2026-11-26T20:12:06Z

## Remediation record

Phase 1: 1 BLOCK (traceability, AC-010-05 untraced), resolved at attempt 2 of 3. Phase 2: none.

## Spec-006 follow-up security items

- Item 1 (parse-before-verify): resolved by this spec's global-secret design.
- Item 2 (multi-entry partial processing): resolved by this spec's global-secret design.
- Item 3 (sanitize logged unknown phone_number_id): remains OPEN — app/api/routers/meta_webhooks.py:78 still logs `ident` raw (`log.warning("unknown whatsapp phone_number_id: %s", ident)`).

PR: https://github.com/RexiAI/recepcionista-ai/pull/16 (10 task commits + 1 record commit)

## 40-deploy.md

# 40-deploy — Deploy verification (stage 5c)

Repo classification: non-frontend (Python/FastAPI backend, server-rendered inbox; no vercel.json, no package.json, no Vercel Git integration)
PR: https://github.com/RexiAI/recepcionista-ai/pull/16 (phase-2 CI PASS)
Deploy URL: n/a
Build: n/a | Health: n/a | E2E: n/a
Phase-3 attempts: 0
Timestamp: 2026-11-26T20:16:41Z

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

## 45-decisions.md

Condition: Pipeline mode for /tmp/opencode/ra-007/specs/007-whatsapp-inbound-booking
Options: lite, full
Chosen: full
Why: classifier: 41 acceptance scenarios exceed the lite maximum of 5
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-26T16:21:07Z

