# Booking & Messaging Providers — Research Notes

Researched 2026-11-25. Every claim carries a URL. Claims marked **[unverified]** were
not confirmed against a primary source in this pass and must be checked before they
drive a design decision.

Scope: (1) Booksy, (2) Cal.com self-hosted, (3) Calendly API v2, (4) WhatsApp
Cloud API vs Twilio for an SMB SaaS in Spain / LatAm / US.

---

## 1. Booksy

### Public / partner API?

**No public, self-serve API.** There is a partner-gated *alpha* API; an SMB owner
cannot create keys.

Evidence:

- `developers.booksy.com` and `api.booksy.com` both serve the consumer web app
  shell, not a developer portal — fetching either returns the consumer SPA
  (`<title>Booksy - estilistas, peluqueros, esteticistas... ¡reserve online!</title>`),
  and `api.booksy.com/docs` does the same. There is no login page, no key creation,
  no docs index.
- `alpha.docs.booksy.net` exists and returns **HTTP 401** to an unauthenticated
  request — an auth-gated docs host, consistent with partner-only access.
- `https://booksy.com/robots.txt` ends with `#tech misc` / `Disallow: /api/`,
  i.e. Booksy treats its API surface as non-public.
- Independent 2026 write-up (Cotlet, a vendor selling a Booksy integration, so
  read with that bias): "Booksy has an API, but it is for partners only. A
  barbershop or salon owner cannot get API keys from Booksy Biz, there is no
  Zapier app and no n8n node" — https://dev.to/cotletdev/does-booksy-have-an-api-in-2026-what-a-shop-owner-can-actually-connect-to-chatgpt-15n4
- Third-party API profiles describe a "Booksy Public API", partner-facing REST,
  JSON, versioned via `Accept: application/json; version=0.3`, RSA key pairs with
  separate sandbox and production keys:
  - https://apis.io/apis/booksy/booksy-public-api/ (aggregator profile, **[unverified]** as to accuracy)
  - https://supergood.ai/api-report-card/booksy — "documented at
    alpha.docs.booksy.net with OAuth2 and JWT auth, but it is alpha status and
    partner-gated; unauthenticated visitors hit 401s" (grade D+).

### Access, cost, sandbox

- Access route: commercial partnership / BD contact. No published application
  form, no published pricing, no public sandbox signup. **[unverified]** whether a
  sandbox key is obtainable without a signed partnership — the apis.io profile
  claims sandbox + production key pairs exist for approved partners.
- Cost: unknown / not published.

### Unofficial approaches and ToS risk

Existing unofficial routes, all of which sign in as the merchant and drive the web
app or scrape it:

- MCP server that drives a cloud browser session logged into Booksy Biz —
  https://github.com/cotletdev/booksy-api-mcp-server (hosted variant at cotlet.dev).
- Commercial scraping API with 6 Booksy endpoints — https://crawlora.net/docs/booksy
- Older reverse-engineered client — https://github.com/sallar/booksy-api

Risk:

- `robots.txt` disallows `/api/` and `/biz-app/`, which is a clear signal against
  automated access; consumer terms are arbitration-bound per a third-party ToS
  summary (https://cleartos.com/c/booksy). The specific anti-scraping /
  anti-automation clauses in Booksy's own terms are **[unverified]** — the terms
  body on `biz.booksy.com/privacy-policy#terms-of-service` is injected by JS
  ("Loading Terms of service...") and could not be read statically.
- Practical exposure for an SMB SaaS: merchant account suspension, no SLA, silent
  breakage on any front-end change, credential custody of the merchant's password.
- **Verdict: do not build a product on Booksy.** Treat it as a competitor
  integration only, behind a per-merchant feature flag, or skip it.

---

## 2. Cal.com self-hosted (`calcom/cal.com` → now `calcom/cal.diy`)

### The repo changed. Read this first.

`https://raw.githubusercontent.com/calcom/cal.com/main/README.md` no longer
describes Cal.com. It welcomes you to **Cal.diy**, "the community-driven,
fully open-source scheduling platform — a fork of Cal.com with all
enterprise/commercial code removed", MIT-licensed, with the banner:

> Use at your own risk. Cal.diy is the open source community edition of Cal.com
> and it is intended for users who want to self-host their own Cal.diy instance.
> **It is strictly recommended for personal, non-production use.** […] For any
> commercial and enterprise-ready scheduling infrastructure, use Cal.com, not
> Cal.diy; hosted by us or get invited to on-prem enterprise access.

So: self-hostable ≠ commercially supported. For a SaaS you would be shipping on a
project whose own maintainers say "personal, non-production".

Feature delta that matters for a multi-tenant product
(https://cal.diy/): Teams ❌, Organizations ❌, Managed/team event types ❌,
Workflows/Automations ❌, Routing forms ❌, Insights ❌, SAML SSO ❌, admin panel ❌,
API v1 ❌. Present: Event types, availability schedules, buffers, booking limits,
calendar sync (Google/Outlook/CalDAV/ICS), webhooks, embed, **API v2 ✅, API keys ✅,
Platform/OAuth clients ✅**.

### Vercel deployment

Official cal.diy guide: https://www.cal.diy/deployments/vercel

- **Vercel Pro is required**: "Currently Vercel Pro Plan is required to be able to
  Deploy this application with Vercel, due to limitations on the number of
  serverless functions on the free plan." (Same text appears in the older mirror
  https://github.com/mycurelabs/calcom.)
- **Postgres required**, hosted elsewhere (Supabase free tier or Heroku suggested
  by the doc).
- Env: copy `apps/web/.env.example` → `.env`; generate `NEXTAUTH_SECRET`
  (`openssl rand -base64 32`) and `CALENDSO_ENCRYPTION_KEY`
  (`openssl rand -base64 24`) — https://raw.githubusercontent.com/calcom/cal.com/main/README.md
- Vercel project settings: root directory `apps/web`, build command override
  `cd ../.. && yarn build --include-dependencies --no-deps`, env vars set in the
  dashboard, then `yarn workspace @calcom/prisma db-deploy` for schema.
- Seeding a first user is manual (Prisma Studio, bcrypt-hashed password).
- Practical caveats: Prisma + serverless connection pooling is the usual failure
  mode (Supabase pooler / PgBouncer needed) **[unverified — not stated in the docs]**;
  background jobs (reminders, webhook retries) are cron-driven and do not map
  cleanly to Vercel Hobby.

Other deployment targets the project documents instead of Vercel: Docker, AWS,
Azure, GCP, Render, Railway, Northflank, Elestio — https://cal.diy/

### API v2: self-hosted vs cloud

- API v2 ships in cal.diy (**API v2 (REST) ✅**, API keys ✅, Platform/OAuth clients ✅
  — https://cal.diy/).
- Auth: `Authorization: Bearer <api key>`; keys prefixed `cal_` (test) and
  `cal_live_` (live) — https://cal.com/docs/api-reference/v2/introduction
- Rate limit: **120 req/min** per API key by default; 200/min on request; higher
  (e.g. 800/min) may incur extra charges.
- Endpoints that directly serve a booking assistant: `POST /v2/bookings` (regular,
  recurring and instant bookings) —
  https://cal.com/docs/api-reference/v2/bookings/create-a-booking.md — plus
  `GET /v2/slots/...` (available time slots for an event type) and cancel/reschedule.
- Plan gating on cloud: Teams/Orgs-prefixed endpoints require the corresponding
  plan, and the **Platform** product is closed to new signups as of 15 Dec 2025
  (migrating to coss.com Scheduling) — https://cal.com/docs/api-reference/v2/introduction
- Cloud free tier: 1 user, unlimited links/calendars, 100+ integrations; the
  pricing table lists **"Custom APIs" under Teams ($12/user/mo)** and "Additional
  APIs" under Organizations — https://cal.com/pricing. Whether a free cloud account
  can use core v2 endpoints is therefore **not contractually stated**; treat free-tier
  cloud API access as **[unverified]** (the docs describe API keys without naming a
  plan gate, while the pricing table implies one).

---

## 3. Calendly API v2

### Can bookings be created via the API? Yes — Scheduling API.

`POST https://api.calendly.com/invitees` — "Creates a new booking for an event
invitee. Use this endpoint to book an invitee directly from your app without
redirects, iframes, or Calendly-hosted UI."
Body: `event_type` (required), `start_time` (UTC, required), `invitee`
(required), optional `location`, `questions_and_answers`, `tracking`,
`event_guests` (max 10). Scope `scheduled_events:write`, OAuth or PAT.
201 returns the Invitee resource. Known 400s include "Event types that require
payment cannot be scheduled via the API."
— https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-event-invitee.md

### Which plan is required? All plans, including Free.

Calendly's own help article (updated 2026-11-04): "Developers can make GET and POST
requests to API endpoints on behalf of a Calendly user on any subscription plan.
Webhooks and the Scheduling API are also available on all Calendly plans, including
Free. Free plans are subject to API rate limits." Only three endpoints are
Enterprise-only: list activity entry logs, delete invitee data, delete scheduled
event data.
— https://calendly.com/help/calendly-api-overview

This supersedes the older community statement that app developers must be on a paid
plan (https://community.calendly.com/api-webhook-help-61/scheduling-api-now-available-4825)
— that restriction has been relaxed.

### Free plan limits

Free = **one event type, one calendar connection, one-on-one scheduling**
— https://www.calendly.com/pricing

Practical consequence: an SMB with several staff or several services cannot run on
Free, so a per-tenant Calendly integration either needs each tenant on a paid plan
(scheduling a specific `event_type` per service) or one Calendly account per
service, which does not scale past one.

---

## 4. WhatsApp: Meta Cloud API vs Twilio

### Pricing model (2026)

- **Per delivered message** since 2025-07-01 (was per 24h conversation). Charged
  only on *delivery*, only for business→user messages; user→business is free. Rate
  = f(category, recipient country calling code).
- Five categories: **marketing, utility, authentication, service, Meta Business
  Agent**. A message has exactly one category and therefore at most one charge.
- Non-template messages (text, image, …) can only be sent inside an open
  **24-hour customer service window** (CSW), which resets on each user message.
  Templates are the only way to reach a user outside the CSW.
- Free entry point (FEP): reply inside the CSW to a click-to-WhatsApp ad from
  Android/iOS → the reply is free and opens a window of up to **7 days** in which
  marketing/utility/authentication/service are all free.
- **1,000 free service messages per business phone number per month**, no rollover;
  service messages became chargeable again from 2026-10-01 (1,001st onward).
- Volume tiers exist for **utility and authentication only**.
- Pricing may change only on Jan 1 / Apr 1 / Jul 1 / Oct 1, with 1-month notice for
  rate-card updates, 3 months for a pricing add-on, 6 months for a model change.
- **Meta Business Agent** (AI replies on Meta's platform): one global rate of
  **$2.00 / 1M tokens**, ~20k–25k tokens per message ≈ **4–5 US cents per message**;
  no volume tiers, no free tier. Relevant if a "receptionist" reply is generated by
  Meta's agent rather than your own LLM.
— https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing

### Rates that matter for Spain / LatAm / US

Meta's USD list rates as published by Twilio on its WhatsApp pricing page
(`data-*-rates` per country, read 2026-11-25),
https://www.twilio.com/en-us/whatsapp/pricing — USD per delivered message:

| Market | Utility | Authentication | Service | Marketing |
|---|---|---|---|---|
| Spain (ES) | 0.0200 | 0.0200 | 0.0200 | 0.0707 |
| United States (US) | 0.0034 | 0.0034 | 0.0034 | not offered in Twilio's table (`[0,0,false]`) **[unverified vs Meta rate card]** |
| Mexico (MX) | 0.0085 | 0.0085 | 0.0085 | 0.0397 |
| Brazil (BR) | 0.0068 | 0.0068 | 0.0068 | 0.0625 |
| Argentina (AR) | 0.0260 | 0.0260 | 0.0260 | 0.0618 |
| Colombia (CO) | 0.0008 | 0.0008 | 0.0008 | 0.0125 |
| Chile (CL) | 0.0200 | 0.0200 | 0.0200 | 0.0889 |
| Peru (PE) | 0.0300 | 0.0300 | 0.0300 | 0.0703 |

EUR-denominated South-European equivalents from a secondary source (dated
2026-10-01): Spain **€0.0585 marketing**, **€0.0166 utility/authentication/service**
— https://quantumnovaagency.com/en/blog/whatsapp-business-api-pricing-spain
(secondary; **[unverified]** against Meta's own EUR rate card, which Meta publishes
as a CSV/PDF per currency — https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing#rate-cards-and-volume-tiers).

Twilio on top of Meta's rate: **$0.005 per message** (inbound or outbound) plus a
**$0.001 failed-message processing fee** for messages that terminate in `Failed`
— https://www.twilio.com/en-us/whatsapp/pricing

### Free test number

- Cloud API: completing Get Started auto-provisions and registers a **test business
  phone number** — https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/phone-numbers.md
- Recipient allowlist on the test number is commonly documented as up to 5 numbers;
  the exact cap was **[unverified]** in this pass (the current get-started page
  describes adding a "To" number but does not state the cap).
- Twilio: separate **WhatsApp Sandbox** with a join code, free for development —
  https://www.twilio.com/en-us/whatsapp/pricing (sandbox documented in Twilio console).

### Interactive message limits (Cloud API, current docs)

- **List messages**: up to **10 sections**, and up to **10 rows total across all
  sections**. Button label ≤ 20 chars; row title ≤ 24; row description ≤ 72;
  section title ≤ 24; body ≤ 4096; header/footer ≤ 60.
  — https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/interactive-list-messages.md
- **Reply buttons**: **max 3 buttons**; each label ≤ 20 chars, unique; body ≤ 1024;
  footer ≤ 60. Headers may be text/image/video/document.
  — https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/interactive-reply-buttons-messages.md

Design consequence: a list message can show at most 10 bookable slots; a slot
picker needs pagination ("more times") as a repeat interaction, not one list.

### Templates for business-initiated messages

- Template messages are the **only** message type that can be sent outside a CSW
  (i.e. the only way to initiate). — https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/overview.md
- Every template must be categorized `authentication` / `marketing` / `utility`;
  category drives price and is audited (miscategorization has consequences).
- Created via the Message Templates API or WhatsApp Manager; max **100 templates
  per hour per Messaging account**; name ≤ 512 chars, lowercase alnum + underscore.
- Template quality rating and messaging limits are portfolio-level.

### Messaging limits (how many users you can reach per 24h)

New business portfolio: **250** unique recipients / 24h → **2,000** after a scaling
path (business verification, or partner-led verification, or 2,000 delivered
template messages in 30 days with high quality) → **10,000 → 100,000 → unlimited**
via automatic scaling. Limits are per **business portfolio**, shared by all its
numbers. — https://developers.facebook.com/documentation/business-messaging/whatsapp/messaging-limits.md

### Multi-tenant: two routes

**A. Direct as a Tech Provider (Meta).**
- Requires a Meta app with the WhatsApp use case + connected business portfolio,
  **business verification**, then **App Review** with video evidence (one video of
  a message sent from your app and received in WhatsApp, another for template
  management) — https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers.md
- Customer onboarding via **Embedded Signup**: exchange the returned code at
  `GET /oauth/access_token` for a business integration system user token, then
  register the customer's number — https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-customers-as-a-tech-provider.md
- **Embedded Signup v2 and v3 are deprecated 2026-10-15**; migrate to **v4**.
- You hold per-tenant tokens and own the billing relationship; Meta bills you at
  list rates, you mark up or absorb.

**B. Through a BSP (e.g. Twilio).**
- No App Review, no business verification as a tech provider, fastest to ship.
- Cost: Meta rate **+ $0.005/msg** Twilio fee (+ $0.001 on failures); Twilio owns
  onboarding and compliance.
- Trade-offs: per-message margin, less control over the number/quality signals, and
  the tenant relationship sits partly with the BSP.

Third option: onboard as a **Solution Partner**'s tech partner (use their app ID)
— https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/overview.md

---

## Comparison summary

| | Booksy | Cal.com (cal.diy) | Calendly | WhatsApp Cloud API | Twilio WhatsApp |
|---|---|---|---|---|---|
| Public API | No (partner alpha, 401) | Yes, v2, self-hosted | Yes, v2 | Yes | Yes (wraps Meta) |
| Create booking via API | No | `POST /v2/bookings` | `POST /invitees` | n/a | n/a |
| Availability/slots | No | `GET /v2/slots/...` | event-type availability + scheduling links | n/a | n/a |
| Free tier usable by product | No | Self-host free (MIT), non-prod caveat | Yes, 1 event type | 1,000 free service msgs/mo/number | Sandbox only |
| Multi-tenant fit | None | Weak (no Teams/Orgs in cal.diy) | Weak (1 event type on Free) | Strong (Tech Provider + Embedded Signup) | Strong (BSP) |
| Main risk | ToS + breakage | "personal, non-production" upstream | per-tenant plan cost | App Review + verification | per-message fee |

## Recommendation (short)

1. **Booksy: exclude.** No public API; partner alpha is auth-gated; unofficial
   scraping carries account-termination risk for the merchant. Revisit only if a
   partnership is offered.
2. **Booking engine: Calendly API v2 for v1**, because `POST /invitees` books
   server-side on *any* plan including Free — cheapest path to a working
   "receptionist books the appointment" loop, with `event_type` per service and one
   Calendly account per tenant.
3. **Cal.com self-hosted is a trap for this product**: the public repo is now
   Cal.diy, MIT, with Teams/Organizations/Workflows removed and the maintainers
   explicitly saying non-production; Vercel needs Pro + external Postgres + manual
   user seeding. Only reconsider if you need to own the data (Spain/LatAm data
   residency) and can afford to run Docker on a VPS instead of Vercel.
4. **WhatsApp: ship on Twilio first** ($0.005/msg, sandbox, no App Review), and
   move to a direct Tech Provider integration (Embedded Signup v4) once volume
   makes the per-message fee exceed the compliance cost of App Review.
5. **Model the unit economics in Spain first**: utility template 0.0200 USD + 0.005
   Twilio ≈ 2.5¢, marketing 0.0707 + 0.005 ≈ 7.6¢, versus a booking worth €20–40.
   Service replies are free for the first 1,000/month/number, which covers an SMB
   that mostly *answers* rather than blasts.

---

## Open items (unverified)

- Booksy: sandbox availability without a signed partnership; exact anti-scraping
  clause in Booksy's terms (JS-injected).
- Cal.com: whether a **free cloud** account can call core v2 endpoints; serverless
  Postgres pooling guidance for Vercel.
- Calendly: exact rate limits per plan (help article points to a separate page that
  404'd during this pass).
- WhatsApp: Meta's EUR rate card figures for Spain; the exact test-number recipient
  cap; whether US marketing templates are genuinely unavailable (Twilio's table
  marks them `[0,0,false]`).
- Twilio: current per-message fee outside the US/EU rate table shown.
