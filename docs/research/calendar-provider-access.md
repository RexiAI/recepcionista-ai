# Calendar provider access verification (spec 004, Task 1)

Purpose: record whether a free plan can call the endpoints the Cal.com and Calendly
adapters need, and which HTTP shapes mean "slot no longer available". No paid plan was
bought and no live call was made: every verdict below rests on the vendors' published
documentation, and anything not stated there is marked **[unverified]**. Real-sandbox
checks belong to spec 008. No credential, token or real tenant id appears in this file
or in any fixture.

## Cal.com

Verdict: BLOCKED
Checked: 2026-11-26
Plan checked: cloud free plan, API v2

Free-plan API access to the slots and create-booking endpoints could not be confirmed.
The API-v2 introduction describes API keys (created under Settings > Security) without
naming a plan gate, but the pricing table lists "Custom APIs" under Teams, so the free
plan's access is **[unverified]**. Until a free account proves otherwise, the verdict is
BLOCKED: nothing was purchased, and the adapter stays implemented against recorded
fixtures (it is not removed). Blocker to clear: one successful `GET /v2/slots` and
`POST /v2/bookings` from a free-plan key (spec 008).

Endpoints the adapter uses (documented):

- `GET https://api.cal.com/v2/slots` with `eventTypeId`, `start`, `end`, `timeZone`;
  header `cal-api-version: 2024-09-04`. Default response is
  `{"status":"success","data":{"<date>":[{"start":"<ISO-8601>"}]}}`.
- `POST https://api.cal.com/v2/bookings`, header `cal-api-version: 2024-08-13`, body
  `eventTypeId`, `start` (UTC), `attendee` {`name`, `timeZone`, `email`},
  `bookingFieldsResponses` (the system `notes` field carries the notes). Success carries
  `data.uid`.
- Auth: `Authorization: Bearer <api key>`; default rate limit 120 requests/minute per key.

Slot no longer available: HTTP 400 (409 also accepted) with body
`{"status":"error","error":{"message":"User either already has booking at this time or is not available"}}`.
The Cal.com docs reviewed do not publish this error shape, so it is **[unverified]**; the
recorded fixture and the adapter's matcher (message mentions "already has booking" or
"not available") follow it and must be confirmed in spec 008.

Sources:
- https://cal.com/docs/api-reference/v2/introduction
- https://cal.com/docs/api-reference/v2/bookings/create-a-booking.md
- https://cal.com/docs/api-reference/v2/slots/get-available-time-slots-for-an-event-type.md
- https://cal.com/pricing

## Calendly

Verdict: AVAILABLE
Checked: 2026-11-26
Plan checked: Free

Calendly's help article states developers can call GET and POST API endpoints on any
plan, and that the Scheduling API is available on all plans including Free (subject to
rate limits). `POST /invitees` and `GET /event_type_available_times` are not on its
Enterprise-only list. Not exercised live; **[unverified]** until spec 008.

The Free plan allows one event type, so a tenant with several staff members (one event
type each) needs a paid Calendly plan: multi-staff tenants need a paid plan.

Endpoints the adapter uses (documented):

- `GET https://api.calendly.com/event_type_available_times` with `event_type` (URI),
  `start_time`, `end_time`. The docs cap the range at 31 days; the adapter splits at 7
  days (task rule, stricter than the docs). Response
  `{"collection":[{"status":"available","start_time":"<UTC ISO-8601>", ...}]}`.
- `POST https://api.calendly.com/invitees` with `event_type`, `start_time` (UTC),
  `invitee` {`name`, `email`, `timezone`}. 201 returns
  `{"resource":{"uri":"https://api.calendly.com/invitees/<id>"}}`.
- Notes: the API has no free-form booking-note field, and Calendly texts any phone it
  receives (`invitee.text_reminder_number`). Decision 2026-11-26: the customer phone is
  never sent to Calendly; only the synthetic email identifies the invitee.
- Documented 400: "Event types that require payment cannot be scheduled via the API."
  (mapped to UNAVAILABLE, never SLOT_TAKEN).

Slot no longer available: HTTP 409 with body
`{"title":"Conflict","message":"The requested time is no longer available."}`. The
Calendly docs reviewed list only 400/401/403/404/500 for this endpoint, so this shape is
**[unverified]**; the adapter treats any 409 on `POST /invitees` as slot-taken. Confirm in
spec 008.

Sources:
- https://calendly.com/help/calendly-api-overview
- https://www.calendly.com/pricing
- https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-event-invitee.md
- https://developer.calendly.com/api-docs/calendly-api/event-types/list-event-type-available-times.md

## Cancellation

A booking made by a voice turn whose confirmation was never spoken is cancelled through
the provider's cancel endpoint. Cancellation needs no new environment variable and no new
YAML key: it reuses the secret named by `calendar.api_key_env`, read once at build time.
The cancellation reason is a module constant, so no caller name, phone or email reaches
the provider in the URL or the body.

### Cal.com

- Method and path: `POST https://api.cal.com/v2/bookings/{bookingUid}/cancel` — the
  booking reference is percent-encoded into that one path segment.
- Required header: `cal-api-version: 2026-02-25`, plus `Authorization: Bearer <api key>`.
- Body key: `cancellationReason` (static reason, no caller data).
- Success status: `200`. `404` means the booking is unknown; any other non-2xx is a
  failed cancel and is never retried beyond the shared client's budget.
- Source: https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking

### Calendly

- Method and path: `POST https://api.calendly.com/scheduled_events/{event_uuid}/cancellation`.
  An invitee reference is first resolved with a `GET`, reading the documented
  `resource.event` field; anything off `api.calendly.com` is refused before a request.
- Header: `Authorization: Bearer <api key>`.
- Body key: `reason` (static reason, no caller data).
- Success status: `201`. `404` on the resolution `GET` means the booking is unknown; any
  other failure is a failed cancel.
- Source: https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-scheduled-event-cancellation
- Invitee reference: https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-event-invitee
