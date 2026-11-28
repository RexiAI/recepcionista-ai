# AC-016: The calendar port can cancel a booking (Task 1)

## AC-016-01 — Every registered calendar provider can cancel
Given the default calendar factory has `in_memory`, `calcom` and `calendly` registered
And the calendar secret env var of each provider that needs one is set
When each provider gateway is built
Then each built gateway has a callable `cancel`
And `cancel` accepts one booking reference argument and returns a result value

## AC-016-02 — A blank reference is rejected before any provider call
Given a `calcom` gateway whose HTTP transport records requests
When `cancel("   ")` is called
Then the result is `Err` with kind `UNKNOWN_BOOKING`
And the transport received zero requests
And no exception is raised

## AC-016-03 — The cancel error kinds have stable codes
Given `CalendarErrorKind`
When its members are read
Then `CalendarErrorKind.CANCEL_FAILED.value` is `"CANCEL_FAILED"`
And `CalendarErrorKind.UNKNOWN_BOOKING.value` is `"UNKNOWN_BOOKING"`
