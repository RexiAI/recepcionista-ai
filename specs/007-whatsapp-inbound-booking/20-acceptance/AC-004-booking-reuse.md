# AC-004: Cita/Reserva reuse the spec 006 booking flow

## AC-004-01 — Cita starts the 006 flow
Given a conversation in state awaiting_choice
When the customer presses "Cita"
Then the spec 006 booking-flow entry point is invoked for that tenant and customer

## AC-004-02 — Reserva starts the identical flow
Given a conversation in state awaiting_choice
When the customer presses "Reserva"
Then the spec 006 booking-flow entry point is invoked with the same arguments as for "Cita"

## AC-004-03 — State returns to idle after the flow ends
Given the 006 flow is in progress for a conversation
When the 006 flow reports completion (booked, declined, or no slots)
Then the conversation state is idle

## AC-004-04 — 007 state follows the 006 outcome
Given a conversation running the 006 flow
When the 006 service returns outcome in_progress
Then the conversation state is unchanged
