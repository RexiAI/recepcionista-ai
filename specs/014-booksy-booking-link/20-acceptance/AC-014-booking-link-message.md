# AC-014: Localized booking-link message

Task 2 of `10-tasks.md`.

## AC-014-11 — Spanish message contains the link
Given a tenant with locale `es-ES` and `booking_url` set to `https://example.com/book/acme`
When the booking-link message for that locale is formatted with the URL
Then the text is `Reserva tu cita aquí: https://example.com/book/acme`
And it contains the URL verbatim
And it contains no `{` or `}` placeholder

## AC-014-12 — English message contains the link
Given a tenant with locale `en-US` and `booking_url` set to `https://example.com/book/acme`
When the booking-link message for that locale is formatted with the URL
Then the text is `Book your appointment here: https://example.com/book/acme`
And it contains the URL verbatim
And it contains no `{` or `}` placeholder
And it differs from the Spanish text
