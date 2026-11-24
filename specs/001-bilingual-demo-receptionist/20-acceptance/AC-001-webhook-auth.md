# AC-001: Webhook authentication

## AC-001-06 — Valid signature is accepted
Given a configured shared secret
And a request body whose HMAC signature, computed with the secret, matches the
  request's signature header
When the webhook is authenticated
Then authentication passes
And the request proceeds

## AC-001-07 — Missing or invalid signature is rejected
Given a configured shared secret
And a request with a missing signature header, or a signature that does not
  match
When the webhook is authenticated
Then authentication fails with HTTP 401

## AC-001-08 — Unconfigured secret refuses everything
Given no shared secret is configured
When any webhook request is authenticated
Then authentication fails with HTTP 503
And no handler logic runs
