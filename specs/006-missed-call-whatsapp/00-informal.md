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
