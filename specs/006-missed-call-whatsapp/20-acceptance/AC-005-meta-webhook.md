# AC-005: Meta webhook

## AC-005-01 — verification challenge
Given RECEPTIONIST_META_VERIFY_TOKEN "vt"
When GET /v1/webhooks/meta?hub.mode=subscribe&hub.verify_token=vt&hub.challenge=123
Then the response is 200 with body "123"

## AC-005-02 — wrong verify token
Given RECEPTIONIST_META_VERIFY_TOKEN "vt"
When GET with hub.verify_token "nope"
Then the response is 403

## AC-005-03 — verify token unset
Given RECEPTIONIST_META_VERIFY_TOKEN unset
When GET verification arrives
Then the response is 503

## AC-005-04 — invalid signature
Given a POST whose X-Hub-Signature-256 does not match the tenant app secret
When it arrives
Then the response is 403 and nothing is processed

## AC-005-05 — unknown phone_number_id
Given a correctly signed POST with metadata.phone_number_id not owned by any tenant
When it arrives
Then the response is 200, a log record names the id, and no message is sent

## AC-005-06 — duplicate delivery
Given a signed "Ver citas" button reply with wamid "w1" already processed
When the same payload is delivered again
Then no additional message is sent

## AC-005-07 — non-interactive message ignored
Given a signed POST with a plain text message
When it arrives
Then the response is 200 and no follow-up handler runs
