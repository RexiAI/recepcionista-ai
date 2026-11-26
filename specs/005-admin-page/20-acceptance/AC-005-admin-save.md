# AC-005: Save settings to tenant YAML

## AC-005-01 — Valid save writes file, not running config
Given an authenticated session with valid CSRF token and Origin
When posting `max_options=8`, `display_format=preset:us`
Then the tenant file has `slots.max_options: 8` and `slots.display_format: preset:us`
And the in-memory `TenantConfig` still has the old values
And the response shows the restart notice (`en-US`: "Restart required for changes to take effect")

## AC-005-02 — Unedited keys and comments preserved
Given a tenant file with comments `# owner contact` above `owner_phone`
When a valid save changes `max_options`
Then every key other than the four editable ones equals its previous value
And the comment `# owner contact` is still present above `owner_phone`
And key order is unchanged

## AC-005-03 — Invalid value leaves file untouched
When posting `max_options=11`
Then response is 422 naming `max_options` and the file bytes are unchanged

## AC-005-04 — Invalid custom template rejected
When posting `display_format={staff} {hour}`
Then response is 422 `INVALID_TEMPLATE` and the file is unchanged

## AC-005-05 — ai_voice not allowed by plan
Given `plan.voice_minutes_per_month: 0`
When posting `contact_mode=ai_voice`
Then response is 422 naming `contact_mode` and the file is unchanged

## AC-005-06 — Non-editable field refused
When posting `owner_phone=+15550000000` or `admin.password_hash_env=X`
Then response is 400 `UNKNOWN_FIELD` and the file is unchanged

## AC-005-07 — Hiding all staff refused
When posting no `visible_staff[]`
Then response is 422 naming `staff` and the file is unchanged

## AC-005-08 — CSRF and Origin enforced
When posting without a CSRF token, with another session's token, or with a foreign `Origin`
Then each response is 403 and the file is unchanged

## AC-005-09 — Atomic write
Given the write to the temp file fails
When saving
Then the original file is intact and the response is 500 with a generic message

## AC-005-10 — Restart notice persists until restart
Given a successful save
When `GET /v1/admin/acme`
Then the page shows the saved file values and the restart notice

## AC-005-11 — Row title over limit refused
Given visible staff `Maximiliano`
When posting `display_format=preset:us`
Then response is 422 `ROW_TITLE_TOO_LONG` and the file is unchanged

## AC-005-12 — Making long-named staff visible refused
Given format `preset:us`, staff `Maximiliano` hidden
When posting `visible_staff[]` including Maximiliano's `provider_id`
Then response is 422 `ROW_TITLE_TOO_LONG` and the file is unchanged

## AC-005-13 — Errors in tenant language
Given tenant locale `es-ES`
When posting `max_options=11`
Then the error message is the `es` catalog entry
And for locale `en-US` the `en` entry is shown
