# AC-002: Menu value object

## AC-018-07 — Valid menu with three options
Given body "Hola" and options menu:cita "Cita", menu:reserva "Reserva", menu:otro "Otro"
When the menu is built
Then the result is ok with 3 options in that order

## AC-018-08 — Empty body rejected
Given body "  " and option menu:cita "Cita"
When the menu is built
Then the result is error "empty_body"

## AC-018-09 — Zero options rejected
Given body "Hola" and no options
When the menu is built
Then the result is error "no_options"

## AC-018-10 — Four options rejected
Given body "Hola" and four options
When the menu is built
Then the result is error "too_many_options"

## AC-018-11 — Unknown action id rejected
Given body "Hola" and option "menu:pizza" "Pizza"
When the menu is built
Then the result is error "unknown_action"

## AC-018-12 — Duplicate action id rejected
Given body "Hola" and options menu:cita "A", menu:cita "B"
When the menu is built
Then the result is error "duplicate_action"

## AC-018-13 — Empty label rejected
Given body "Hola" and option menu:cita " "
When the menu is built
Then the result is error "empty_label"

## AC-018-14 — New user gets catalog default menu
Given the catalog menu body and options in message_catalog
When a user is created
Then the user's menu body and option ids/labels equal the catalog default
