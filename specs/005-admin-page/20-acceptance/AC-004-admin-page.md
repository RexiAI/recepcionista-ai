# AC-004: Admin settings page

## AC-004-01 — Current values rendered
Given an authenticated `acme` session and file values `max_options: 5`, `display_format: preset:es`, staff Juan visible, Ana hidden
When `GET /v1/admin/acme`
Then the page shows 5, preset `es` selected, Juan checked, Ana unchecked, and the current `contact_mode`

## AC-004-02 — contact_mode read-only without voice minutes
Given `plan.voice_minutes_per_month: 0`
When the page renders
Then the `contact_mode` control is disabled and offers no `ai_voice` option

## AC-004-03 — contact_mode editable with voice plan
Given `plan.voice_minutes_per_month: 90` and a `voice` section
When the page renders
Then `contact_mode` is enabled with options `ai_voice` and `whatsapp_followup`

## AC-004-04 — No secrets or routing keys exposed
When the page renders
Then the HTML contains no `*_env` name or value, no `admin`, `plan`, phone number, `phone_number_id`, provider, or editable `tenant_id` field

## AC-004-05 — Staff names escaped
Given a staff name `<b>X</b>`
When the page renders
Then it appears as `&lt;b&gt;X&lt;/b&gt;`

## AC-004-06 — Touch targets ≥44px
When the login and settings pages render
Then they include viewport meta `width=device-width, initial-scale=1`
And the shared stylesheet sets `min-height: 44px` and `min-width: 44px` on input, select, button, a, and checkbox labels
And no element has an inline `style` attribute

## AC-004-07 — Spanish UI
Given tenant locale `es-ES`
When the settings page renders
Then labels and the restart notice use the `es` catalog (e.g. "Reinicio necesario para aplicar los cambios")

## AC-004-08 — English fallback
Given tenant locale `en-US` (or any non-`es` locale)
When the page renders
Then the `en` catalog is used

## AC-004-09 — Catalog parity
When the `es` and `en` message catalogs are compared
Then their key sets are identical
