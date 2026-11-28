# 014 — External booking link over WhatsApp: tasks

Source: `specs/014-booksy-booking-link/00-informal.md`.

Grounded in the existing code:

- `app/core/tenant_config.py` — `TenantConfig`, `_Strict` (`extra="forbid"`), `_error`.
- `app/core/tenant_loader.py` — a pydantic `ValidationError` becomes
  `TenantConfigError("<path>: <key>: <msg>")` from the first error.
- `app/domain/message_catalog.py` — `Messages`, `SPANISH`, `ENGLISH`, `messages_for(locale)`
  (primary subtag `es` ⇒ Spanish, anything else ⇒ English).
- `app/services/slot_offer.py` — `SlotOfferService.offer`, the single entry point of the
  spec 006 booking flow, reached from the spec 007 menu (`Cita`/`Reserva` via
  `InboundReplyRouter.start`), the spec 006 `Ver citas` tap, `decline`, the slot-taken
  re-offer and the unknown-token re-offer.
- `app/services/whatsapp_conversation.py` — spec 007 menu (`Cita`/`Reserva`/`Otro`) and
  `_after` (a non-`IN_PROGRESS` flow outcome puts the conversation back to `idle`).
- `app/services/followup.py` — `MissedCallFollowUpService`: eligibility, E.164 check,
  idempotency, monthly quota, then `_send`.
- `app/adapters/messaging/meta_cloud.py` — `send_template(caller, name, params, buttons)`;
  `params` values become the template's positional body parameters, `buttons` the quick-reply
  components.

Prior specs: 004 (`booksy` stays rejected as a calendar provider), 006 (follow-up template,
quota, idempotency), 007 (inbound menu → booking flow), 012 (vendor-neutral names).
Stack: Python / FastAPI, pydantic v2. Expected failures are Results, never exceptions.

Scope note: only the two flows the informal spec names change — the spec 007 inbound WhatsApp
booking flow and the spec 006 missed-call follow-up. The AI voice assistant's booking tools
(`app/services/booking_tools.py`) are out of scope and keep offering calendar slots (open
question 3). `calendar.provider` stays `in_memory | calcom | calendly`; `booksy` stays rejected.

## Task 1 — `booking_url`, an optional tenant config key
Scenarios: `20-acceptance/AC-014-booking-url-config.md`

- `TenantConfig` gains exactly one optional top-level field `booking_url: str | None = None`
  (top level, not nested under `calendar`; no `*_env` sibling, no new section). `_Strict` /
  `extra="forbid"` is unchanged, so a misspelled key still fails.
- A present value is accepted only when it is an absolute `https://` URL with a non-empty host:
  the scheme is exactly `https` and the host is non-empty after parsing. Path, query, fragment,
  a non-default port and a bare origin (`https://example.com`) are accepted.
- Rejected values raise a validation error located at `booking_url` whose message states the
  absolute-`https`-with-host rule: `http://…`, a schemeless or relative value (`example.com/x`),
  `https://` with no host, and the empty string.
- The validation contains no host allowlist or denylist and no booking-vendor literal — any
  https host validates (vendor-neutral rule, spec 012). The string `booksy` appears nowhere
  under `app/`.
- Absent key ⇒ `config.booking_url is None`. No other key becomes required and no existing
  requirement (`calendar`, `staff`, `slots`, `plan`) is relaxed.
- A `booking_url` tenant with `calendar.provider: booksy` still fails on `calendar.provider`
  (spec 004 unchanged).
- `app/core/tenant_loader.py` needs no change: a bad value surfaces as `TenantConfigError`
  naming the file and `booking_url` through the existing first-error path.
- `config/tenants/example.yml` documents `booking_url` as optional, with a commented
  absolute-`https` example and a note that it holds no credentials.
- No existing acceptance test is modified; `tests/acceptance/test_s003_ac_001_tenant_schema.py`
  and `tests/acceptance/test_s004_ac_002_calendar_schema.py` stay green.

## Task 2 — Localized booking-link message
Scenarios: `20-acceptance/AC-014-booking-link-message.md`

- `Messages` gains one field `booking_link: str`. `SPANISH.booking_link` is
  `"Reserva tu cita aquí: {booking_url}"`; `ENGLISH.booking_link` is
  `"Book your appointment here: {booking_url}"`. No other catalogue value changes.
- `messages_for(locale)` keeps its rule (`es` primary subtag ⇒ Spanish, else English); the
  informal spec's es-ES / en-US cases are covered by that rule.
- Handlers hold no message literal: they format `messages_for(tenant.config.locale).booking_link`
  with `booking_url=<tenant.config.booking_url>`.
- The formatted text contains the configured URL verbatim and leaves no `{`/`}` placeholder.
- Neither string names a booking vendor.

## Task 3 — Booking-flow gate: send the link, never offer slots
Scenarios: `20-acceptance/AC-014-booking-flow-link.md`

- `SlotOfferService.offer` reads `tenant.config.booking_url` first. When set, it sends exactly
  one customer text — `messages_for(locale).booking_link` formatted with the URL — and returns an
  ending outcome (any `FlowOutcome` other than `IN_PROGRESS`, so spec 007's `_after` returns the
  conversation to `idle`).
- In that path it does **not** call `create_token`, `list_free_slots`, `send_list`,
  `send_buttons`, `book`, or `notify_owner_text`.
- The single gate covers every caller of `offer`: spec 007 `Cita`/`Reserva`, the spec 006
  `Ver citas` tap (`SEE_SLOTS_ID`), `decline`, the slot-taken re-offer and the unknown-token
  re-offer. No calendar provider call can be reached from any of them for a `booking_url`
  tenant.
- The spec 007 menu is unchanged: an idle customer text still gets the `Cita`/`Reserva`/`Otro`
  button message, and the link is sent only once a booking option is chosen.
- A failed `send_text` is logged with the existing `log_failed_send` helper; the outcome still
  ends the flow.
- When `booking_url is None`, `offer` behaves exactly as today; spec 006 and spec 007
  acceptance tests are unmodified and green.

## Task 4 — Missed-call follow-up carries the link
Scenarios: `20-acceptance/AC-014-missed-call-followup-link.md`

- In `MissedCallFollowUpService._send`, when `tenant.config.booking_url` is set, the follow-up
  sends the tenant's configured `whatsapp.templates.missed_call_followup` template once with the
  parameters `{"booking_url": <url>}` and **no** quick-reply buttons.
- Eligibility (`contact_mode` / reason), the E.164 caller check, idempotency by
  `(tenant_id, call_id)` and the monthly quota keep running before the send, unchanged. A link
  follow-up counts toward the quota exactly like today: `SENT` only on `Ok`, `SEND_FAILED` on
  `Err`, and `record_followup` called once per call id.
- No calendar provider call is made from the follow-up path.
- When `booking_url is None`, `_send` is unchanged: `{"business": display_name}` plus the
  localized `see_slots` quick-reply button.
- `config/tenants/example.yml` documents that with `booking_url` set,
  `templates.missed_call_followup` must be an approved template whose single body placeholder
  receives the link and which has no quick-reply buttons (Meta requires an approved template for
  business-initiated messages outside the 24 h window — spec 006).
- Spec 006 acceptance tests are unmodified and green.

## Decisions taken by the Specifier (reversible at the human gate)

1. **Follow-up stays a template.** The informal spec says the follow-up "reply with a short
   message … containing the link". A missed call leaves the customer outside Meta's 24 h
   window, so spec 006 sends an approved template; a freeform text would be rejected upstream.
   The link therefore travels as the template's single body parameter, and the template must be
   re-approved by the operator. This is the reason for the no-buttons, one-parameter shape in
   Task 4 — see open question 1.
2. **The 007 menu is kept.** Only the booking flow itself changes; a plain inbound text still
   gets `Cita`/`Reserva`/`Otro`, so `Otro` (handoff) keeps working — see open question 2.
3. **`booking_url` relaxes nothing.** It adds behavior and requires no change to `calendar`,
   `staff`, `slots` or `plan`, which is the literal "if `booking_url` is not set, behaviour is
   unchanged" reading.
4. **Quota and idempotency unaffected.** A link follow-up is still a follow-up; exempting it
   would be a new requirement the informal spec does not state.

## Open questions

1. **Follow-up message channel (needs a human answer before `/build`).** Task 4 assumes the
   link is delivered as one body parameter of the tenant's approved `missed_call_followup`
   template with no buttons. The alternative is a freeform text message, which Meta rejects for
   business-initiated sends outside the 24 h window. Confirm template-with-a-link-parameter, or
   name the alternative channel.
2. **Menu retention.** Task 3 keeps the `Cita`/`Reserva`/`Otro` menu and sends the link only
   after a booking option is chosen. Confirm, or say that any inbound text should be answered
   with the link directly.
3. **AI voice out of scope.** A tenant with `contact_mode: ai_voice` and `booking_url` set still
   books through the calendar in a voice call (`app/services/booking_tools.py`); only the
   WhatsApp paths change. Confirm this reading of "the WhatsApp assistant".
4. **`example.yml` follow-up template note.** Task 4 adds an operator note to `example.yml`
   about the link-bearing template. If the human prefers that note in `docs/operations/`
   instead, say so at the gate; the informal spec only names `example.yml`.

## Out of scope

- Any Booksy API call, scraping, login or credential storage; no vendor host in code.
- Confirming whether the customer actually booked on the external platform.
- Changing `calendar.provider`, the staff/`event_type_id` schema, slot logic, the web inbox, the
  admin page, or the voice assistant's booking tools.
