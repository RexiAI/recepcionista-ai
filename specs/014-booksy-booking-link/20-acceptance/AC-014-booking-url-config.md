# AC-014: `booking_url` tenant config key

Task 1 of `10-tasks.md`.

## AC-014-01 — A valid https booking URL loads
Given a valid tenant mapping with `booking_url` set to `https://example.com/book/acme`
When `TenantConfig` validates the mapping
Then validation succeeds
And `config.booking_url` is `https://example.com/book/acme`

## AC-014-02 — An http URL is rejected
Given a valid tenant mapping with `booking_url` set to `http://example.com/book/acme`
When `TenantConfig` validates the mapping
Then validation fails
And the failing key is `booking_url`

## AC-014-03 — A relative value is rejected
Given a valid tenant mapping with `booking_url` set to `example.com/book/acme`
When `TenantConfig` validates the mapping
Then validation fails
And the failing key is `booking_url`

## AC-014-04 — An https URL without a host is rejected
Given a valid tenant mapping with `booking_url` set to `https://`
When `TenantConfig` validates the mapping
Then validation fails
And the failing key is `booking_url`

## AC-014-05 — The empty string is rejected
Given a valid tenant mapping with `booking_url` set to ``
When `TenantConfig` validates the mapping
Then validation fails
And the failing key is `booking_url`

## AC-014-06 — The key is optional
Given a valid tenant mapping with no `booking_url` key
When `TenantConfig` validates the mapping
Then validation succeeds
And `config.booking_url` is `None`

## AC-014-07 — Any https host is accepted
Given a first valid tenant mapping with `booking_url` set to `https://booksy.com/b/acme`
And a second valid tenant mapping with `booking_url` set to `https://agenda.example.net/acme`
When both mappings are validated
Then both validations succeed
And each `config.booking_url` equals the value it was given
And the validator module contains no host allowlist or denylist

## AC-014-08 — booksy is still not a calendar provider
Given a valid tenant mapping with `booking_url` set to `https://example.com/book/acme`
And `calendar.provider` set to `booksy`
When `TenantConfig` validates the mapping
Then validation fails
And the failing key is `calendar.provider`

## AC-014-09 — An invalid value fails tenant loading
Given a tenant file whose `booking_url` is `http://example.com/book/acme`
When tenants are loaded from that directory
Then a `TenantConfigError` is raised
And its message names the file and `booking_url`

## AC-014-10 — example.yml documents booking_url
Given `config/tenants/example.yml`
When its text is read
Then it contains a line documenting `booking_url`
And the documented example value starts with `https://`
And it states that the key holds no credentials
