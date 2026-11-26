# AC-003: Calendar port per staff

## AC-003-01 — Filter by staff
Given a calcom gateway with staff "ana" and "luis", each with free slots stubbed
When list_free_slots(start, end, staff_id="ana") is called
Then only slots with staff_id "ana" are returned

## AC-003-02 — All staff merged and sorted
Given staff "ana" free at 10:00 and "luis" free at 09:00 and 10:00
When list_free_slots(start, end) is called with no staff_id
Then slots are returned in order 09:00 luis, 10:00 ana, 10:00 luis

## AC-003-03 — Unknown staff
Given a calendly gateway with staff "ana"
When list_free_slots(start, end, staff_id="zoe") is called
Then the result is Err with kind UNKNOWN_STAFF
And no HTTP request was made

## AC-003-04 — Range end before start
Given a calcom gateway
When list_free_slots is called with end equal to start
Then the result is Err with kind INVALID_RANGE and no HTTP request was made

## AC-003-05 — Range beyond horizon
Given a calcom gateway for a tenant with booking_horizon_days 7
When list_free_slots is called with a range of 8 days
Then the result is Err with kind INVALID_RANGE and no HTTP request was made

## AC-003-06 — Book without staff
Given a calendly gateway
When book is called with a Slot whose staff_id is None
Then the result is Err with kind UNKNOWN_STAFF and no HTTP request was made

## AC-003-07 — In-memory ignores staff
Given an InMemoryCalendarGateway with free slots
When list_free_slots(start, end, staff_id="anyone") is called
Then the same slots as without staff_id are returned
