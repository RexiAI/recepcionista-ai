# AC-001: Webhook signature verification

## AC-001-01 — Valid signature is accepted
Given RECEPTIONIST_META_APP_SECRET is configured
And a webhook body signed with that secret over the raw body in X-Hub-Signature-256
When the webhook is POSTed
Then the response is 200
And the payload is dispatched

## AC-001-02 — Mismatched signature is rejected
Given RECEPTIONIST_META_APP_SECRET is configured
And a webhook body whose X-Hub-Signature-256 was computed with a different secret
When the webhook is POSTed
Then the response is 401
And no message is sent and no tenant lookup occurs

## AC-001-03 — Missing header is rejected
Given RECEPTIONIST_META_APP_SECRET is configured
And a webhook body with no X-Hub-Signature-256 header
When the webhook is POSTed
Then the response is 401

## AC-001-04 — Malformed header is rejected
Given RECEPTIONIST_META_APP_SECRET is configured
And X-Hub-Signature-256 is "md5=abc"
When the webhook is POSTed
Then the response is 401

## AC-001-05 — Unconfigured secret fails closed
Given RECEPTIONIST_META_APP_SECRET is unset
When any webhook is POSTed
Then the response is 503
And the payload is not processed

## AC-001-06 — Signature checked before tenant lookup
Given RECEPTIONIST_META_APP_SECRET is configured
And a body with an invalid signature whose phone_number_id matches no tenant
When the webhook is POSTed
Then the response is 401 (not the unknown-tenant 200)

## AC-001-07 — Signature checked before JSON parsing
Given RECEPTIONIST_META_APP_SECRET is configured
And a body that is not valid JSON with an invalid signature
When the webhook is POSTed
Then the response is 401

## AC-001-08 — One global secret serves all tenants
Given two tenants with different phone_number_id and no per-tenant secret
And each body signed with RECEPTIONIST_META_APP_SECRET
When both webhooks are POSTed
Then both responses are 200 and each is dispatched to its tenant

## AC-001-09 — Signature over raw bytes, not re-serialised JSON
Given a body with extra whitespace signed over its exact raw bytes
When the webhook is POSTed
Then the response is 200

## AC-001-10 — Empty secret fails closed
Given RECEPTIONIST_META_APP_SECRET is set to ""
When any webhook is POSTed
Then the response is 503
