# AC-001: SMS summary composer

## AC-001-28 — Summary contains every collected field
Given a call outcome with language, name, phone, address, problem, and urgency
When the summary is composed
Then the text contains each of those values

## AC-001-29 — Booked summary shows the booked time
Given a BOOKED outcome with an event time
When the summary is composed
Then the text contains the booked time

## AC-001-30 — Not-booked summary says call back
Given a NOT_BOOKED outcome
When the summary is composed
Then the text contains "NOT BOOKED - call back"
