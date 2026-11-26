# AC-006: Slot offer

## AC-006-01 — list of slots
Given tenant with staff "Ana","Luis", max_options 3, timezone "Europe/Madrid", and 5 available slots
When the customer taps "Ver citas"
Then send_list is called with 3 rows, the 3 earliest slots in ascending start order
And each row shows the staff name and the start rendered with slots.display_format in Europe/Madrid

## AC-006-02 — cap at 10 rows
Given max_options 15 and 20 available slots
When the customer taps "Ver citas"
Then send_list is called with 10 rows

## AC-006-03 — fewer slots than max
Given max_options 5 and 2 available slots
When the customer taps "Ver citas"
Then send_list is called with 2 rows

## AC-006-04 — no slots
Given no available slots within booking_horizon_days
When the customer taps "Ver citas"
Then send_text sends an apology that no slots are available
And send_list is not called

## AC-006-05 — calendar error
Given the calendar port returns Err with detail "upstream-xyz"
When the customer taps "Ver citas"
Then a generic apology text is sent that does not contain "upstream-xyz"
