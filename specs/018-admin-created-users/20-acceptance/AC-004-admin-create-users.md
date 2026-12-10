# AC-004: Admin page list and create users

## AC-018-19 — Admin page lists tenant users
Given an authenticated admin of "t1" and users "Ana" and "Luis" in "t1" and "Eva" in "t2"
When GET the admin page of "t1"
Then the page contains "Ana" and "Luis" and not "Eva"

## AC-018-20 — Create user sends default menu to phone
Given an authenticated admin of "t1" with valid CSRF token and same Origin
When POST create with name "Ana" and phone "+34600111222"
Then a user "Ana" exists in "t1"
And the in-memory gateway recorded one buttons message to "+34600111222" with the default body and option ids

## AC-018-21 — Missing CSRF rejected
Given an authenticated admin of "t1"
When POST create without a valid CSRF token
Then the status is 403
And no user is created and no message is sent

## AC-018-22 — Foreign Origin rejected
Given an authenticated admin of "t1" with valid CSRF token
When POST create with Origin "https://evil.example"
Then the status is 403
And no user is created

## AC-018-23 — Invalid input re-renders without creating
Given an authenticated admin of "t1"
When POST create with name "Ana" and phone "abc"
Then the status is 4xx
And no user is created and no message is sent

## AC-018-24 — Name is HTML-escaped
Given a user named "<script>x</script>" in "t1"
When GET the admin page of "t1"
Then the page contains "&lt;script&gt;" and not "<script>x</script>"

## AC-018-25 — Unauthenticated create rejected
Given no admin session
When POST create for "t1"
Then the response is the same rejection as existing admin routes
And no user is created
