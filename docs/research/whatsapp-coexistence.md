# WhatsApp Coexistence — Business App + Cloud API on one number

Researched 2026-11-25. Every claim carries a URL. Claims marked **[unverified]** were not
confirmed against a primary (Meta) source in this pass and must be checked before they drive
a design decision.

Primary source is Meta's own developer documentation, which **moved** in 2026 from
`developers.facebook.com/docs/whatsapp/...` to
`developers.facebook.com/documentation/business-messaging/whatsapp/...`. Every
`/docs/whatsapp/cloud-api/...` URL in older blog posts and BSP docs now 404s; the full index
is `https://developers.facebook.com/documentation/business-messaging/whatsapp/llms.txt`.

Scope: what Coexistence is, availability in Spain / Mexico / Argentina / Colombia / US,
requirements, what syncs, limits, pricing, how a SaaS onboards a client, and what to do when
it is not available — for the specific case of a bot that goes silent on "Otro" and hands the
conversation to a human on a phone.

---

## 1. What it is

Meta ships this as **"Onboard WhatsApp Business app users"**. The docs say so explicitly:
"This feature is sometimes referred to as 'Coexistence' in support channels and Partner
documentation."
— https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users

> "You can configure Embedded Signup to allow business customers to onboard using their
> existing WhatsApp Business app account and phone number. After a business customer chooses
> this option and onboards successfully, they can use your app to send high volumes of
> messages. They can still send messages on a one-to-one basis using the WhatsApp Business
> app, and WhatsApp keeps messaging history between both apps in sync."

So: **one phone number, two clients** — the WhatsApp Business app on someone's phone, and
Cloud API behind your platform. It is a mode *inside* Embedded Signup, not a separate API.

What happens to the account at onboarding (same page):

- Meta **converts the client's existing WhatsApp Business account into a "Messaging
  account"** ("backward-compatible Messaging account"). The numeric ID is preserved and is
  what Embedded Signup returns in `waba_id`. No partner-specific WABA is created.
- Meta shares **two** assets with the partner: the WhatsApp account (WAAC) tied to the
  app's phone number, and the converted Messaging account. Both stay in the **client's**
  business portfolio. A `business_id` identifies the portfolio, `waba_id` the Messaging
  account; the WhatsApp account ID is not returned at this phase.
- You onboard the customer as usual but **skip the phone-number registration step**, "as the
  number is already registered".

Launch date: Meta's docs do not state one. Secondary sources disagree — Cliengo (a Meta
Business Partner) says "disponible desde el 11 de febrero de 2025"
(https://guiawabusiness.cliengo.com/coexistence); Whautomate says "rolled out by Meta in May
2025" (https://whautomate.com/whatsapp-coexistence). **[unverified]** — the date does not
matter for us, the availability does.

---

## 2. Availability by country

**Meta publishes no country list, and there is no API that returns one.** That is not an
inference — the closest thing to an authoritative statement is second-hand and unanimous
across BSPs, and Meta's own error catalogue confirms only that a *region gate exists*,
without enumerating regions.

The gate is real and its error code is documented:

> **3441042** — "This feature is unavailable for phone numbers from this region. Enter a
> phone number from a different region to continue."
— https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/errors
(section *WhatsApp Business app user onboarding*)

Eligibility is also decided **per number, not per country**, by app usage history:

> **3441045** — "Your phone number isn't eligible to connect to the WhatsApp Business
> Platform." → "More activity on the WhatsApp Business App is needed to help determine
> eligibility."
> **3441077** — "This number isn't eligible yet. Keep using it in the WhatsApp Business app
> and try again later."
— same page

So the operating rule for a SaaS: **you cannot pre-compute eligibility from the country code.
You attempt onboarding and read the error.** A "country not supported" failure is not
permanent — coverage expands in waves.

### Our five markets

| Market | Status | Evidence |
|---|---|---|
| **Spain** | Available | Cliengo: "Ya disponible en toda LATAM y en España… el EEE y el Reino Unido se sumaron el 23 de octubre de 2025" — https://guiawabusiness.cliengo.com/coexistence. Whautomate lists "Germany, Spain, Italy, and most of the rest of the region" — https://whautomate.com/whatsapp-coexistence. **[unverified]** against Meta. |
| **Mexico** | Available | Cliengo ("toda LATAM"); Whautomate lists Mexico explicitly. **[unverified]** against Meta. |
| **Argentina** | Available | Cliengo ("toda LATAM"). No source names Argentina individually. **[unverified]**, weakest of the five. |
| **Colombia** | Available | Cliengo ("toda LATAM"). No source names Colombia individually. **[unverified]**. |
| **United States** | Available **[unverified]** | Whautomate lists "the United States" (https://whautomate.com/whatsapp-coexistence) and a US-market vendor blog repeats it (https://www.yourbusinessnumber.com/en-US/blog/whatsapp-coexistence). No Meta source; Cliengo's LATAM+Spain framing does not cover it. |

Counter-evidence worth knowing: coverage claims from BSPs are **not reliable in detail**.
Whautomate says Nigeria and South Africa are supported; Cravin Technologies says Coexistence
is "not available in Nigeria and South Africa"
(https://blog.cravintechnologies.com/whatsapp-coexistence/). Two vendors, opposite claims,
same week. Treat any country table — including the one above — as a hint, and the onboarding
attempt as the test.

### How to actually check, per number

1. Confirm the number is on the **WhatsApp Business app** (not consumer WhatsApp). If it is on
   consumer WhatsApp, Embedded Signup returns **3441069**: "This number is already registered
   on WhatsApp. To connect it, move it to the WhatsApp Business app on your phone, then try
   again."
2. Run Embedded Signup with the Coexistence feature flag (§7). Read the error code:
   `3441042` = region gate; `3441045`/`3441077` = not enough app activity yet (retry later,
   keep using the app); anything else = a fixable setup error (§5.4).
3. After a successful onboarding, verify server-side:
   `GET /<PHONE_NUMBER_ID>?fields=is_on_biz_app,platform_type` → `is_on_biz_app: true` **and**
   `platform_type: "CLOUD_API"` is the definitive "this number is dual-mode" signal.
   — https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users

---

## 3. Requirements

### On the client's side

- **WhatsApp Business app ≥ 2.24.17.** Hard requirement, stated as such: "The business
  customer must use WhatsApp Business app version 2.24.17 or higher." On an old build,
  onboarding fails with **4563015** ("Update your WhatsApp Business App to the latest
  version").
  — onboarding page; https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/errors
- **The number must be the business's *app* number**, on the Business app — not consumer
  WhatsApp (`3441069`), not a number live on another BSP (must disconnect first, then wait;
  see `2655094`/`3441049` → wait 15 minutes, and `3441093` → "can take from a few minutes to
  more than a day"), not a number used for **business broadcasts** in the app (`3441104`),
  not an account on Marketing Messages (`3441047`), not one linked to Automatic Events /
  "Auto lists" (`3441061`/`3441106`).
- **Control of a Meta business portfolio**, with the ability to accept WhatsApp terms
  (`3441135` = needs full control; `3441132` etc. for the rest).
- **Active use of the number on the Business app** before onboarding — Meta's eligibility
  check, §2. A BSP claims "at least 7 days… 1 to 2 months recommended"
  (https://whautomate.com/whatsapp-coexistence) — **[unverified]**, Meta only says "more
  activity".
- A phone that keeps the app installed and opened: see the inactivity disconnects in §5.3.

### On our side (the SaaS / tech provider)

Meta names four preconditions verbatim:

> - You must already be a **Solution Partner** or **Tech Provider**.
> - You must know how to use Cloud API.
> - Your webhook callback must be able to successfully accept and digest webhooks.
> - You must use Embedded Signup **with session logging**.

Becoming a Tech Provider (https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers):

1. A Meta app with the WhatsApp use case + a business portfolio.
2. **Business verification** — "Your business must be verified before you can start the app
   review process."
3. **App Review**, granting **Advanced access** to `whatsapp_business_messaging` (send on
   behalf of clients) and `whatsapp_business_management` (access clients' accounts). Without
   the second, calls on accounts you don't own return error `200`. Review requires videos of
   sending a message and creating a template, plus docs.
4. Without those advanced permissions, onboarding fails for *your* clients with **2655111**,
   **3441107**, or **3441126** — "Partner app lacks required advanced WhatsApp Business
   Management and messaging permissions… Request these permissions through the App Review
   process." That error is the single most common "Coexistence is broken" report and it is
   our own misconfiguration, not Meta's.

Also note: a client who previously shared a credit line with another partner may hit an error
when switching — see Meta's business-customer-support guide (linked from the onboarding page).

---

## 4. What syncs

Meta's own feature table
(https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users),
plus the sync mechanics below it:

| Thing | After onboarding | Notes |
|---|---|---|
| **1:1 chats, new** | **Yes, both directions, real time** | "Messages sent and received are mirrored between the Cloud API and WhatsApp Business app." API→app is automatic; app→API arrives as an `smb_message_echoes` webhook. |
| **1:1 history, past** | **Yes, once, on request** | "All chat messages in the most recent 6 months can be synchronized." Mechanically: messages within **180 days** of onboarding, in three phases (0–1d, 1–90d, 90–180d), chunked, `progress: 100` = done. Group messages excluded. Media arrives as a `media_placeholder` with asset IDs only for messages within **14 days** of the query. |
| **Contacts** | **Yes** | "All contacts with a WhatsApp number can be synchronized." Requested once, via SMB App Data API with `sync_type: smb_app_state_sync`. Later changes stream as `smb_app_state_sync` webhooks. |
| **Message edit / revoke** | Now supported in the app | "Message Edit/Revoke is now supported." |
| **Group chats** | **No** | Works in the app; "Group chats will not be synchronized"; "Not supported" on Cloud API. |
| **Disappearing messages** | **Off** | "Disappearing messages will be turned off for all individual (1:1) chats." |
| **View once** | **Disabled** | Same wording, 1:1 chats. |
| **Live location** | **Disabled** | Same wording, 1:1 chats. |
| **Broadcast lists** | **Disabled** | "Broadcast lists will be disabled… Business will not be able to create new Broadcast lists. Existing Broadcast lists will become read-only." |
| **Voice / video calls** | Unchanged in app | Not on Cloud API. |
| Business tools (catalog, orders, status), messaging tools (greeting/away/quick replies/labels), business profile, Channels | Unchanged in app | Not on Cloud API. |
| **Companion devices** | Re-link needed | Up to 4 linked devices supported, **except WhatsApp for Windows and WearOS**. All companions are unlinked at onboarding and must be re-linked. Messages to/from an unsupported companion still reach the business, but **do not trigger `messages` webhooks** — so your platform never sees them, and they render as placeholder text on that device. |

Two operational details that bite:

- **You have 24 hours to sync** contacts + history after onboarding, "otherwise they must be
  offboarded and they must complete the flow again." Each sync call can be made **only once**
  per onboarding. Meta advises telling the business to keep the app open during sync.
- A single history webhook can describe **thousands of messages**: "capture its contents
  first, then process the contents asynchronously."

If the business declines history sharing, you get a `history` webhook with error code
**2593109** instead of content. There is no way to request it later.

---

## 5. Limits

### 5.1 Throughput is capped at 20 messages/second — permanently

> "To remain compatible with the WhatsApp Business app, business phone numbers that are in use
> with both the WhatsApp Business app and Cloud API have a **fixed throughput of 20 mps**."
— onboarding page; repeated at
https://developers.facebook.com/documentation/business-messaging/whatsapp/throughput
("fixed throughput of 20 mps")

For contrast: a normal Cloud API number starts at **80 mps** and can auto-upgrade to **1,000
mps** at no cost. A Coexistence number is **not eligible** for that upgrade — 20 mps is the
ceiling, not the starting tier. For an SMB front desk this is irrelevant (20 msg/s is ~72k
messages/hour); for a marketing sender it is disqualifying.

Note 20 mps is *aggregate* and the per-recipient **pair rate** still applies: 1 message every
6 seconds to the same user, burst up to 45 messages borrowing from future quota
(https://developers.facebook.com/documentation/business-messaging/whatsapp/about-the-platform).

### 5.2 Messaging limits are portfolio-level and unchanged by Coexistence

Messaging limits (unique users you may message outside a customer-service window per 24h) are
set **per business portfolio and shared by all its numbers**, starting at **250**, rising to
2,000 via a scaling path — business verification, partner-led verification, **or** 2,000
delivered high-quality template messages in a 30-day window — then 10k/100k/unlimited via
automatic scaling if quality holds and ≥50% of the limit is used in 7 days.
— https://developers.facebook.com/documentation/business-messaging/whatsapp/messaging-limits

Coexistence does not appear in that document at all, so it neither helps nor hurts. A BSP
claim that Coexistence numbers "are not required to complete Meta business verification to
break past 250" (https://whautomate.com/whatsapp-coexistence) is **half true**: verification
is one of three scaling paths, and the template-volume path also exists — but that is a
property of the platform, not of Coexistence.

### 5.3 The app itself must stay alive

Meta lists the disconnection reasons emitted in `account_update` → `PARTNER_REMOVED` →
`disconnection_info.reason`:

- `PRIMARY_INACTIVITY` — primary device inactive for **approximately 14 days**
- `COMPANION_INACTIVITY` — companion device inactive **approximately 30 days**
- `BUSINESS_DOWNGRADE` — the business registered the number with **consumer** WhatsApp
- `CHANGE_NUMBER`, `ACCOUNT_DISCONNECTED` (enforcement or account deletion), `USER_RE_REGISTERED`
— onboarding page, `disconnection_info` section

Practical consequence: **a client who stops using the phone app for two weeks loses the API
connection on that number.** That is a silent, delayed outage your SaaS must watch for — the
`PARTNER_REMOVED` webhook is the only signal.

### 5.4 Setup errors that look like "not supported"

From the error catalogue
(https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/errors),
beyond the region/eligibility codes in §2:

| Code | Meaning |
|---|---|
| `2655095`, `2655048` | Number isn't on the **WhatsApp Business app** at all |
| `3441069` | Number is on **consumer** WhatsApp → move to Business app first |
| `2655093` | Already sharing with another partner — "Switching partners is not supported in this flow" |
| `3441091` | Billed through another partner — use the switch-partners + remove-credit-line procedure |
| `3441049`, `2655094`, `3441093`, `3441145` | Still disconnecting from a previous platform; wait 15 min to >1 day |
| `2655111`, `3441107`, `3441126` | **Our** app lacks advanced `whatsapp_business_*` permissions (App Review) |
| `3441060` | Meta Business Agent connected in the app → Disconnect AI first |
| `3441061`, `3441106` | "Auto lists" / Automatic Events on → turn off in Business Tools → Lists |
| `4563015` | App too old |
| `3441103`, `3441062`, `3441041`, `2655127` | Number and portfolio don't match |
| `147006` (send/username API) | "This business phone number is also used with the WhatsApp Business app. **Manage its username from the WhatsApp Business app instead.**" — i.e. the Username API is unavailable for Coexistence numbers |

Expected noise, not failure: `131060` "unsupported messages" webhooks on **first-time
messaging** (common on click-to-WhatsApp ads, resolves in seconds) and for unsupported
companion devices. Meta's instruction: "instruct the business to check the WhatsApp Business
app for the message."

### 5.5 Identity: phone numbers may be missing from webhooks

Coexistence webhooks (`edit`, `revoke`, `history`, `smb_app_state_sync`, `smb_message_echoes`)
identify users by **business-scoped user ID** (`user_id`/`from_user_id`/`to_user_id`), plus a
`username` if adopted, and "a user's phone number may be omitted if it is unavailable."
— onboarding page, *Webhooks*; background at
https://developers.facebook.com/documentation/business-messaging/whatsapp/business-scoped-user-ids

The BSUID page states support for BSUIDs is **required** for all partners and directly
integrated businesses, because you cannot control whether users adopt usernames. If our data
model keys conversations on phone number (`wa_id`), it will silently drop or mis-thread some
Coexistence traffic. Key on `user_id`, keep `wa_id` nullable.

### 5.6 Offboarding is app-initiated only

You **cannot** use the Deregister API on a dual-mode number:

> "You cannot use the Deregister API to deregister a business phone number from Cloud API if it
> is already in use with both Cloud API and the WhatsApp Business app."

The client disconnects in the app: **Settings → Account → Business Platform → Disconnect
Account**, which fires `account_update` / `PARTNER_REMOVED`.
— onboarding page, *Offboarding business customers*

So a "delete my account" flow in our SaaS cannot fully tear down the Meta side. It must
instruct the client to disconnect in the app, and we must treat the webhook as the completion
signal.

---

## 6. Pricing

Two billing systems run in parallel on the same number and never overlap.

**App messages are free.** Verbatim:

> "After a business customer has been onboarded to Cloud API, messages sent by the business via
> the WhatsApp Business app will continue to be free, but messages sent via Cloud API will be
> subject to Cloud API pricing."

And, on windows:

> "The 24-hour customer service window restriction applies to messages sent via Cloud API.
> Messages sent from the WhatsApp Business app are **not subject to the customer service window
> and do not create, extend, or affect Cloud API conversation windows or Cloud API pricing**."
— https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users

That last sentence is the one to design around. **An owner replying from the phone does not
open or extend the API's 24h window.** The window opens only when the *customer* messages the
(business) number. So after an app-side reply, the bot's ability to send free-form messages
still depends solely on the customer's last inbound message.

### API side, current model (as of 2026-10-01)

- **Per-message pricing** since 1 Jul 2025; charged on **delivery**, only for business→user.
  Categories: marketing, utility, authentication, **service**, Meta Business Agent.
  — https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing
- **Service messages are no longer free.** From **1 Oct 2026** Meta resumed charging for
  service messages, with a free tier of **1,000 service messages per business phone number per
  month**, resetting monthly, no roll-over. From the 1,001st, billed at the market rate.
  Utility messages sent inside a customer-service window also became billable on that date.
- If no payment method is on file, Meta **stops delivering** service messages once the free
  tier is exhausted. — same page
- Free entry point (click-to-WhatsApp ad) windows: up to **7 days** of free
  marketing/utility/auth/service messages, Meta Business Agent excluded. — same page

**Consequence for us:** the bot's own replies — non-template text inside the 24h window —
are *service* messages and therefore billable past 1,000/month/number. The owner's
phone replies are free. So Coexistence has a genuine cost story: push manual conversation to
the app (free), keep the bot's automated replies to a minimum (paid). Rates are per
market–category; Spain/Mexico/Argentina/Colombia are all named or regional markets on the rate
card, but the exact figures were not captured in this pass — pull them from the CSV rate cards
linked on the pricing page before quoting a price to a customer. **[unverified]** precise
per-market rates.

Also **[unverified]**: whether the 1,000-message free tier is per number or per portfolio under
Coexistence, and whether any Coexistence-specific pricing rule exists at all. Meta's
Coexistence page links a pricing explainer PDF
(`developers.facebook.com/resources/API-solutions-for-WhatsApp-Business-App-users.pdf`) which
could not be fetched as text in this pass (PDF content type rejected). Read it before quoting
economics.

---

## 7. How a SaaS onboards a client

### 7.1 One-time build (us)

1. **Become a Tech Provider**: business verification + App Review for advanced
   `whatsapp_business_messaging` and `whatsapp_business_management` (§3).
2. **Subscribe the app** (App Dashboard → WhatsApp → Configuration) to four webhook fields in
   addition to whatever you already consume:
   - `account_update` — lifecycle changes for the client's WhatsApp + Messaging accounts, and
     the disconnection signal
   - `history` — past messages
   - `smb_app_state_sync` — contacts
   - `smb_message_echoes` — messages the client sends from the **app** after onboarding
3. **Enable the feature in Embedded Signup** by adding `featureType` to `extras`:

```js
{
  "config_id": "<CONFIGURATION_ID>",
  "response_type": "code",
  "override_default_response_type": true,
  "extras": {
    setup: {},
    "featureType": "whatsapp_business_app_onboarding",
    "sessionInfoVersion": "3"
  }
}
```

Verification that it took: the account-selection screen is *replaced* by a screen offering to
connect an existing WhatsApp Business account.

**Version caveat:** Embedded Signup **v2 and v3 are deprecated on 2026-10-15**, including their
public previews; migrate to v4 (or v5) before then. On **v5**, WhatsApp Business app onboarding
is **on by default** and `featureType` is unnecessary — opt out with
`{ name: "whatsapp_business_app_onboarding", enabled: false }` in `features`.
— onboarding page warning; https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/version-5

### 7.2 Per-client flow (what the owner sees)

1. Owner picks "connect an existing WhatsApp Business account" in Embedded Signup.
2. Enters their Business app number.
3. WhatsApp shows a verification code; the owner must open the chat with the **official
   Facebook Business Account** in the app, tap **Connect**, then **Connect to the Business
   Platform**, then **Confirm** — at which point they choose whether to **share chat history**
   with us. They paste the code.
4. Embedded Signup returns asset IDs + an exchangeable token code, and the session event is
   `FINISH_WHATSAPP_BUSINESS_APP_ONBOARDING` with `waba_id`. Onboard as normal, **skipping
   phone-number registration**.
5. **Within 24 hours**, POST both sync requests to
   `/<PHONE_NUMBER_ID>/smb_app_data` — `{"sync_type":"smb_app_state_sync"}` then
   `{"sync_type":"history"}`. Each is one-shot per onboarding; store `request_id`. Ingest the
   `history` chunks asynchronously, ordered by `chunk_order`, progress via `progress`.
6. Thereafter, keep state consistent from `smb_message_echoes` (owner's app messages) and your
   own send responses. Tell the owner to re-link WhatsApp Web / Desktop (all companions were
   unlinked) and that Windows/WearOS companions don't sync.
7. Monitor `account_update` for `PARTNER_REMOVED` and surface a re-onboard prompt — including for
   `PRIMARY_INACTIVITY` (§5.3), which is the most likely real-world cause.

Onboarding + sync "can take several minutes"; advise the owner to keep the app open.

### 7.3 What this costs the client in app features

Be explicit with the owner before they consent, because these are permanent while Coexistence
is on: **broadcast lists become read-only**, disappearing messages, view-once and live location
are switched off in 1:1 chats, groups stay app-only and invisible to us, and the app's own
catalogue/labels/quick replies keep working but are not exposed to the API (§4).

---

## 8. Alternatives when Coexistence is unavailable or refused

Ordered by weight for our case (bot goes quiet on "Otro", owner answers from their phone).

### A. Coexistence (preferred where it works)
Owner keeps the WhatsApp app they already know; the bot keeps the API on the same number;
conversation continuity is Meta's job, not ours. Costs: region/eligibility gate, 20 mps,
14-day inactivity disconnect, dead broadcast lists, BSUID plumbing.

### B. Web inbox for the owner (works everywhere, no Meta gatekeeping)
"Otro" flips the conversation to `awaiting_human`; the owner opens a mobile-first page in our
SaaS (magic-link login, no app install) and replies through the API inside the 24h window.
No Meta approval beyond what we already have, no country gate, no 20 mps cap, no inactivity
disconnect. Costs: replies are **service messages** (billable past 1,000/month); the owner must
be reachable by browser; "human" is only as fast as the notification that reaches them.

### C. Notify the owner on their personal WhatsApp (the current fallback idea)
Send the owner a message on their own number containing the customer's message, let them reply
in that thread, and relay the reply to the customer. Works without any Meta feature — but:
- If the owner has never messaged the business number, there is **no open window**, so the
  notification must be a **template** (billable, and templates need approval).
- Each handoff costs **2 billable messages** (notify + relay) instead of 1.
- The owner's reply is an inbound message from *their* number, so the relay must be
  attribution-checked or the bot will treat the owner as a customer. Needs an explicit
  `owner_numbers` allowlist per tenant, checked before any bot logic.
- Thread confusion is real: the customer's next message arrives in the business thread, not in
  the owner's notification thread.

Viable as a **notification** channel, poor as the **reply** channel.

### D. Give the client a dedicated API number and never let them touch the app
Full Cloud API migration: 80→1,000 mps, no disabled app features, no inactivity disconnect, but
the owner loses the phone app entirely and the number changes. Only if they are API-first and
high-volume.

### E. Escalation with no WhatsApp human step
Collect a callback request / email / "we'll call you" — cheapest, weakest UX.

---

## 9. Recommendation

**Ship B now, add A as an upsell — do not build C as the primary path.**

1. **B is the default handoff.** A `awaiting_human` state plus a tokenised mobile web inbox is
   the only option that works in all five markets on day one, needs no Tech Provider approval
   for Coexistence specifically, and has no Meta-imposed failure mode that silently kills it.
   Its only real cost is the service-message fee, which applies to the bot's automated replies
   anyway (§6).

2. **A is a per-tenant capability flag, not an assumption.** Build the handoff behind one
   interface — `handoff.transport = web_inbox | coexistence_app | notify_owner` — selected per
   tenant at onboarding. Attempt Coexistence in Embedded Signup, and on `3441042` /
   `3441045` fall back to B transparently, recording the error so we can retry later. Never
   block a sale on country availability we cannot verify (§2).

3. **C stays as a notification only.** Use it to *tell* the owner a human is needed (utility
   template if no window), with the reply happening in B. That removes the relay problem, the
   double billing, and the thread confusion in one move.

4. **Three engineering constraints to write down before any of this ships**, all from §4–§5:
   - Key conversations on BSUID (`user_id`), not phone number; `wa_id` is optional.
   - Treat `smb_message_echoes` as first-class: an app-sent owner message must update our
     thread and must **not** be re-processed as customer input (this is precisely the bug that
     would make the bot answer its own client).
   - Watch `account_update` / `PARTNER_REMOVED` — `PRIMARY_INACTIVITY` (~14 days idle phone)
     disconnects the number and is invisible without that webhook.

5. **Price it honestly.** App-side replies are free, API-side replies are not, and the
   1,000-service-message free tier is per number per month from 2026-10-01. Before quoting,
   re-read the rate-card CSVs on the pricing page (this pass did not capture per-market
   figures) and the Coexistence pricing PDF, which was unreadable here.

Open questions to close before committing:

- [ ] Exact per-message service rates for ES / MX / AR / CO (rate-card CSV).
- [ ] Whether the 1,000-message free tier is per-number or per-portfolio under Coexistence.
- [ ] Argentina and Colombia availability, confirmed by an actual onboarding attempt rather than
      a vendor blog.
- [ ] Whether the Coexistence pricing PDF introduces any dual-mode-specific charge.

---

## 10. Sources

Primary (Meta):

- Onboard WhatsApp Business app users (Coexistence) —
  https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users
- Throughput — https://developers.facebook.com/documentation/business-messaging/whatsapp/throughput
- Pricing — https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing
- Messaging limits — https://developers.facebook.com/documentation/business-messaging/whatsapp/messaging-limits
- Become a Tech Provider —
  https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers
- Embedded Signup errors (all error codes quoted) —
  https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/errors
- Business-scoped user IDs —
  https://developers.facebook.com/documentation/business-messaging/whatsapp/business-scoped-user-ids
- Embedded Signup v5 (Coexistence on by default) —
  https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/version-5
- Documentation index (the `.md` variants are fetchable as plain text) —
  https://developers.facebook.com/documentation/business-messaging/whatsapp/llms.txt

Secondary (vendor; country claims only, all **[unverified]**):

- Cliengo (Meta Business Partner), ES — https://guiawabusiness.cliengo.com/coexistence
- Whautomate — https://whautomate.com/whatsapp-coexistence
- Cravin Technologies (contradicts Whautomate on Nigeria/South Africa) —
  https://blog.cravintechnologies.com/whatsapp-coexistence/
