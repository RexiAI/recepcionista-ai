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
