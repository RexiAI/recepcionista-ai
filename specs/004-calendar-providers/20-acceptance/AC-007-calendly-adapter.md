# AC-007: Calendly adapter

## AC-007-01 — List slots
Given a calendly gateway, slot_length_minutes 30, staff "ana" event_type_id "https://api.calendly.com/event_types/ABC"
And a recorded event_type_available_times response with one start 2026-12-01T09:00:00Z
When list_free_slots for that day is called
Then the request is GET /event_type_available_times with event_type the staff URI and bearer auth
And one UTC-aware Slot 09:00–09:30 with staff_id "ana" is returned

## AC-007-02 — Range over 7 days split
Given a tenant with booking_horizon_days 10
When list_free_slots is called for a 10-day range
Then two availability requests are sent covering [start, start+7d) and [start+7d, end)
And no slot appears twice in the result

## AC-007-03 — Create booking
Given caller "Marta", phone "+34600111222", booking_email_domain "book.example.com", timezone "Europe/Madrid"
And a recorded 201 POST /invitees response with uri "https://api.calendly.com/invitees/INV1"
When book(Slot(2026-12-01T09:00Z, 09:30Z, staff_id "ana"), details) is called
Then the body carries event_type the staff URI, start_time "2026-12-01T09:00:00Z", invitee name "Marta", email "34600111222@book.example.com", timezone "Europe/Madrid"
And the result is Ok("https://api.calendly.com/invitees/INV1")

## AC-007-04 — Slot no longer available
Given the recorded Calendly slot-unavailable response
When book is called
Then the result is Err with kind SLOT_TAKEN

## AC-007-05 — Paid event type
Given a recorded 400 "Event types that require payment cannot be scheduled via the API"
When book is called
Then the result is Err with kind UNAVAILABLE
And the error detail does not contain "require payment"

## AC-007-06 — Exhausted retries
Given a stub returning 502 on every attempt
When list_free_slots is called
Then the result is Err with kind UNAVAILABLE and no exception is raised

## AC-007-07 — Customer phone never sent to Calendly
Given caller "Marta", phone "+34600111222", booking_email_domain "book.example.com"
And a recorded 201 POST /invitees response
When book(Slot(2026-12-01T09:00Z, 09:30Z, staff_id "ana"), details) is called
Then the POST /invitees body has no key "text_reminder_number" at any nesting level
And the serialized body, with the value of invitee.email removed, contains neither "+34600111222" nor "34600111222" nor "600111222"
