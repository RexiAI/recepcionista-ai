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
