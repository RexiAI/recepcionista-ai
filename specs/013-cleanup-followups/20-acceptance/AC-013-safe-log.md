# AC-013 (Task 3): Sanitize logged phone_number_id

## AC-013-08 — control characters neutralized
Given the value `"123\r\nFAKE LOG\x1b[0m"`
When `safe_log_value` is applied
Then the result is `"123??FAKE LOG?[0m"`

## AC-013-09 — length capped at 64
Given a 100-character value of `"9"`
When `safe_log_value` is applied
Then the result is 64 `"9"` followed by `"…"`

## AC-013-10 — boundary: exactly 64 untouched
Given a 64-character printable value
When `safe_log_value` is applied
Then the result equals the input

## AC-013-11 — empty value
Given `""`
When `safe_log_value` is applied
Then the result is `""`

## AC-013-12 — unknown id logged safely
Given a signature-valid Meta webhook whose `phone_number_id` is `"999\nINJECTED"` and matches no tenant
When it is POSTed
Then the response is 200
And the warning log record contains `"999?INJECTED"` and no newline

## AC-013-13 — property: output never has control chars and is bounded
Given any string
When `safe_log_value` is applied
Then no character of the result has category `Cc` and its length ≤ 65
