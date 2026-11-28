# AC-016: Calendly cancellation (Task 4)

## AC-016-14 — A scheduled-event reference is cancelled directly
Given a `calendly` gateway whose transport replies 201
When `cancel("https://api.calendly.com/scheduled_events/EV1")` is called
Then one request was sent as
`POST https://api.calendly.com/scheduled_events/EV1/cancellation`
And its `Authorization` header is `Bearer <api key>`
And its body is `{"reason": CANCELLATION_REASON}`
And the result is `Ok(None)`

## AC-016-15 — An invitee reference resolves the scheduled event first
Given a `calendly` gateway whose transport replies 200 with
`{"resource": {"event": "https://api.calendly.com/scheduled_events/EV1"}}` then 201
When `cancel("https://api.calendly.com/scheduled_events/EV1/invitees/INV1")` is called
Then the first request is `GET https://api.calendly.com/scheduled_events/EV1/invitees/INV1`
And the second request is `POST https://api.calendly.com/scheduled_events/EV1/cancellation`
And both carry the bearer token
And the result is `Ok(None)`

## AC-016-16 — An unknown invitee makes no cancellation request
Given a `calendly` gateway whose transport replies 404 to the invitee `GET`
When the invitee reference is cancelled
Then the result is `Err` with kind `UNKNOWN_BOOKING`
And exactly one request was sent

## AC-016-17 — A reference off api.calendly.com is refused before any request
Given a `calendly` gateway whose transport records requests
When `cancel("https://evil.example/scheduled_events/EV1")` is called
Then the result is `Err` with kind `UNKNOWN_BOOKING`
And the transport received zero requests

## AC-016-18 — A resolved event off api.calendly.com is refused
Given a `calendly` gateway whose invitee `GET` replies 200 with
`{"resource": {"event": "https://evil.example/scheduled_events/EV1"}}`
When the invitee reference is cancelled
Then the result is `Err` with kind `UNKNOWN_BOOKING`
And no cancellation `POST` was sent

## AC-016-19 — The cancellation request carries no customer data
Given a `calendly` gateway cancelling a booking made for `+34600111222`
with email `34600111222@book.example.com`
When the booking is cancelled
Then no request URL or body contains `+34600111222`, `34600111222`, or the email
And the body reason equals `CANCELLATION_REASON`

## AC-016-20 — An upstream cancellation failure is CANCEL_FAILED
Given a `calendly` gateway whose cancellation `POST` always replies 500
When a scheduled-event reference is cancelled
Then exactly three requests were sent
And the result is `Err` with kind `CANCEL_FAILED`

## AC-016-21 — Booking still returns the invitee reference
Given `POST /invitees` replies 201 with
`{"resource": {"uri": "https://api.calendly.com/scheduled_events/EV1/invitees/INV1"}}`
When `book(slot, details)` is called
Then the result is `Ok("https://api.calendly.com/scheduled_events/EV1/invitees/INV1")`
