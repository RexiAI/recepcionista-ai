# AC-002: Meta Cloud API adapter

## AC-002-01 — template request shape
Given a meta_cloud gateway for phone_number_id "111" with token env value "tok"
When send_template("+34600000001", "missed_call_v1", params) is called and Graph answers 200
Then one POST goes to /<version>/111/messages with header "Authorization: Bearer tok", type "template", template name "missed_call_v1"
And the result is Ok

## AC-002-02 — list request shape
Given a meta_cloud gateway
When send_list is called with 3 rows and Graph answers 200
Then the body has type "interactive", interactive.type "list" and 3 rows
And the result is Ok

## AC-002-03 — buttons request shape
Given a meta_cloud gateway
When send_buttons is called with buttons "Sí","No" and Graph answers 200
Then the body has interactive.type "button" with 2 reply buttons

## AC-002-04 — limits checked before HTTP
Given a meta_cloud gateway
When send_list is called with 11 rows
Then the result is Err TOO_MANY_ROWS
And no HTTP request is made

## AC-002-05 — 4xx not retried, body not leaked
Given Graph answers 400 with body containing "secret-detail"
When send_text is called
Then exactly 1 request is made
And the result is Err UPSTREAM_REJECTED whose message does not contain "secret-detail"

## AC-002-06 — 5xx retried up to 3 attempts
Given Graph answers 503 on every request
When send_text is called
Then exactly 3 requests are made
And the result is Err UPSTREAM_UNAVAILABLE

## AC-002-07 — recovery after transient 5xx
Given Graph answers 503 then 200
When send_text is called
Then 2 requests are made and the result is Ok

## AC-002-08 — timeout
Given Graph never answers within the timeout on any attempt
When send_text is called
Then the result is Err UPSTREAM_UNAVAILABLE
