# AC-003: Messaging port

## AC-003-01 — Send text is recorded
Given an InMemoryMessagingGateway
When send_text("+13055550120", "hola") is called
Then it returns Ok and the recorded messages are one text to "+13055550120" with body "hola"

## AC-003-02 — Three buttons accepted
Given an InMemoryMessagingGateway
When send_buttons is called with 3 buttons
Then it returns Ok

## AC-003-03 — Four buttons rejected
Given an InMemoryMessagingGateway
When send_buttons is called with 4 buttons
Then it returns Err with code "TOO_MANY_BUTTONS" and nothing is recorded

## AC-003-04 — Zero buttons rejected
Given an InMemoryMessagingGateway
When send_buttons is called with 0 buttons
Then it returns Err with code "NO_BUTTONS"

## AC-003-05 — Ten list rows accepted
Given an InMemoryMessagingGateway
When send_list is called with 10 rows
Then it returns Ok

## AC-003-06 — Eleven list rows rejected
Given an InMemoryMessagingGateway
When send_list is called with 11 rows
Then it returns Err with code "TOO_MANY_ROWS" and nothing is recorded

## AC-003-07 — Zero list rows rejected
Given an InMemoryMessagingGateway
When send_list is called with 0 rows
Then it returns Err with code "NO_ROWS"

## AC-003-08 — Template send recorded
Given an InMemoryMessagingGateway
When send_template("+13055550120", "missed_call", {"name": "Ana"}) is called
Then it returns Ok and the recorded message has template_name "missed_call"
