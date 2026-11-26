# AC-003: Admin authentication

## AC-003-01 — Correct password logs in
Given tenant `acme` whose `admin.password_hash_env` var holds the Argon2id hash of `s3cret`
When `POST /v1/admin/acme/login` with `password=s3cret`
Then response is 303 to `/v1/admin/acme`
And the session cookie has `HttpOnly`, `Secure`, `SameSite=Strict`

## AC-003-02 — Wrong password and unknown tenant indistinguishable
Given tenant `acme` with locale `en-US` (unknown tenants render in `en`)
When posting a wrong password to `/v1/admin/acme/login` and any password to `/v1/admin/nope/login`
Then both responses are 401 with identical bodies

## AC-003-03 — No session redirects to login
When `GET /v1/admin/acme` without a cookie, with a tampered cookie, or with a cookie older than 8 h
Then each response is 303 to `/v1/admin/acme/login`

## AC-003-04 — Cross-tenant session forbidden
Given a valid session for `acme`
When `GET /v1/admin/other`
Then response is 403

## AC-003-05 — Session secret missing fails closed
Given `RECEPTIONIST_ADMIN_SESSION_SECRET` unset
When the app starts
Then startup fails with an error naming that variable

## AC-003-06 — Login lockout
Given 5 failed logins for `acme` within 15 minutes
When a 6th attempt (even with the right password) is made
Then response is 429
And after the window passes a correct login succeeds

## AC-003-07 — Logout
Given a valid session
When `POST /v1/admin/acme/logout`
Then the cookie is cleared and `GET /v1/admin/acme` redirects to login

## AC-003-08 — Login page bilingual
Given tenant locale `es-ES`
When `GET /v1/admin/acme/login` and a wrong-password `POST`
Then the form labels and the 401 error use the `es` catalog

## AC-003-09 — Tenant without admin block has no admin page
Given tenant `acme` with locale `en-US` and tenant `noadm` (locale `en-US`) without an `admin` block
When posting any password to `/v1/admin/noadm/login`
Then response is 401 with a body identical to a wrong-password response for `acme`
