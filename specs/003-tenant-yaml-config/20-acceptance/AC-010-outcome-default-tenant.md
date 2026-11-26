# AC-010: Outcome endpoint uses default tenant

## AC-010-01 — Default tenant's owner is notified
Given tenants "default" (owner_phone "+13055550101") and "acme" (owner_phone "+13055550102")
When a valid request is posted to /v1/calls/c1/outcome
Then the response is 200 and the owner SMS is sent to "+13055550101"

## AC-010-02 — Missing default tenant returns 404
Given only tenant "acme" is loaded
When a valid request is posted to /v1/calls/c1/outcome
Then the response is 404 with code "UNKNOWN_TENANT"
