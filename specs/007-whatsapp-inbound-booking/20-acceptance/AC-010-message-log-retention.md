# AC-010: Message-log retention

## AC-010-01 — Default retention is 90 days
Given RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS is unset
When the application starts
Then the retention is 90 days

## AC-010-02 — Entry older than retention is purged
Given retention 90 days and an entry 90 days and 1 second old
When the purge runs
Then the entry is deleted

## AC-010-03 — Entry at the boundary is kept
Given retention 90 days and an entry exactly 90 days minus 1 second old
When the purge runs
Then the entry is kept

## AC-010-04 — Out-of-range retention rejected
Given RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS is 0
When the application starts
Then startup fails with an error naming RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS

## AC-010-05 — Retention above max rejected
Given RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS is 366
When the application starts
Then startup fails with an error naming RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS

## AC-010-06 — Purge does not change conversation state
Given a handed_off conversation whose only log entries are purged
When the purge runs
Then the conversation state is still handed_off

## AC-010-07 — Purge runs at startup
Given an entry older than retention exists before start
When the application starts
Then the entry is deleted
