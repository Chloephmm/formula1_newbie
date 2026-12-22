# F1 Buddy | Phase 2 WhatsApp design

**Revised December 21, 2026 · Canada · one owner only**

Only the owner's exact Canadian WhatsApp number can ask questions, change settings or receive alerts. Start with the Meta-provided test sender. For ongoing use, keep the sending identity separate from the owner's receiving number. Validate the full E.164 number against one secret, since Canada and the U.S. share +1. Use America/New_York for all displays and reminder decisions, regardless of where the phone travels. Reject other numbers before storage, AI or a billable response. No signup, recipient lists, bulk sends, groups or user management.

[Implementation checklist](../plans/2026-12-21-phase-2-whatsapp.md) · [Existing forecast rules](2026-11-13-f1-buddy-streamlit-prediction-source-design.md)

## Primary use and learning goal

The owner mainly wants two pre-race alerts and occasionally asks a question. Build the notification workflow first. Keep the chat branch short and rule-based, with no prompts or OpenAI calls. For AI engineering practice, run three small GPT-6 Luna agents with separate instructions, structured outputs and restricted tools. They prepare reminders before delivery. A deterministic scheduler controls whether and when anything is sent.

## Occasional chat

| Fan sends | F1 Buddy responds |
|---|---|
| HELP | “Ask about race details, standings, drivers, teams or predictions. Try ‘Next race’, ‘Mercedes’, ‘Mexico 2026 results’ or ‘Next podium prediction’. Send ALERTS for reminders, RESET to forget the topic, or SUPPORT for help.” |
| Who’s likely to make the podium next? | Name the upcoming GP, label predicted or actual qualifying, list the published top three with podium percentages, give the publication time and dashboard link. |
| What about Leclerc? | Use the same event and report only his published chance and qualifying position, if present. |
| Who will win? | Explain that only podium probabilities are published. Offer the podium list. |
| Mexico 2026 prediction and results | Give separate Forecast and Actual result sections for that season and round. If the forecast is absent, say so and show the verified result alone. |
| USA results | Ask “Austin, Miami or Las Vegas?” before choosing a race. |
| ALERTS | Show the two times, timezone, frequency, consent wording, STOP instructions and current subscription state. Require an explicit confirmation. |
| RESET / STOP | RESET clears conversation context. STOP opts out, cancels pending reminders and prevents new ones. Treat a provider-wide STOP as blocking replies until START. |

Keep each answer to one short text when possible, with at most two useful follow-ups. Use a configured support address for SUPPORT. No external news, open-ended rules advice, telemetry, betting, FastF1, RAG, background ML jobs or new Streamlit integration.

## Service boundaries

All Phase 2 work belongs on `feature3` in the existing `formula1_newbie` checkout at `C:/Users/user/Documents/Projects/F1_Dec1/formula1_newbie`. Verify this checkout using the [implementation checklist](../plans/2026-12-21-phase-2-whatsapp.md). No additional repository, worktree or branch is needed.

Keep the WhatsApp service independently deployable under `whatsapp/`, including its dependencies, migrations, tests and Render configuration. Render uses `formula1_newbie` on `feature3` with service root `whatsapp`. The Cloudflare Worker lives in `whatsapp/edge/`. Store WhatsApp state in a dedicated Neon database or schema.

Reuse the existing F1 Buddy API and published Streamlit forecasts from `main` as read-only inputs. Leave `web/`, `streamlit_app/`, `ml/`, prediction strategy, saved artifacts, existing databases, deployment settings and data refresh workflows unchanged.

Place the new reconciliation workflow at `.github/workflows/whatsapp-reminders.yml` in the repository root. The diagram shows the intended deployment. While the workflow exists only on `feature3` and the default branch is `main`, GitHub scheduling is inactive. Verify reconciliation locally in dry-run mode and revisit the workflow branch restriction before activating scheduled delivery.

```mermaid
flowchart TD
  Fan[Owner in Canada] --> WA[Meta WhatsApp Business Platform]
  WA -->|Signed inbound and status callbacks| Edge[Cloudflare Worker]
  Edge -->|Enqueue, then acknowledge| Q[Cloudflare Queue]
  Q -->|Authenticated delivery and retry| App[Render Free • FastAPI]
  App <--> DB[(Neon PostgreSQL)]
  App --> Router[Commands and rule-based routing]
  Router --> Race[Race rules]
  Router --> Stats[Stats rules]
  Router --> Forecast[Prediction rules]
  Race --> Web[Existing F1 Buddy API]
  Stats --> Web
  Forecast --> Web
  Web --> Publications[Streamlit publications and saved site data]
  Web --> Actual[Jolpica for actuals]
  Race --> Calendar[Cached verified calendar]
  Calendar --> Actual
  App -->|Due preparation only| Schedule[Eligible GP and alert kind]
  Schedule --> A1[1. Race researcher]
  A1 --> A2[2. Copywriter]
  A2 --> A3[3. Reviewer]
  A3 -->|Validated selection| DB
  A1 --> Calendar
  A2 -. draft mode only .-> Review[Human review and Meta approval]
  Review -->|Approved wording library| A2
  App -->|One grounded reply| WA
  GH[GitHub Actions] -->|Refresh every six hours once enabled| App
  App -->|Times only| KV[Worker KV]
  Tick[Worker Cron] --> KV
  Tick -->|Due hint via queue| Q
  App -->|Final pre-start check and approved template| WA
  WA --> Fan
```

**Why this split.** [Render Free](https://render.com/docs/free) may need about a minute to wake after 15 idle minutes. A Worker handles Meta's verification challenge, checks the signed JSON, durably enqueues allowed events and returns HTTP 200. A queue consumer can wait through a cold start. The first answer may take a minute. No keep-alive loop is needed. The same application can run on a paid Render instance later.

**Provider choice.** Start with [Meta's free test resources](https://developers.facebook.com/documentation/business-messaging/whatsapp/about-the-platform#test-resources) for the learning pilot. Test credentials and delivery independently of agent development. Keep one transport. If direct onboarding or sourcing a sender becomes the main obstacle, compare Twilio's registration support and number availability at that point. Access to a paid provider does not confer template approval.

## Three AI agents for notifications only

For each eligible Friday or pre-race reminder, prepare one recommendation about an hour before the target. Run once per event, kind and valid schedule generation. Skip all model calls on empty calendars, off weeks, retries of the same preparation, revoked consent and ordinary chat. Persist only the result and a redacted trace. Use separate versioned prompts, one shared OpenAI model and a typed handoff between agents. The application owns scheduling, consent, destinations, cost caps and API sends.

| Agent | Inputs and permitted tools | Output and learning exercise |
|---|---|---|
| 1. Race researcher | One verified season/round, local start and alert kind. Can request a circuit fact from the existing site or flag uncertainty. | Select a supported theme and evidence ID or abstain. Practice read-only tool selection and factual grounding. Never calculate the official start or invent weather or results. |
| 2. Copywriter | Evidence IDs, alert kind, approved English wording and recently used variants. | In the lab, write a playful draft for review. In delivery mode choose an existing approved variant ID and reason code. Practice role prompts, structured outputs and tone. |
| 3. Reviewer | Original evidence, rendered preview, proposed variant and relevant rules. | Return pass/fail and reason codes for unsupported claims, mismatched timing language, repetition and tone. Practice independent evaluation with deliberately bad drafts. No permission to send or approve Meta templates. |

**Make the agents useful without risking an alert.** Lab mode previews free-form copy locally. Submit selected drafts separately for review by Meta. Aim for two approved variants per kind for meaningful rotation. With only one approved option, use it and keep experimenting locally. The delivery path accepts only a known variant of the correct category, language and kind. Verify placeholders and times in code. Reject arbitrary model text even if the reviewer passes it. If AI fails or is late, use a neutral approved reminder only when every non-AI eligibility check still passes. If schedule, consent or template eligibility is uncertain, skip the send. No agent can modify a prediction or write to Formula1.

## Rule-based handlers for occasional chat

Race, Stats and Prediction are ordinary functions. All incoming chat, including ambiguous phrases, historical questions, follow-ups and failure messages, uses the website’s existing rule-based parser, explicit commands, aliases, saved context and deterministic formatting. Ask a short clarifying question or show HELP for unsupported wording. No user text, conversation state or F1 data goes to OpenAI. The chat service has no model client, prompt files or OpenAI key. The separate notification preparation job alone has model access.

| Handler | Owns | Source order and failure behavior |
|---|---|---|
| Race | Next GP, race weekend, qualifying and actual results | Confirm season, round and UTC start against the cached Jolpica calendar. Reuse the website’s race response and matching saved results. Use Jolpica for missing actuals only. If start is missing or sources conflict, do not guess a time. |
| Stats | Driver and constructor standings, team lineups, driver profiles, careers | Reuse the website’s standings, driver and team responses. They use saved `stats.json`, roster and team metadata. Include the source date where supplied. If a newer race finished after that snapshot, mark it as potentially stale and try live standings once within budget. Never label static defaults as live. |
| Prediction | Current and named forecasts, qualifying mode, podium probabilities, model accuracy | Call the existing F1 Buddy prediction route. It reads confirmed Streamlit publications from `main`, the dashboard archive, and published metrics for accuracy. No model-generated estimates, generic historical estimates or Jolpica predictions. Reject mismatched events. |

### Reuse contract

- Primary adapter calls [the existing API](https://github.com/Chloephmm/formula1_newbie/blob/main/web/app/api/f1-buddy/route.ts) at `POST https://formula1-newbie.vercel.app/api/f1-buddy`. Send only a canonical English question of at most 500 characters and optional prediction context. Example request is `{"message":"What about Leclerc?","context":{"raceName":"Qatar Grand Prix","season":2026}}`. This example illustrates follow-up syntax, not the current race.
- Consume `intent`, `heading`, `body`, typed `sections`, `sourceUpdatedAt` and optional `context`. Render facts and rankings deterministically, omit images, allow only known links. Check the deployed contract before connecting WhatsApp. HTTP 200 alone does not establish that data exists. Unsupported, missing, stale and incompatible answers require explicit handling.
- [The current publication reader](https://github.com/Chloephmm/formula1_newbie/blob/main/web/lib/chatbot/prediction-feed.ts) validates the current feed. [The prediction provider](https://github.com/Chloephmm/formula1_newbie/blob/main/web/lib/chatbot/published-predictions.ts) resolves archives. Use its displayed, published values. The route exposes a formatted answer, not an unrestricted raw forecast API. Do not infer exact probabilities from narrative text. If an explicit pre/post-qualifying version cannot be established, say that version is unavailable. Use the [dashboard link](https://f1forecast.streamlit.app/) for full detail.
- Compare the returned forecast context with the next verified upcoming GP. A forecast generated days ago remains valid for that GP until its start. When the feed still names a completed event or skips the next one, say the upcoming forecast is unavailable. A generic “next” always refreshes event selection. A named follow-up stays on its original GP. No second forecast cache in WhatsApp. Preserve website cache labels. Return an unavailable answer if the website is down.
- For schedules use `https://api.jolpi.ca/ergast/f1/{season}/races/`, including the next season near rollover. Require a real UTC time. Cache the calendar for six hours, refresh sooner on disagreement and coalesce concurrent fetches. For direct actuals use the exact season and round. Cache confirmed results for 24 hours and standings for one hour. Store the last good copy with its source time. A failed fetch cannot replace it. If a precise time cannot be confirmed, show a dated last-known schedule only for chat.
- [Jolpica’s published unauthenticated limits](https://github.com/jolpica/jolpica-f1/blob/main/docs/rate_limits.md) are 4 requests/second and 500/hour, potentially shared by IP. Cap this service’s direct calls at 1/second and 60/hour across jobs. Identify the client, honor Retry-After, bound timeouts and retry transient errors at most twice. No retries on 403. Log endpoint, status and freshness without message text or phone. These caps cannot control traffic made by other services.

### A worked conversation

1. “What’s your podium forecast for the next GP?” → orchestrator selects Prediction, resolves the upcoming event, requests “Next race podium prediction”, checks the returned event, then renders the ranked rows unchanged.
2. “And Charles?” → reuse season and race, ask for Leclerc’s published podium probability. Never change it to a win probability. If ambiguous, ask which driver.
3. “What happened in Mexico?” → switch to Race and ask for a year if unclear. Actual results do not become prediction context.
4. “Who’s leading the constructors?” → Stats looks up the saved standings and includes their date. If sync failed after the last race, explain the age.

## Only two pre-race reminders per Grand Prix

Count confirmed championship Grands Prix, not weekends. No standalone Friday or Sunday broadcasts. No testing, practice, sprint, qualifying, off-week, post-race, result or “no race” notifications. A user can still ask questions at any time. A one-race fixture produces two reminders when both times are still ahead and delivery is eligible.

| Calendar case | Grands Prix | Planned alerts |
|---|---:|---:|
| January 2027 | 0 | 0 |
| February 2027, Bahrain pre-season testing only | 0 | 0 |
| March 12–14, Bahrain | 1 | Friday March 12 and pre-race March 14, subject to the confirmed start |
| March 19–21, Saudi Arabia | 1 | Friday March 19 and pre-race March 21, subject to the confirmed start |
| Full published 2027 season | 24 | Up to 48 |

The [official F1 calendar](https://www.formula1.com/en/racing/2027) and [FIA announcement](https://www.fia.com/news/2027-fia-formula-one-world-championship-calendar-announced) identify February 24–27 as testing. They are review references. The [Jolpica 2027 calendar](https://api.jolpi.ca/ergast/f1/2027/races/) returned zero rows in the December 21 check. Treat an empty, partial or conflicting calendar as unknown, retain the last good snapshot for diagnostic use, flag it for the operator and refresh again. Only a confirmed start authorizes an automated message. Never substitute a default start or a testing date. Calendar counts are planning examples, never hardcoded triggers. A weekend can span two months, so budget by actual sends.

### Timing policy

1. **Weekend** — Friday at 10:00 a.m. New York time in the race's local calendar week. Compute Friday as a wall-clock time with timezone rules for that Friday. No previous-week fallback.
2. **Ordinary Sunday** — subtract eight elapsed hours from the verified UTC race start, then convert back to New York. This may be overnight. For example, a Sunday 2 p.m. EDT start gives a 6 a.m. EDT reminder. Across a clock change, eight elapsed hours still take priority.
3. **Saturday or early Sunday** — the owner requested race morning or the previous evening for these exceptions. Proposed defaults are Saturday 8 a.m. for Saturday starts at or after 9 a.m., otherwise 8 p.m. the previous evening for earlier Saturday starts and Sunday starts before 8 a.m. All cutoffs refer to New York. These exception slots supersede the eight-hour rule. For an unusual day or an impossible ordering, flag it and skip the invalid slot.
4. Enforce weekend < race reminder < start. Never make up a missed slot, including after opt-in, a restart or a reschedule. If one valid slot remains, send only that one. A sent slot never reopens. No messages after the race begins. The service controls submission time, while network and handset delivery can be delayed.

### Fun messages with accurate dates

Use this example for the copywriter’s lab prompt. In delivery mode the copywriter chooses an approved variant from a restricted list. The runtime supplies verified GP name and New York start including date and zone. The other agent instructions and acceptance tests are in the implementation plan.

```json
{
  "model": "gpt-6-luna",
  "store": false,
  "reasoning": {"effort": "none"},
  "input": [
    {
      "role": "system",
      "content": "You write F1 Buddy alerts for one Canadian fan in English. Sound like a playful race engineer with a dry sense of humour. One short joke, one emoji, under 200 characters each. Use {{1}} for the Grand Prix and {{2}} for its full New York start. Keep both exactly once and in order. End with 'Reply STOP to mute.' Never invent facts, odds or a countdown. No claims about today or tomorrow."
    },
    {
      "role": "user",
      "content": "Draft one Friday race-weekend alert and one pre-race alert. Try a pit-stop joke on Friday and a couch or snack joke before lights out. Return JSON with weekend and race strings only."
    }
  ]
}
```

| Draft for approval | Copy |
|---|---|
| Friday | 🏁 Box, box! It’s {{1}} weekend. Lights out {{2}}. The team has fresh tyres. Do you have fresh snacks? Reply STOP to mute. |
| Race | 🚦 The couch is on pole. The {{1}} starts {{2}}. Last call for a snack pit stop! Reply STOP to mute. |

The lab can generate fresh jokes. For unattended template sends, the only text sent is approved wording with verified variables. Keep drafts local until approved. A fan's incoming WhatsApp message opens the [24-hour service window](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing). The Friday outbound alert does not extend it through Sunday.

### Eligibility and dispatch

**Stage 1 · Developer test, no number purchase.** [Meta creates test accounts and a registered test phone number](https://developers.facebook.com/documentation/business-messaging/whatsapp/about-the-platform#test-resources) and does not require a payment method for test template sends. Keep the Canadian owner as the sole verified recipient. [Send a sample template and reply](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started) to test inbound webhooks and service replies. Replace the short-lived dashboard token with an appropriate system-user token for scheduled testing. A scheduler can call the same API unattended while authorization remains valid.

**What one test can prove.** First prove the clock with a local mock. An explicitly enabled test can then schedule an available sample template to the owner. For a real F1 test, look for both custom templates in the test account and verify approval and actual delivery outside the 24-hour window without a recent incoming message. Meta documents template testing but does not promise custom approvals on every test account or a permanent season-long sender. A sample success is not proof of either. If unavailable, keep drafts in preview and use the approved-sender path for unattended reminders. Do not disguise race content in unrelated templates.

**Stage 2 · Optional ongoing delivery.** A separate [eligible registered sending number](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/phone-numbers) is required for normal production operation. Use a spare number you control that meets Meta eligibility and can receive SMS or voice verification. Buy one only if necessary. Keep the owner's existing Canadian WhatsApp as the recipient. Check business eligibility, payment method and both approved templates before spending money. Record opt-in and handle STOP under [WhatsApp policy](https://business.whatsapp.com/policy).

| Setup decision | Direct Meta | Twilio |
|---|---|---|
| First test | Moderate. Configure a developer app, WhatsApp test assets, the owner, access token and a webhook for inbound/status tests. | Easier first demo. Join a shared sandbox and connect a webhook. [Sandbox](https://www.twilio.com/docs/whatsapp/sandbox) requires rejoining after three days, offers only preset templates and uses standard billing after trial allowances. |
| Ongoing alerts | Manage your own credentials, account subscriptions, signatures, templates and delivery status. Use Cloud API for utility and the eligible marketing route below. | [Guided registration](https://www.twilio.com/docs/whatsapp/self-sign-up) and optional number sourcing. Still requires an eligible WhatsApp sender, Meta onboarding and template approval. |
| Pilot decision | Preferred for learning and zero-purchase tests. | Consider for easier sender setup, especially if no spare number is available. A paid sender can cost more than all messaging combined. |

Budget playful F1 updates as marketing until Meta confirms their actual category. Confirm [direct marketing onboarding](https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/onboarding) and the account’s delivery eligibility. [The announced transition](https://help.twilio.com/articles/57735379559579) moves marketing sends off Cloud API for new customers from April 13, 2027 and existing customers from October 13, 2027. Use the marketing endpoint from the start for eligible marketing templates. Skip blocked alerts and keep chat usable. No change to the agreed race timing.

**Final check before each send.** [GitHub schedules can run late](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). Use GitHub Actions to reconcile the next 14 days every six hours, not as a precise clock. Save the planned targets in Neon and mirror only nonpersonal due hints in [Workers KV](https://developers.cloudflare.com/kv/platform/pricing/). A [UTC Worker Cron Trigger](https://developers.cloudflare.com/workers/configuration/cron-triggers/) checks the hints each minute. Queue the preparation job at target minus one hour, then wake Render two minutes before a target and enqueue a due check at the target. Idle checks do not wake Render or call OpenAI.

Render must re-fetch the current race schedule at dispatch, confirm identity, unchanged start, current consent, template approval and unclaimed slot. Submit immediately only in the first ten minutes after target and strictly before the start. No pre-booked Twilio sends. This change lets STOP, cancellations and moved starts take effect up to dispatch. The same guard runs after every retry. Quarantine unknown provider outcomes and record delivery callbacks. The design cannot guarantee an exact arrival minute, detect changes absent from the source, or recall an accepted message.

## State and safeguards

Use standard PostgreSQL on Neon with a separate database or schema and restricted role. Keep the one raw recipient address in service secrets. Use a single settings row. Do not save phone numbers or a directory of users. Keep only topic, season, round, race name and optional driver for 24 hours. Clear on RESET or topic change. No transcript or vector store. Keep deduplication metadata for 30 days, alert history through the season, and consent evidence for the subscription lifecycle and applicable retention period.

- Verify the [Meta webhook](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/) challenge and validate X-Hub-Signature-256 on the raw POST body with the app secret. Check account, phone-number ID, exact owner and status direction before enqueueing. Authenticate internal queue deliveries and scheduler events separately.
- Deduplicate inbound WhatsApp message IDs and serialize requests. Each logical reminder is unique by season, round and kind. Reserve before submitting, reconcile unknown outcomes and apply status updates monotonically. Persist STOP immediately at ingress using a restricted database operation shared with the sender. Fail closed on unknown consent and retry failed webhook persistence.
- Keep phone numbers, message bodies, credentials and raw webhooks out of prompts and logs. Only the notification job receives the OpenAI secret. Limit each agent to one model response per preparation in the baseline, with no recursive handoffs. Log usage, prompt version, selected evidence and decision codes. Give the job read-only access to public F1 sources and no WhatsApp send token.

## Direct Meta vs Twilio · December 21, 2026 · USD

**Use notification volume to choose.** A 24-GP season means up to 48 alerts. Twilio adds just $0.24 for those 48 sends. A single extra number rental or avoiding an awkward onboarding step can matter much more. Start with the free Meta developer test. The figures below are for registered live operation.

### Identical usage assumptions

- One Canadian recipient, one dedicated sender. Rare chat is illustrated as zero, two or five questions a month, with one service reply per question inside 24 hours. These are examples. No ad entry points, Meta Business Agent or other sender traffic.
- [Meta developer pricing](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing) lists Canada in North America, free inbound messages and 1,000 free delivered service replies per business number per month. At this volume this costs $0. Above 1,000, add the relevant Meta service rate to either option.
- [Twilio WhatsApp](https://www.twilio.com/en-us/whatsapp/pricing) adds $0.005 per incoming or outgoing message, including templates. Use the same [North American marketing reference](https://www.twilio.com/docs/whatsapp/key-concepts) of $0.025 per delivered template for both routes, assuming fixed rates and successful delivery. Actual category, account eligibility, optional bidding and future rates can change the bill. Two reminders cost $0.05 direct or $0.06 via Twilio. If approved as utility at [the illustrative $0.0034 rate](https://www.twilio.com/en-us/whatsapp/pricing), the pair costs $0.0068 direct or $0.0168 via Twilio. Check WhatsApp Manager before launch.
- Let Q be chat pairs and N be delivered alerts. At this scale the direct cost is $0.025 × N. Twilio costs $0.025 × N + $0.005 × (2Q + N). For different inbound and outbound counts, replace 2Q with their actual sum. The comparison assumes the same eligible sender cost in both cases and excludes taxes and currency conversion.

| Usage | Direct Meta | Twilio | Saved with direct |
|---|---:|---:|---:|
| No questions, no GP | $0.00 | $0.00 | $0.00 |
| Alerts only, one GP | $0.05 | $0.06 | $0.01 |
| Two chat pairs, no GP | $0.00 | $0.02 | $0.02 |
| Two chat pairs, one GP | $0.05 | $0.08 | $0.03 |
| Two chat pairs, two GPs | $0.10 | $0.14 | $0.04 |
| 24 GPs, 48 alerts, no chat per year | $1.20 | $1.44 | $0.24 |
| 24 GPs and two chat pairs/month for a year | **$1.20** | **$1.68** | **$0.48** |
| 24 GPs and five chat pairs/month for a year | $1.20 | $2.04 | $0.84 |

If a [Canadian local number from Twilio](https://www.twilio.com/en-us/voice/pricing/ca) is needed and eligible at $1.15/month, add $13.80/year. With no chat the Twilio example then totals $15.24, or $15.48 with two chat pairs/month. Direct Meta also needs an eligible business sender. Add its actual incremental cost separately. The developer test sender is not assumed available for production.

### AI practice budget, separate from transport

At [GPT-6 Luna standard rates](https://developers.openai.com/api/docs/models/gpt-6-luna), allow 800 input and 150 billed output tokens per agent response. One costs $0.000155 at $0.10 per million input and $0.50 per million output. Three responses × 48 alerts = 144 responses or **$0.02232 per season**. This is an estimate, not a cap. Additional lab runs, longer prompts and tool continuations cost extra. With zero chat, usage including AI is about $1.22 direct or $1.46 through Twilio per year, excluding sender costs. The API still needs funding. [OpenAI prepaid billing](https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing) generally requires a $5 minimum purchase and credits expire after one year. Use existing credit if available. If the full purchase is solely for this project, the no-chat cash budget is $6.20 direct or $6.44 through Twilio before sender costs. Do not add the token estimate again.

- [Render Free](https://render.com/docs/free), [Neon Free](https://neon.com/pricing), [Workers](https://developers.cloudflare.com/workers/platform/pricing/), [Queues](https://developers.cloudflare.com/queues/platform/pricing/), [KV](https://developers.cloudflare.com/kv/platform/pricing/) and [GitHub Actions](https://docs.github.com/en/billing/concepts/product-billing/github-actions) are estimated at $0 incremental within allowances. One clock check/minute is 1,440 KV reads/day. Keep queue, CPU and free project quotas under review.

## Future suggestion only

If the pilot ever expands, consider per-recipient consent, timezones, isolation and cost limits. There is no implementation, migration, extra recipient, fan-out or user management work in Phase 2.
