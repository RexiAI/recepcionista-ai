# AC-003: User page token

## AC-018-15 — Only the hash is stored
Given a user is created and raw token T is returned
Then the stored page_token_sha256 equals sha256_hex(T)
And no stored column equals T

## AC-018-16 — Valid token opens the page
Given user U with raw token T
When GET the user page for U with token T
Then the status is 200

## AC-018-17 — Wrong or missing token is 404
Given user U with raw token T
When GET the user page for U with token "wrong" or no token
Then the status is 404

## AC-018-18 — Token cannot cross tenants
Given user U in tenant "t1" with token T
When GET the user page for U under tenant "t2" with token T
Then the status is 404
