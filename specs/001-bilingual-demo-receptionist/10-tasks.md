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
