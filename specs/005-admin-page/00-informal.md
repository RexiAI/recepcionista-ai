# 005 — Tenant admin page

## Why
The tenant (business owner) must configure how slots are presented without editing YAML by hand.

## What
- Authenticated admin web page per tenant.
- Configure: number of slot options shown (`max_options`, WhatsApp list limit is 10 rows),
  slot display format, staff shown, contact_mode (read-only if plan doesn't allow `ai_voice`).
- Slot display format: pick from a preset list per country, plus custom template.
  Presets e.g. ES `Juan 10:30 10/11/2026`, US `Juan 10:30 AM 11/10/2026`,
  ISO `Juan 2026-11-10 10:30`, MX/AR `Juan 10:30 hs 10/11/2026`. Placeholders: `{staff} {time} {date} {weekday}`.
- Persistence: writes the tenant YAML (validated) — changes apply on next restart (startup-only load, per 003).
  Show "restart required" notice.
- No secrets editable from UI.

## Open
Auth mechanism for admin (magic link vs password) — choose simplest secure option.

## Decisions (human, 2026-11-25 "todo ok")
- D1 password per tenant (Argon2id hash via env ref) + signed session cookie; D2 `staff[].visible`; D3 `preset:<id>` or custom template — approved.
- Rendered slot text longer than WhatsApp list row title limit (24 chars, verify) ⇒ format cannot be saved, with error.
- Use `ruamel.yaml` round-trip to keep YAML comments.
- Lockout 5 failures/15 min, session 8 h — approved.
- UI mobile-first: touch targets ≥44px; all labels and errors in Spanish and English (tenant locale).

## Decisions (human, 2026-11-26, after specs 003/004/006/007 merged)
- Option A: `slots.display_format` uses 005 semantics only (`preset:<id>` or `{staff} {time} {date} {weekday}` template);
  strftime values are no longer accepted. Spec 006's slot offer and booking confirmation render via `format_slot`
  (staff name in the row title, ≤24 chars). Human authorizes rewriting the merged spec-006/003 tests, property tests,
  fixtures and committed YAML (default.yml, example.yml) that use strftime formats or assert the old titles/descriptions;
  scenario IDs kept; every changed assertion listed in the PR body (docs/TESTING.md §Tests That Encode a Defect).
- `slots.max_options` bounded 1–10 in the YAML schema. The merged s006 test `test_ac_006_02_capped_at_ten_rows`
  (max_options 15) is rewritten to assert 15 is rejected by the schema (ID kept); property tests draw within 1–10.
- `admin` block is OPTIONAL: a tenant without it has no admin page (login for it ⇒ same 401 as unknown tenant).
  When present, `admin.password_hash_env` participates in the loader's env-ref check.
- All new routes under `/v1`. Reuse 007 inbox CSRF/escaping/ES-EN catalog patterns.
