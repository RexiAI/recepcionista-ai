# AC-016: Cancelling a lost booking and recording it (Task 5)

## AC-016-22 — A successful cancel annotates the booking tool result
Given `BookingTools` over a calendar whose `cancel` returns `Ok(None)`
And a turn history whose `book_slot` tool message is
`{"event_id": "evt-1", "slot_id": "s1"}`
When `cancel_unconfirmed(history)` runs
Then `cancel("evt-1")` was called once
And that tool message now reads
`{"event_id": "evt-1", "slot_id": "s1", "cancelled": true}`
And `tools.booking` is `None`

## AC-016-23 — A failed cancel is annotated and the booking stays
Given `BookingTools` whose calendar returns `Err(CANCEL_FAILED)`
And the same booking tool message
When `cancel_unconfirmed(history)` runs
Then that tool message now reads
`{"event_id": "evt-1", "slot_id": "s1", "cancelled": false, "error": "CANCEL_FAILED"}`
And `tools.booking` still holds `evt-1`
And a repeated `book_slot` for `s1` returns the cached success without calling `book` again

## AC-016-24 — A turn with no booking triggers no cancel
Given `BookingTools` whose calendar records cancels
And a turn history holding a `find_slots` tool message with `{"slots": [...]}`
When `cancel_unconfirmed(history)` runs
Then zero cancels were called
And the returned messages are the same objects, in the same order

## AC-016-25 — A calendar that raises never escapes
Given `BookingTools` whose `cancel` raises `RuntimeError`
And the booking tool message
When `cancel_unconfirmed(history)` runs
Then the annotated message says `"cancelled": false` and `"error": "CANCEL_FAILED"`
And no exception escapes the call

## AC-016-26 — The failed-cancel log carries no customer data
Given `BookingTools` whose booking was made for name `Marta`,
phone `+34600111222` and email `34600111222@book.example.com`
And whose `cancel` returns `Err(CANCEL_FAILED)`
When the booking is cancelled through `cancel_unconfirmed`
Then a WARNING names the tenant and `CANCEL_FAILED`
And no record from the booking-tools logger contains `Marta`, `+34600111222`,
`34600111222`, `@book.example.com`, or `evt-1`

## AC-016-27 — The released slot can be booked again
Given a booking `evt-1` for `s1` that `cancel_unconfirmed` cancelled successfully
When `book_slot` is executed again with `slot_id` `s1`
Then `calendar.book` is called a second time
And the tool payload carries the new event id
And `tools.booking` holds the new booking

## AC-016-28 — The input history is not mutated
Given a history tuple holding the booking tool message dict
When `cancel_unconfirmed(history)` runs
Then the input message still has no `cancelled` key
And the returned message is a different dict

## AC-016-29 — An already-resolved booking is not cancelled twice
Given a history whose booking tool message already reads
`{"event_id": "evt-1", "slot_id": "s1", "cancelled": true}`
When `cancel_unconfirmed(history)` runs
Then zero cancels were called
And the message is unchanged
