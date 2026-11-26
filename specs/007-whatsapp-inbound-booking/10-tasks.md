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
