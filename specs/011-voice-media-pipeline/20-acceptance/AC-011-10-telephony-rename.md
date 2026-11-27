# Task 10 — Rename spec-006 telephony names

## AC-011-43 — Setting read from the new env var
Given env `RECEPTIONIST_TELEPHONY_AUTH_TOKEN` = "tok"
When `Settings` is loaded
Then `settings.telephony_auth_token` is "tok"

## AC-011-44 — Old env var no longer read
Given only `RECEPTIONIST_TWILIO_AUTH_TOKEN` = "tok" is set
When `Settings` is loaded
Then `telephony_auth_token` is None and `Settings` has no attribute `twilio_auth_token`

## AC-011-45 — Unconfigured webhook returns the new error code
Given `telephony_auth_token` is unset
When a Twilio webhook that needs the global token is posted
Then the response is 503 with error code `TELEPHONY_NOT_CONFIGURED`

## AC-011-46 — Signature still verified with the renamed setting
Given `telephony_auth_token` = "tok" and a request signed with "tok"
When posted to the Twilio voice webhook for a non-AI tenant
Then it is accepted (200); signed with another token ⇒ 403

## AC-011-47 — Old names gone from config and docs
Given `app/`, `config/`, `tests/`, `README.md`, `.env.example`, `docs/` excluding `docs/changes/` and `docs/research/`
When grepped for `RECEPTIONIST_TWILIO_AUTH_TOKEN`, `TWILIO_NOT_CONFIGURED`, `twilio_auth_token`
Then there is no match
And `.env.example` and `config/tenants/example.yml` mention `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`
