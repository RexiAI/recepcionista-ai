# AC-012 (Task 4): Documentation updated

## AC-012-14 — Env var reference lists new names
Given `docs/operations/puesta-en-marcha.md` section "Variables de entorno"
When read
Then it lists `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` and `RECEPTIONIST_MESSAGING_APP_SECRET` with `MESSAGING_NOT_CONFIGURED`

## AC-012-15 — Breaking changes record spec 012
Given section "Cambios incompatibles"
When read
Then it has rows with spec `012` naming `RECEPTIONIST_MESSAGING_VERIFY_TOKEN`, `RECEPTIONIST_MESSAGING_APP_SECRET` and `MESSAGING_NOT_CONFIGURED`

## AC-012-16 — Client data guide uses role-based example names
Given `docs/operations/datos-del-cliente.md`
When read
Then it contains `CALENDAR_API_KEY_PELUQUERIA_LOLA`, `MESSAGING_ACCESS_TOKEN_PELUQUERIA_LOLA`, `CALENDAR_API_KEY_ACME`
And none of `CALCOM_API_KEY_`, `META_TOKEN_`

## AC-012-17 — Old names absent repo-wide outside history
Given all tracked files except `docs/changes/**`, `docs/research/**`, `specs/**`
When searched for `RECEPTIONIST_META_` and `META_NOT_CONFIGURED`
Then there are no matches
