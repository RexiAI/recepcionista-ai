# AC-016: Abandonment wiring in the call session and processor (Task 6)

## AC-016-30 — An abandoned booking turn cancels and the next prompt sees it
Given a call session whose turn books slot `s1` and is then abandoned
When the next turn begins
Then the calendar's `cancel` was called once with the booking's event id
And the next prompt's `role: tool` message reads
`{"event_id": ..., "slot_id": "s1", "cancelled": true}`

## AC-016-31 — A committed booking is kept
Given a call session whose turn books `s1` and is committed
When the call is finished
Then the calendar's `cancel` was never called
And the saved result is `BOOKED` with the booking's event id

## AC-016-32 — A later abandoned turn keeps an earlier booking
Given a first turn booked `s1` and was committed
And a second turn with no booking is abandoned
When the call is finished
Then the calendar's `cancel` was never called
And the saved result is `BOOKED` with the first turn's event id

## AC-016-33 — A cancelled booking leaves the call unbooked
Given a turn that booked `s1` and was abandoned
And its cancellation succeeded
When the call is finished
Then the saved result is `NOT_BOOKED` with no event id

## AC-016-34 — A failed cancel leaves the call booked
Given a turn that booked `s1` and was abandoned
And its cancellation returned `Err(CANCEL_FAILED)`
When the call is finished
Then the saved result is `BOOKED` with the booking's event id
And the next prompt's tool message carries `"cancelled": false` and `"error": "CANCEL_FAILED"`

## AC-016-35 — An interrupted confirmation is kept
Given a live call whose turn books `s1` and whose confirmation is being spoken
When the caller barges in mid-speech
Then the calendar's `cancel` was never called
And the call still reports the booking as made

## AC-016-36 — The cancellation is recorded before the next turn runs
Given a live call whose turn books `s1` and is interrupted
And a calendar fake whose `cancel` blocks until the test releases it
When a new final transcript arrives before the release
Then no second model request has been issued
When the cancel is released
Then the second turn's prompt contains `"cancelled": true`

## AC-016-37 — A call that ends mid-turn keeps the booking
Given a live call whose turn has booked `s1` and is held after the booking round
When the call closes
Then the calendar's `cancel` was never called
