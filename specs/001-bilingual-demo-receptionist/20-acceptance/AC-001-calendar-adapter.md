# AC-001: Calendar adapter protocol

## AC-001-11 — List free slots in range
Given a calendar with some busy and some free periods
And a requested start-end range
When list_free_slots is called for that range
Then it returns only the free slots within the range
And the slots are sorted by start time

## AC-001-12 — Book a slot returns the event id
Given a free slot and valid event details
When book is called
Then it returns the created calendar event id

## AC-001-13 — Booking failure is a typed error
Given a slot that is no longer free, or an unavailable calendar
When book is called
Then a typed CalendarError is returned
And no exception is raised
