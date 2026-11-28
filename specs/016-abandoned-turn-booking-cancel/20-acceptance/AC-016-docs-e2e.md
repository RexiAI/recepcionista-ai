# AC-016: Documentation and e2e coverage (Task 7)

## AC-016-38 — The provider record cites both cancel endpoints
Given `docs/research/calendar-provider-access.md`
When its cancellation section is read
Then it contains `https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking`
And it contains `https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-scheduled-event-cancellation`
And each provider subsection names its method, path, body key and success status

## AC-016-39 — README states the unconfirmed-booking rule and no new config
Given `README.md`
When its calendar-providers section is read
Then it says a booking is cancelled when its turn was abandoned before the
confirmation was spoken
And it says cancellation needs no new environment variable and no new YAML key

## AC-016-40 — The e2e tests skip naming the missing variables
Given a process with no `RECEPTIONIST_*` environment variables set
When `pytest tests/e2e/test_s016_cancel_booking.py -m e2e -rs` runs
Then the exit code is 0
And every `SKIPPED` line matches `missing env var(s): ...`
And the lines name `RECEPTIONIST_CALENDAR_API_KEY` and
`RECEPTIONIST_CALENDAR_API_KEY_SECONDARY`
