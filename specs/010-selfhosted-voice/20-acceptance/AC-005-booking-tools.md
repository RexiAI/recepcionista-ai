# AC-005: Booking tools via function calling

## AC-005-01 — find_slots returns limited free slots
Given a tenant with slots.max_options 3 and a calendar with 5 free slots in range
When the LLM calls find_slots for that range
Then exactly 3 slots are returned with ids

## AC-005-02 — find_slots clamps to booking horizon
Given booking_horizon_days 7
When find_slots is called for a range ending 30 days ahead
Then no returned slot starts later than 7 days from now in tenant timezone

## AC-005-03 — book_slot books a found slot
Given find_slots returned slot "s1" earlier in the call
When book_slot("s1", "Ana", "+34600000000") is called
Then CalendarGateway.book is called once and the tool result is success

## AC-005-04 — Unknown slot rejected
Given no find_slots result contains "s9"
When book_slot("s9", ...) is called
Then the tool result is error UNKNOWN_SLOT and CalendarGateway.book is not called

## AC-005-05 — Calendar error returned to LLM
Given CalendarGateway.book returns Err
When book_slot is called for a found slot
Then the tool result is an error with that code and no exception propagates

## AC-005-06 — Duplicate booking idempotent
Given book_slot("s1", ...) already succeeded in this call
When book_slot("s1", ...) is called again
Then the first booking is returned and CalendarGateway.book was called once

## AC-005-07 — Unknown tool
When the LLM calls tool "cancel_everything"
Then the tool result is error UNKNOWN_TOOL

## AC-005-08 — Malformed arguments
When find_slots is called with date_from "not-a-date"
Then the tool result is error INVALID_ARGUMENTS
