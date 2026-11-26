# AC-004: Synthetic attendee identity

## AC-004-01 — Email derived from phone
Given caller name "Marta" and phone "+34600111222"
And booking_email_domain "book.example.com"
When the attendee is built
Then email is "34600111222@book.example.com"
And name is "Marta"
And notes contain "+34600111222"

## AC-004-02 — Non-E.164 phone rejected
Given caller phone "600111222"
When the attendee is built
Then the result is Err with kind INVALID_ATTENDEE
