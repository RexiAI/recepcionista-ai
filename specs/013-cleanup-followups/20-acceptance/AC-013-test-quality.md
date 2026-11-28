# AC-013 (Task 5): Test-quality items

## AC-013-17 — logout expires the session cookie
Given a logged-in admin for tenant `acme`
When POST `/v1/admin/acme/logout` with a same-origin Origin
Then the response is 303
And its `set-cookie` header names the admin session cookie with `Max-Age=0` or a past `expires`
And a following GET `/v1/admin/acme` redirects to login

## AC-013-18 — CSRF rejects non-ASCII tokens
Given the issued CSRF token for a session
When `valid_csrf` receives a non-ASCII value such as `"tökén-ñ"`
Then it returns False without raising

## AC-013-19 — s010 test names carry no phantom scenario IDs
Given `tests/`
When grepped for `def test_s010_ac_001_03|def test_s010_ac_004_03`
Then there are no matches
And `test_s010_slow_ttft_documents_the_groq_option` and `test_s010_no_provider_branching_in_selection` exist
