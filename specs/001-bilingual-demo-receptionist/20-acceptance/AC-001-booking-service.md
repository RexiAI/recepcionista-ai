# AC-001: Booking service

## AC-001-20 — Only free slots are offered
Given a calendar where one slot is free and another is busy
When the booking service lists bookable slots
Then only the free slot is offered

## AC-001-21 — Booked event carries all collected details
Given collected caller details and a chosen free slot
When the slot is booked
Then the created event's content includes name, phone, address, problem,
  urgency, and language

## AC-001-22 — Booking failure degrades to NOT_BOOKED
Given the calendar port returns a CalendarError on book
When the slot is booked
Then the result is a typed NOT_BOOKED outcome, not a crash
