# AC-006: Cal.com adapter

## AC-006-01 — List slots
Given a calcom gateway for timezone "Europe/Madrid", slot_length_minutes 30, staff "ana" event_type_id "12345"
And a recorded slots response with starts 2026-12-01T09:00:00Z and 2026-12-01T09:30:00Z
When list_free_slots for that day is called
Then the request is a Cal.com v2 slots request for event type 12345 with bearer auth from the env var
And two UTC-aware Slots are returned, each 30 minutes long, staff_id "ana"

## AC-006-02 — Create booking
Given a calcom gateway with booking_email_domain "book.example.com"
And caller "Marta", phone "+34600111222"
And a recorded create-booking success with uid "bk_1"
When book(Slot(2026-12-01T09:00Z, 09:30Z, staff_id "ana"), details) is called
Then the request body carries event type 12345, start 2026-12-01T09:00:00Z, attendee name "Marta", email "34600111222@book.example.com", time zone "Europe/Madrid", and notes containing "+34600111222"
And the result is Ok("bk_1")

## AC-006-03 — Slot no longer available
Given the recorded Cal.com slot-unavailable response
When book is called
Then the result is Err with kind SLOT_TAKEN

## AC-006-04 — Upstream error not leaked
Given a recorded 401 response whose body contains "invalid key cal_xxx"
When list_free_slots is called
Then the result is Err with kind UNAVAILABLE
And the error detail does not contain "invalid key" nor "cal_xxx"
And a server log record contains the upstream body with no Authorization value

## AC-006-05 — Exhausted retries
Given a stub returning 503 on every attempt
When book is called
Then the result is Err with kind UNAVAILABLE and no exception is raised

## AC-006-06 — Unparsable body
Given a 200 slots response whose body is not valid JSON
When list_free_slots is called
Then the result is Err with kind UNAVAILABLE
