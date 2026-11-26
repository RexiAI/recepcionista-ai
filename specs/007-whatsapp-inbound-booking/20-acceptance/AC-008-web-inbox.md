# AC-008: Web inbox

## AC-008-01 — Valid token lists handed-off conversations
Given tenant A with two handed_off conversations and tenant B with one
When the inbox is opened with tenant A's token
Then exactly tenant A's two conversations are listed, newest activity first

## AC-008-02 — Invalid token reveals nothing
Given at least one tenant has handoff.inbox_token_sha256 configured
When the inbox is opened with a missing or unknown token
Then the response is 404 and contains no tenant data

## AC-008-03 — Unconfigured token fails closed
Given no tenant has handoff.inbox_token_sha256 configured
When the inbox URL is requested with any or no token
Then the response is 503

## AC-008-04 — Owner reply is sent and extends silence
Given a handed_off conversation in the inbox
When the owner submits reply "Hola, dime"
Then "Hola, dime" is sent to that customer through the WhatsApp port
And last_activity_at is updated

## AC-008-05 — Empty reply rejected
When the owner submits an empty reply
Then nothing is sent and a localised validation error is shown

## AC-008-06 — Reply without CSRF token rejected
When a reply POST lacks a valid CSRF token
Then the response is 403 and nothing is sent

## AC-008-07 — Customer content is escaped
Given a customer message "<script>x</script>"
When the conversation is rendered
Then the HTML contains "&lt;script&gt;" and no <script> element from that message

## AC-008-08 — Mobile-first targets
When the inbox page is rendered
Then it includes a viewport meta with width=device-width
And every button, link and input has a minimum target of 44×44 CSS px

## AC-008-09 — Bilingual UI
Given a tenant with locale es
When the inbox is opened with ?lang=en
Then all UI strings come from the EN dictionary
And without ?lang the strings come from the ES dictionary

## AC-008-10 — Meta rejects reply outside window
Given Meta rejects an owner reply
When the owner submits it
Then a localised error is shown and the message is not shown as sent

## AC-008-11 — Inbox shows logged conversation history
Given a handed_off conversation with a customer message, an owner echo and an owner inbox reply logged
When the conversation is opened
Then the three messages appear in timestamp order with their direction
