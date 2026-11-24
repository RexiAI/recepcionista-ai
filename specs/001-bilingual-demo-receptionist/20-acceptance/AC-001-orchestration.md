# AC-001: Call orchestration service

## AC-001-23 — Happy path books a slot
Given collected caller details and an available free slot
When the call flow runs
Then the outcome is BOOKED with the created event id
And the emergency flag reflects the classification

## AC-001-24 — Booking failure still notifies the owner
Given the calendar booking fails
When the call flow runs
Then the outcome is NOT_BOOKED
And the owner notification is still triggered

## AC-001-25 — Gas emergency surfaces the safety instruction
Given a gas-smell problem description
When the call flow runs
Then the outcome is flagged EMERGENCY
And the outcome carries the safety instruction
