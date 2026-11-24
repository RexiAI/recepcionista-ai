# AC-001: Cost report

## AC-001-33 — Report counts calls and total minutes
Given several persisted calls with known durations
When the report is computed
Then it shows the number of calls and the sum of minutes

## AC-001-34 — Report totals cost and average cost per minute
Given persisted calls with known durations and costs
When the report is computed
Then total cost equals the sum of costs
And average cost per minute equals total cost divided by total minutes

## AC-001-35 — Report computes booking success rate
Given persisted calls, some booked and some not
When the report is computed
Then booking success rate equals booked calls divided by total calls

## AC-001-36 — Report is exposed over HTTP and CLI
Given computed report numbers
When the HTTP endpoint is queried and the CLI command is run
Then both return the same counts, minutes, cost, average, and success rate
