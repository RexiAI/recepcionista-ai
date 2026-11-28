# AC-016: In-memory calendar cancellation (Task 2)

## AC-016-04 — Cancelling a booking frees its slot
Given an in-memory calendar with one booking `gcal-event-1` for 09:00–10:00
When `cancel("gcal-event-1")` is called
Then the result is `Ok(None)`
And `booked` has no `gcal-event-1` and `descriptions` has no entry for it
And `list_free_slots` for 09:00–10:00 offers that slot again

## AC-016-05 — An unknown reference is a value, not an exception
Given an in-memory calendar with no bookings
When `cancel("gcal-event-9")` is called
Then the result is `Err` with kind `UNKNOWN_BOOKING`
And `booked` stays empty
And no exception is raised

## AC-016-06 — A cancelled slot can be booked again under a new reference
Given the booking `gcal-event-1` was cancelled
When the same slot is booked again
Then the result is `Ok("gcal-event-2")`
And `booked` has exactly one entry, under `gcal-event-2`

## AC-016-07 — A configured cancel failure keeps the booking
Given an in-memory calendar built with `cancel_failure` kind `CANCEL_FAILED` and one booking
When `cancel("gcal-event-1")` is called
Then the result is `Err` with kind `CANCEL_FAILED`
And `gcal-event-1` is still in `booked`
And the slot is still reported busy
And no exception is raised
