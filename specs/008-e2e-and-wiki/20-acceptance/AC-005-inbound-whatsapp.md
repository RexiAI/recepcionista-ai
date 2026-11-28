# AC-005: Inbound WhatsApp Cita / Reserva / Otro

## AC-008-22 — Any text gets the menu buttons
Given an inbound-capable tenant with real Meta messaging
When a signed inbound text from `E2E_RECIPIENT_PHONE` is posted to `/v1/webhooks/meta`
Then the response is 200 and a buttons message is accepted by Meta

## AC-008-23 — Cita books in Calendly
Given the menu was sent
When signed "Cita", first list row and "Sí" webhooks are posted
Then a Calendly invitee exists for that slot and is cancelled in teardown

## AC-008-24 — Reserva follows the same list path
Given the menu was sent
When a signed "Reserva" tap is posted
Then a slot list message is accepted by Meta

## AC-008-25 — Otro hands off then stays silent
Given the menu was sent
When a signed "Otro" tap is posted
Then exactly one handoff text is accepted by Meta
When another signed customer text is posted within `handoff.quiet_hours`
Then no outbound message is sent
