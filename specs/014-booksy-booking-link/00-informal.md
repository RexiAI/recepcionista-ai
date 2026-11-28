# 014 — External booking link over WhatsApp

## Problem

Some tenants manage their agenda in an external booking platform (first case:
Booksy). Booksy has no public API and its terms protect its technical solutions,
so we will not reverse engineer, scrape, or log in to it. `calendar.provider`
keeps rejecting `booksy` (spec 004).

## What we want

When a tenant has an external booking link, the WhatsApp assistant must not offer
slots itself. It sends the customer the tenant's public booking link so the
customer books directly on that platform.

- New optional tenant config key: `booking_url` (public URL). No credentials of
  any kind.
- Validate at load time: must be an absolute `https://` URL with a host. Invalid
  value fails tenant loading with a clear error. No vendor host hardcoded in code
  (vendor-neutral rule from spec 012).
- If `booking_url` is set, the WhatsApp inbound booking flow (spec 007) and the
  missed-call follow-up (spec 006) reply with a short message in the tenant locale
  (es-ES and en-US) containing the link, and do not call the calendar provider.
- If `booking_url` is not set, behaviour is unchanged.
- Document the key in `config/tenants/example.yml`.

## Out of scope

- Any Booksy API call, scraping, login or credential storage.
- Confirming whether the customer actually booked on the external platform.
