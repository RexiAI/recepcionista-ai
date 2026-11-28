# AC-016: Cal.com cancellation (Task 3)

## AC-016-08 — A Cal.com booking is cancelled with the documented request
Given a `calcom` gateway whose transport replies 200
When `cancel("bk_1")` is called
Then one request was sent as `POST https://api.cal.com/v2/bookings/bk_1/cancel`
And its `Authorization` header is `Bearer <api key>`
And its `cal-api-version` header is `2026-02-25`
And its body is `{"cancellationReason": CANCELLATION_REASON}`
And the result is `Ok(None)`

## AC-016-09 — The booking reference stays one path segment
Given a `calcom` gateway whose transport records requests
When `cancel("a/../b?x=1")` is called
Then the request's raw path contains `a%2F..%2Fb%3Fx%3D1` and ends with `/cancel`
And the request has no query string

## AC-016-10 — A missing booking is UNKNOWN_BOOKING and is not retried
Given a `calcom` gateway whose transport replies 404
When `cancel("bk_missing")` is called
Then the result is `Err` with kind `UNKNOWN_BOOKING`
And exactly one request was sent

## AC-016-11 — A rejected cancel is CANCEL_FAILED and is not retried
Given a `calcom` gateway whose transport replies 400
When `cancel("bk_1")` is called
Then the result is `Err` with kind `CANCEL_FAILED`
And exactly one request was sent

## AC-016-12 — An upstream failure is retried then CANCEL_FAILED
Given a `calcom` gateway whose transport always replies 500
When `cancel("bk_1")` is called
Then exactly three requests were sent
And the result is `Err` with kind `CANCEL_FAILED`

## AC-016-13 — A failed cancel logs no customer data and no upstream body
Given a `calcom` gateway whose transport replies 500 with a body containing
`Marta`, `+34600111222` and `marta@example.com`
When `cancel("bk_1")` is called
Then a WARNING names the tenant and the upstream status
And no log record contains `Marta`, `+34600111222`, `marta@example.com`, or that body
