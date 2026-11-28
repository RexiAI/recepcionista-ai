# AC-014: Booking-flow gate replies with the link

Task 3 of `10-tasks.md`.

## AC-014-13 — The idle menu is unchanged
Given a tenant with `booking_url` set and a conversation in state `idle`
When the customer sends the text `hola`
Then exactly one interactive button message is sent to the customer
And its three buttons are `Cita`, `Reserva` and `Otro`
And no message sent contains the booking URL

## AC-014-14 — Cita replies with the link and does not offer slots
Given a tenant with `booking_url` set to `https://example.com/book/acme`
And a conversation in state `awaiting_choice`
When the customer taps `Cita`
Then exactly one text message containing `https://example.com/book/acme` is sent to the customer
And no slot list is sent
And the calendar provider receives no `list_free_slots` or `book` call
And no slot token is stored
And the conversation state is `idle`

## AC-014-15 — A Ver citas reply also gets the link
Given a tenant with `booking_url` set to `https://example.com/book/acme`
And a conversation in state `idle`
When an inbound reply whose id is the spec 006 `see_slots` id arrives
Then exactly one text message containing `https://example.com/book/acme` is sent to the customer
And the calendar provider receives no `list_free_slots` or `book` call
And no slot token is stored
And the owner is not notified
