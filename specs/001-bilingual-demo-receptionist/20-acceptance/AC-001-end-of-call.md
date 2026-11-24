# AC-001: End-of-call handler

## AC-001-31 — End of call persists the log and sends one SMS
Given a normalized end-of-call event
When the end-of-call handler runs
Then one CallLog is persisted
And exactly one owner SMS is sent

## AC-001-32 — SMS failure does not lose the log
Given an SMS port that fails to deliver
When the end-of-call handler runs
Then the CallLog is still persisted
And the SMS error is surfaced without crashing
