# AC-007: Authorized changes to merged tests, fixtures and committed YAML

## AC-007-01 — Committed tenant files use 005 semantics
Given `config/tenants/default.yml` and `config/tenants/example.yml`
When validated with `TenantConfig`
Then both validate with `slots.display_format: preset:es`
And neither file contains a `%` directive in `display_format`

## AC-007-02 — max_options 15 rejected (rewrite of s006 test_ac_006_02_capped_at_ten_rows, ID kept)
Given the s006 tenant payload with `slots.max_options: 15`
When validated with `TenantConfig`
Then validation fails naming `slots.max_options`

## AC-007-03 — No strftime display formats remain in tests or config
When `grep -rnE 'display_format.*%|DISPLAY_FORMAT = ".*%' tests config` runs
Then it returns no match

## AC-007-04 — Property strategies within bounds
When `tests/property/test_whatsapp_properties.py` and `tests/property/test_tenant_properties.py` are read
Then every `max_options` strategy draws within 1..10
