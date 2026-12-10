# AC-006: Calendly read-only sync

## AC-018-32 — Event types listed
Given a stubbed Calendly returning user URI and event type "30min" with URI E and scheduling URL S
When GET U's page
Then the page lists "30min"
And only GET requests were made to Calendly

## AC-018-33 — Choosing an event type stores it
Given the fetched list contains E with scheduling URL S
When POST choose E with valid CSRF + Origin
Then U's calendly_event_type_uri is E and calendly_scheduling_url is S
And no non-GET request was made to Calendly

## AC-018-34 — URI not in list rejected
Given the fetched list does not contain X
When POST choose X
Then the status is 4xx
And U's Calendly fields are unchanged

## AC-018-35 — Upstream error not leaked
Given Calendly responds 401 with body "token abc123 invalid"
When GET U's page
Then the page shows a generic error
And the page does not contain "abc123"

## AC-018-36 — Unconfigured credential
Given no Calendly credential configured
When GET U's page
Then the page shows "not connected"
And no request was made to Calendly
