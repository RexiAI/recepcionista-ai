# AC-003: Calendar sandboxes

## AC-008-10 — Cal.com plan denies API access
Given `RECEPTIONIST_CALENDAR_API_KEY` and `E2E_CALCOM_EVENT_TYPE_ID` are set
And the Cal.com slots endpoint answers HTTP 403
When the Cal.com access probe runs
Then the test is skipped with reason `Cal.com API not available on this plan (HTTP 403)`
And `reports/e2e-provider-access.txt` gains one line ending `calcom-api-access denied HTTP 403`

## AC-008-11 — Cal.com plan allows API access
Given the Cal.com slots endpoint answers HTTP 200
When the access probe runs
Then `reports/e2e-provider-access.txt` gains one line ending `calcom-api-access allowed`
And the probe test passes

## AC-008-12 — Cal.com booking created and cancelled
Given Cal.com access is allowed and a tenant with one staff using `E2E_CALCOM_EVENT_TYPE_ID`
When the first free slot is booked through `CalcomCalendarGateway` for attendee tagged with `run_id`
Then reading the booking back from Cal.com returns that slot start and the synthetic attendee email
And after the test the booking's status in Cal.com is cancelled

## AC-008-13 — Calendly booking created and cancelled
Given `RECEPTIONIST_CALENDAR_API_KEY_SECONDARY` and `E2E_CALENDLY_EVENT_TYPE_URI` are set
When the first free slot is booked through `CalendlyCalendarGateway`
Then the Calendly invitee exists for that event with the synthetic attendee email
And no Calendly field sent by the test contains the customer phone
And after the test the scheduled event is cancelled

## AC-008-14 — Slot taken is a Result, not an exception
Given a slot already booked in this test
When the same slot is booked again through the gateway
Then the gateway returns the slot-taken error value
And no exception propagates

## AC-008-15 — Cancel failure does not mask the test result
Given the provider cancel call fails during teardown
When the fixture teardown runs
Then a WARNING log naming the booking id is emitted
And the test outcome is the outcome of its own assertions
