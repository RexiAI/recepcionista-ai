# AC-002: Booking success rate from backend outcome

## AC-002-30 — Vendor "booked" with backend NOT_BOOKED is not a success
Given 2 entries with vendor outcome BOOKED and backend_outcome NOT_BOOKED
When the cost report is built
Then booking_success_rate is 0.0
And calls_without_outcome is 0

## AC-002-31 — Rate uses backend outcome
Given 1 entry with backend_outcome BOOKED and vendor outcome NOT_BOOKED
And 1 entry with backend_outcome NOT_BOOKED
When the cost report is built
Then booking_success_rate is 0.5

## AC-002-32 — Calls without backend outcome excluded from denominator
Given 1 entry with backend_outcome BOOKED
And 2 entries with backend_outcome None
When the cost report is built
Then booking_success_rate is 1.0
And calls_without_outcome is 2
And calls is 3

## AC-002-33 — No backend outcomes at all yields zero rate
Given 2 entries with backend_outcome None
When the cost report is built
Then booking_success_rate is 0.0
And calls_without_outcome is 2

## AC-002-34 — HTTP and CLI show identical numbers
Given a call log with 1 BOOKED, 1 NOT_BOOKED, and 1 None backend outcome
When the report is fetched over HTTP and printed by the CLI
Then both outputs are equal JSON objects
And both contain "callsWithoutOutcome": 1 and "bookingSuccessRate": 0.5
