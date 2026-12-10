# AC-001: TenantUser record and store

## AC-018-01 — Create a valid user
Given an empty store for tenant "t1"
When a user is created with name "Ana" and phone "+34600111222"
Then the result is ok
And listing tenant "t1" returns one user named "Ana" with phone "+34600111222"

## AC-018-02 — Blank name rejected
Given an empty store for tenant "t1"
When a user is created with name "   " and phone "+34600111222"
Then the result is error "empty_name"
And tenant "t1" has no users

## AC-018-03 — Invalid phone rejected
Given an empty store for tenant "t1"
When a user is created with name "Ana" and phone "600111222"
Then the result is an invalid-phone error
And tenant "t1" has no users

## AC-018-04 — Duplicate phone in same tenant rejected
Given tenant "t1" has a user with phone "+34600111222"
When another user is created in "t1" with phone "+34600111222"
Then the result is error "duplicate_phone"

## AC-018-05 — Same phone allowed in another tenant
Given tenant "t1" has a user with phone "+34600111222"
When a user is created in "t2" with phone "+34600111222"
Then the result is ok
And listing "t1" returns only the "t1" user

## AC-018-06 — Users persist without restart or YAML change
Given a user created in tenant "t1" against db file D
When a new store instance is opened on D
Then listing "t1" returns that user
And the tenant YAML file content is unchanged
