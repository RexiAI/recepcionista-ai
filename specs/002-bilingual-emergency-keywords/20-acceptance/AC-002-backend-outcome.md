# AC-002: Record backend booking outcome on the call log

## AC-002-26 — Backend NOT_BOOKED recorded despite vendor "booked"
Given /v1/calls/c1/outcome returned status NOT_BOOKED for call c1
When the end-of-call webhook for c1 arrives with vendor outcome BOOKED
Then the logged entry for c1 has backend_outcome NOT_BOOKED
And outcome BOOKED

## AC-002-27 — Backend BOOKED recorded
Given /v1/calls/c2/outcome returned status BOOKED for call c2
When the end-of-call webhook for c2 arrives
Then the logged entry for c2 has backend_outcome BOOKED

## AC-002-28 — No backend outcome recorded as None
Given no /outcome call was made for call c3
When the end-of-call webhook for c3 arrives
Then the logged entry for c3 has backend_outcome None

## AC-002-29 — SQLite round-trip preserves backend outcome
Given entries with backend_outcome BOOKED, NOT_BOOKED, and None
When they are added to SqliteCallLogStore and read with list_all
Then the read entries carry backend_outcome BOOKED, NOT_BOOKED, and None respectively
