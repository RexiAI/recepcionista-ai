# AC-007: Handoff transport and coexistence fallback

## AC-007-01 — Default transport is web_inbox
Given a tenant config without a handoff section
When it is loaded
Then handoff.transport is web_inbox

## AC-007-02 — Invalid transport is rejected
Given handoff.transport "sms"
When the config is loaded
Then a validation error names handoff.transport

## AC-007-03 — Region gate falls back to web_inbox
Given handoff.transport coexistence_app
When coexistence onboarding fails with Meta error 3441042
Then the effective transport is web_inbox
And error 3441042 and its timestamp are recorded

## AC-007-04 — Ineligible number falls back to web_inbox
Given handoff.transport coexistence_app
When coexistence onboarding fails with Meta error 3441045
Then the effective transport is web_inbox

## AC-007-05 — Unknown onboarding error also falls back
Given handoff.transport coexistence_app
When coexistence onboarding fails with an unlisted error code
Then the effective transport is web_inbox and the code is recorded

## AC-007-06 — Successful coexistence keeps coexistence_app
Given handoff.transport coexistence_app
When coexistence onboarding succeeds
Then the effective transport is coexistence_app

## AC-007-07 — Web inbox configured ignores onboarding result
Given handoff.transport web_inbox
When the transport function receives any onboarding result
Then the effective transport is web_inbox
