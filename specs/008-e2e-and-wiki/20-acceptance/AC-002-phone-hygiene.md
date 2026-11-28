# AC-002: Phone-number hygiene

## AC-008-07 — Recipient phone absent from tracked files
Given `E2E_RECIPIENT_PHONE` is set to an E.164 number
When `test_s008_ac_008_07` scans every file in `git ls-files`
Then no file contains that number with or without the leading `+`

## AC-008-08 — Guard skips without the variable
Given `E2E_RECIPIENT_PHONE` is unset
When `test_s008_ac_008_07` runs
Then it is skipped with a reason naming `E2E_RECIPIENT_PHONE`

## AC-008-09 — Only placeholder phone literals in E2E code, wiki and workflow
Given files under `tests/e2e/`, `docs/wiki/` and `.github/workflows/ci-e2e.yml`
When they are scanned for `\+\d{8,15}`
Then every match starts with `+1305555` or `+3491000`
