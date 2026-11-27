# AC-012 (Task 3): Repo-wide vendor-name scan

## AC-012-11 — Repo configuration and ops docs are vendor-neutral
Given `app/core/config.py`, all files under `config/`, `.env.example`, `.kamal/secrets`, `docs/operations/*.md`
When `vendor_violations` scans them
Then the result is `[]`

## AC-012-12 — Calendar vendor words are detected
Given a file containing `CALCOM_API_KEY_X` and another containing `CALENDLY_PAT_X`
When `vendor_violations` scans them
Then both names are reported

## AC-012-13 — Lowercase provider identifiers and route paths are not flagged
Given a file containing `provider: calcom`, `provider: meta_cloud` and `/v1/webhooks/meta`
When `vendor_violations` scans it
Then the result is `[]`
