# AC-007: Confirmation and booking

## AC-007-01 — confirmation prompt
Given tenant locale "es-ES", display_name "Peluquería Sol", no business.address, Ana without price, and a listed slot Ana at 2026-12-02 10:00 Europe/Madrid
When the customer selects that row
Then send_buttons is called with buttons "Sí" and "No"
And the body contains the formatted date/time, "Peluquería Sol", "Ana" and "¿Contamos contigo?"
And the body contains no price

## AC-007-02 — Sí books
Given a pending confirmation for Ana at 2026-12-02 10:00 and customer profile name "María" phone "+34600000001"
When the customer taps "Sí"
Then create_booking is called once with staff Ana, that start, name "María", phone "+34600000001"
And a confirmation text is sent to the customer
And the owner is notified of the booking

## AC-007-03 — no profile name
Given a pending confirmation and no WhatsApp profile name
When the customer taps "Sí"
Then create_booking uses the customer phone as name

## AC-007-04 — Sí tapped twice
Given "Sí" already produced a booking for a confirmation token
When "Sí" for the same token arrives again (different wamid)
Then create_booking is not called again and the owner is not notified again

## AC-007-05 — slot taken meanwhile
Given create_booking returns Err slot-unavailable
When the customer taps "Sí"
Then an apology text is sent followed by a fresh slot list
And the owner is not notified

## AC-007-06 — other calendar error
Given create_booking returns another Err with detail "upstream-xyz"
When the customer taps "Sí"
Then a generic apology text not containing "upstream-xyz" is sent and no owner notification

## AC-007-07 — No re-offers
Given a pending confirmation
When the customer taps "No"
Then no booking is created and a fresh slot list is sent

## AC-007-08 — unknown token
Given a reply id with an unknown confirmation token
When it arrives
Then no booking is created and a fresh slot list is sent

## AC-007-09 — address and price shown
Given business.address "Calle Mayor 1", business.currency "EUR", Ana price_minor_units 2550
When the customer selects Ana's slot
Then the body contains "Calle Mayor 1" and "25.50" with EUR, and not "Peluquería Sol" as the location

## AC-007-10 — zero-decimal currency
Given business.currency "JPY" and Ana price_minor_units 3000
When the customer selects Ana's slot
Then the body shows the price as "3000" with JPY, no decimals
