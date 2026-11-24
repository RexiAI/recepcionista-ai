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
