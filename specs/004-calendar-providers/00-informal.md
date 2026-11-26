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
