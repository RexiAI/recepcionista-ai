# AC-002: Inbound message classification

## AC-002-01 — Unknown phone_number_id is ignored
Given a validly signed webhook whose phone_number_id matches no tenant
When it is processed
Then the response is 200
And no message is sent

## AC-002-02 — Owner echo is not customer input
Given a tenant conversation in state idle
And a validly signed smb_message_echoes webhook from the owner's app
When it is processed
Then no bot message is sent
And the conversation state is still idle

## AC-002-03 — Status updates produce no reply
Given a validly signed webhook containing only statuses
When it is processed
Then no message is sent

## AC-002-04 — Duplicate message id produces one reply
Given a customer message with id "wamid.X" was already processed
When the same message id is delivered again
Then no additional message is sent
