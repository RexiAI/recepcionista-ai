# AC-005: Resilient HTTP client

## AC-005-01 — 5xx retried then succeeds
Given a stub returning 503, then 200
When a GET is sent
Then the result is the 200 response after 2 attempts
And the recorded sleep before attempt 2 is between 100 ms and 200 ms

## AC-005-02 — Max 3 attempts
Given a stub always returning 500
When a GET is sent
Then exactly 3 attempts are made
And the result is an error value, no exception
And recorded sleeps are in [100,200) ms and [200,300) ms

## AC-005-03 — 4xx not retried
Given a stub returning 400
When a POST is sent
Then exactly 1 attempt is made

## AC-005-04 — 429 honors Retry-After
Given a stub returning 429 with Retry-After "2", then 200
When a GET is sent
Then the recorded sleep before attempt 2 is 2 s

## AC-005-05 — Retry-After capped
Given a stub returning 429 with Retry-After "60", then 200
When a GET is sent
Then the recorded sleep before attempt 2 is 10 s

## AC-005-06 — Timeout retried
Given a stub that times out once, then returns 200
When a GET is sent
Then the result is the 200 response
And each request was configured with a 5 s timeout

## AC-005-07 — Authorization never logged
Given a request with header Authorization "Bearer secret-token" and a stub returning 500 three times
When the request completes
Then no log record contains "secret-token"
