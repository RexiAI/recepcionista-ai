# AC-001: Schema extensions

## AC-001-01 — Valid admin block and display format accepted
Given a tenant file valid per spec 003 with `admin.password_hash_env: ACME_ADMIN_HASH` set in env and `slots.display_format: preset:es`
When the config is loaded
Then loading succeeds

## AC-001-02 — admin block optional
Given a tenant file valid per spec 003 without `admin`
When the config is loaded
Then loading succeeds and `admin` is None

## AC-001-03 — Staff visible defaults to true
Given staff `Juan` without `visible`
When the config is loaded
Then `Juan.visible` is true

## AC-001-04 — All staff hidden rejected
Given every staff member has `visible: false`
When the config is loaded
Then a `TenantConfigError` names `staff`

## AC-001-05 — max_options boundaries
Given `slots.max_options` of 1 and of 10
When the config is loaded
Then both load
And values 0 and 11 each fail naming `slots.max_options`

## AC-001-06 — Unknown preset rejected
Given `slots.display_format: preset:fr`
When the config is loaded
Then a `TenantConfigError` names `slots.display_format`

## AC-001-07 — Committed files still valid
Given `config/tenants/example.yml` and `default.yml`
When validated with `TenantConfig`
Then both validate

## AC-001-08 — admin env ref checked by loader
Given `admin.password_hash_env: ACME_ADMIN_HASH` and `ACME_ADMIN_HASH` unset
When the tenants directory is loaded
Then a `TenantConfigError` names the file, `admin.password_hash_env` and `ACME_ADMIN_HASH`

## AC-001-09 — strftime display_format rejected
Given `slots.display_format: "%d/%m %H:%M"`
When the config is loaded
Then a `TenantConfigError` names `slots.display_format`
