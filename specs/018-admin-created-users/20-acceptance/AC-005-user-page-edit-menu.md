# AC-005: User page edit menu and test send

## AC-018-26 — Page shows current menu
Given user U with menu body "Hola" and option label "Cita"
When GET U's page with its token
Then the form contains "Hola" and "Cita"

## AC-018-27 — Save valid menu persists
Given user U and valid CSRF + Origin
When POST save with body "Buenas" and labels for menu:cita "Pedir cita"
Then U's stored menu body is "Buenas" and the menu:cita label is "Pedir cita"

## AC-018-28 — Invalid save leaves menu unchanged
Given user U with body "Hola"
When POST save with body "  "
Then the status is 4xx
And U's stored body is still "Hola"

## AC-018-29 — Test send uses stored menu
Given user U with phone P and stored body "Buenas"
When POST test-send with valid CSRF + Origin
Then the gateway recorded a buttons message to P with body "Buenas" and U's options

## AC-018-30 — Save/test-send without CSRF rejected
Given user U
When POST save or test-send without a valid CSRF token
Then the status is 403
And nothing is persisted or sent

## AC-018-31 — Menu text is HTML-escaped
Given user U with body "<b>x</b>"
When GET U's page
Then the page contains "&lt;b&gt;x&lt;/b&gt;"
