# AC-002: Slot display format

Sample slot: 2026-11-10 10:30 in tenant timezone, staff `Juan`.

## AC-002-01 — ES preset
When formatted with `preset:es`
Then the result is `Juan 10:30 10/11/2026`

## AC-002-02 — US preset
When formatted with `preset:us`
Then the result is `Juan 10:30 AM 11/10/2026`

## AC-002-03 — US preset afternoon
Given the slot starts at 14:05
When formatted with `preset:us`
Then the result is `Juan 2:05 PM 11/10/2026`

## AC-002-04 — ISO preset
When formatted with `preset:iso`
Then the result is `Juan 2026-11-10 10:30`

## AC-002-05 — MX/AR preset
When formatted with `preset:mx_ar`
Then the result is `Juan 10:30 hs 10/11/2026`

## AC-002-06 — Custom template with weekday
Given locale `es-ES` and template `{weekday} {date} {time} con {staff}`
When formatted
Then the result is `martes 10/11/2026 10:30 con Juan`

## AC-002-07 — Unknown placeholder rejected
Given template `{staff} {hour}`
When validated
Then the error is `INVALID_TEMPLATE`

## AC-002-08 — Template without {time} rejected
Given template `{staff} {date}`
When validated
Then the error is `INVALID_TEMPLATE`

## AC-002-09 — Empty or unbalanced template rejected
Given templates `   ` and `{staff {time}`
When validated
Then each error is `INVALID_TEMPLATE`

## AC-002-10 — Length boundary
Given a valid template of 100 chars and one of 101 chars
When validated
Then the 100-char template passes and the 101-char one fails `INVALID_TEMPLATE`

## AC-002-11 — Rendered in tenant timezone
Given tenant timezone `Europe/Madrid` and slot `2026-11-10T09:30Z`
When formatted with `preset:iso`
Then the result is `Juan 2026-11-10 10:30`

## AC-002-12 — Preview endpoint
Given an authenticated session for tenant `acme` (timezone `Europe/Madrid`, first visible staff `Juan`)
When `GET /v1/admin/acme/preview?format=preset:us`
Then response is 200 `text/plain` with body exactly `Juan 10:30 AM 11/10/2026`
And `GET /v1/admin/acme/preview?format={bad}` returns 422 `INVALID_TEMPLATE`

## AC-002-13 — Row title within limit
Given visible staff `Juan` and format `preset:us`
When `check_row_title` runs
Then it passes (longest rendering `Juan 12:30 PM 11/15/2026`, 24 chars)

## AC-002-14 — Row title over limit
Given visible staff `Maximiliano` and format `preset:us`
When `check_row_title` runs
Then it fails `ROW_TITLE_TOO_LONG` naming `Maximiliano 12:30 PM 11/15/2026`

## AC-002-15 — Hidden staff ignored by limit check
Given staff `Juan` visible and `Maximiliano` hidden, format `preset:us`
When `check_row_title` runs
Then it passes

## AC-002-16 — Preview over limit
Given first visible staff `Maximiliano`
When `GET /v1/admin/acme/preview?format=preset:us`
Then response is 422 `ROW_TITLE_TOO_LONG`
