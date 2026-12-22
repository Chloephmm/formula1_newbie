# F1 Buddy Phase 2 WhatsApp Implementation Plan

> **Work only in `formula1_newbie` on the existing `feature3` branch.** Use the current checkout for all Phase 2 work. This plan does not authorize commits, deployments or live sends.

**Goal:** Practice AI engineering with three notification agents that prepare two pre-race alerts per eligible Grand Prix for the owner's Canadian WhatsApp number. Keep occasional five-topic chat rule-based.

**Architecture:** Start with Meta’s test sender, a mock clock and a private notification preparation job. A Race Researcher, Copywriter and Reviewer produce a validated reminder selection. Keep AI out of chat, scheduling decisions and final dispatch. Use the existing website, Neon and the signed webhook queue. Verify the real custom templates before deciding whether to register a separate production sender.

**Tech stack:** Python 3.11+, FastAPI, Uvicorn, Pydantic, HTTPX, psycopg 3, PostgreSQL, Meta WhatsApp Cloud API, Meta Marketing Messages API for eligible marketing templates, Cloudflare Workers/Queues/KV, pytest, TypeScript and Vitest. OpenAI Responses API and GPT-6 Luna are isolated to a notification preparation job. No model access in the webhook, chat service or sender.

---

[Read the design, data sources, sample messages, cost assumptions and vendor references](../specs/2026-12-21-phase-2-whatsapp-design.md)

## Ownership and rollout

**Updated December 21, 2026.** One owner, one exact Canadian E.164 recipient secret, one separate business sender, one New York timezone. Do not add accounts, public enrollment, group support or recipient iteration. At the edge and immediately before sending, enforce the configured owner. Reject any other From address even when its +1 prefix matches. Route every outbound template to the configured owner only. Never accept a destination supplied by chat, scheduler or queue.

### Repository boundaries

Use the single checkout at `C:/Users/user/Documents/Projects/F1_Dec1/formula1_newbie`. Keep the WhatsApp service independently deployable within this repository.

| Path from the repository root | Phase 2 scope on `feature3` |
|---|---|
| `whatsapp/` | Create the Python service, notification agents, isolated dependencies, migrations, tests, service docs and Render configuration here. |
| `whatsapp/edge/` | Keep the Cloudflare Worker, queue, clock, package manifest and tests together. |
| `.github/workflows/whatsapp-reminders.yml` | Add the reconciliation workflow here. Preserve all existing workflows. |
| `docs/superpowers/` | Maintain this plan and its companion design. |
| `web/`, `streamlit_app/`, `ml/` | Read only. Preserve Phase 1, prediction logic, strategy, artifacts, website configuration and existing databases. |

Read published Streamlit forecasts from `main` through the existing F1 Buddy API. Keep WhatsApp state in its own Neon database or schema. Do not create another repository, worktree or branch.

**Execution order for this notification-first pilot.** Begin with A and the owner/consent tables in B1. Build the local calendar, timing fixtures and three-agent lab in D before full chat. Wire C using the Meta test sender, then exercise the scheduler and the outside-window check. Complete B2–B3 for occasional chat. E is optional until ongoing delivery is wanted. The lettered sections group related files.

| Checkpoint | Active capability | Exit evidence |
|---|---|---|
| A · Feasibility | Read-only website and sender review | API contract recorded, recipient market checked, sender and template decisions documented |
| B · Local rules | Owner state and occasional chat | No generative chat, confirmed data sources and bounded context |
| C · Meta test sender | One verified Canadian recipient | Scheduled sample and separate evidence for custom-template eligibility |
| D · Agent lab and scheduler | Three real model roles with a mock sender | Evaluated drafts, two eligible targets, no extra messages |
| E · Registered pilot | Eligible reminders live | Both approved templates delivered to the opted-in test recipient, callback and cancellation evidence recorded |

The first milestone requires no purchase of a phone number. Start with offline fixtures and a test account. Keep the end-to-end test and production readiness outcomes separate.

## A · Confirm inputs and isolate the service

- [ ] **0. Verify the checkout before implementation.** Run this read-only check before editing service files and again before handoff. Preserve existing changes. Compare the final status with the initial status and confirm that all Phase 2 edits stay within the paths above.

```powershell
$repo = 'C:/Users/user/Documents/Projects/F1_Dec1/formula1_newbie'
$root = git -C $repo rev-parse --show-toplevel
if ($LASTEXITCODE -ne 0 -or $root -ne $repo) {
    throw "Expected the formula1_newbie repository root at $repo."
}
$branch = git -C $repo branch --show-current
if ($LASTEXITCODE -ne 0 -or $branch -cne 'feature3') {
    throw "Expected feature3 in $repo. Check the branch before editing."
}
git -C $repo status --short --branch
```

- [ ] **1. Verify sources.** In `formula1_newbie`, review `web/app/api/f1-buddy/route.ts`, `web/lib/chatbot/{types,responder,prediction-feed,published-predictions}.ts`, `web/lib/{stats,jolpica}.ts` and the current published data on GitHub. Check a live read-only request for each topic. Use only public F1 questions. Run this example in PowerShell.

```powershell
Invoke-RestMethod -Method Post -Uri 'https://formula1-newbie.vercel.app/api/f1-buddy' -ContentType 'application/json' -Body '{"message":"Show the latest F1 Buddy prediction"}' | Select-Object intent,heading,body,context,sourceUpdatedAt
```

Expect a prediction intent with a named publication or an explicit unavailable reason. Repeat with “Next race”, “Constructor standings”, “Lewis Hamilton career statistics”, “Mercedes team” and one named archive. Verify a 500-character limit, unavailable responses, returned context, API reachability and production URL. If the endpoint is absent or incompatible, stop live integration and document the discrepancy. Do not scrape the page or replace forecasts with model output.

- [ ] **2. Test sender first** in `whatsapp/docs/provider.md`. Create a Meta developer app with WhatsApp test resources when setup is authorized. Record the test account ID and phone number ID in configuration. Add and verify only the Canadian owner. Test an available sample message and a webhook response. Use an authorized system-user token for automation, with expiry and permissions checked. Check whether this account offers custom F1 template creation, approval and the correct delivery route. Keep chat, lab, test delivery and registered delivery as separate switches. No phone purchase, billing enrollment or live delivery during planning.
- [ ] **3. Create** `whatsapp/pyproject.toml`, `whatsapp/app/__init__.py`, `whatsapp/app/config.py`, `whatsapp/.env.example`, `whatsapp/.gitignore`, `whatsapp/README.md` and `whatsapp/tests/test_config.py`. Start with a failing test that live chat rejects missing sender, owner, support contact, database or signing keys and that alerts require approved template configuration. Separate chat and reminder switches. Default all sending off. Install and lock only the independent service dependencies. Use test extras for pytest, pytest-asyncio and respx. Include timezone data for Windows.
- [ ] **4. Set up local checks.** Use `$repo` from step 0. After this step, paths and commands are relative to `whatsapp/` unless explicitly marked as repository paths.

```powershell
Set-Location -LiteralPath (Join-Path $repo 'whatsapp')
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\.venv\Scripts\python.exe -m pytest -q tests/test_config.py
```

The last command must pass with test secrets and zero network calls. Enforce a single recipient secret and reject an array, CSV, missing number or sender equal to the owner. Use distinct test and production Neon databases. Keep `.env`, logs, virtual environments and credentials out of Git.

## B · Build local chat before WhatsApp transport

### 1. Define commands, state and agent contracts

Create `app/contracts.py`, `app/commands.py`, `app/store.py`, `migrations/001_whatsapp.sql` and `tests/test_state.py`. For each task below, first run the named test against the missing behavior, implement the smallest passing change, then rerun the same test.

- [ ] Test that two concurrent claims for the same inbound WhatsApp message ID result in one processing lease. A retry may resume an expired pre-send lease. A previously submitted or uncertain send must never be sent blindly a second time.
- [ ] Create the following tables with UTC timestamps and parameterized database access. Use a restricted schema owner for migrations and a service role for runtime. Avoid holding a transaction open during provider calls.

```sql
CREATE TABLE owner_state (
  singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton), consent_state text NOT NULL DEFAULT 'off',
  disclosure_version text, consent_at timestamptz, stopped_at timestamptz,
  last_inbound_at timestamptz, context jsonb, context_until timestamptz
);
INSERT INTO owner_state (singleton) VALUES (true);
CREATE TABLE consent_event (
  message_id text PRIMARY KEY, action text NOT NULL, disclosure_version text NOT NULL,
  occurred_at timestamptz NOT NULL
);
CREATE TABLE inbox (
  message_id text PRIMARY KEY,
  state text NOT NULL, lease_until timestamptz, reply_id text UNIQUE,
  received_at timestamptz NOT NULL, updated_at timestamptz NOT NULL
);
CREATE TABLE reminder (
  season int NOT NULL, round_no int NOT NULL,
  kind text NOT NULL CHECK (kind IN ('weekend','race')), due_at timestamptz NOT NULL,
  state text NOT NULL, generation int NOT NULL DEFAULT 1,
  start_at timestamptz NOT NULL, circuit_id text NOT NULL,
  PRIMARY KEY (season,round_no,kind)
);
CREATE TABLE delivery (
  attempt_id uuid PRIMARY KEY, logical_key text NOT NULL, generation int NOT NULL,
  provider_message_id text UNIQUE, state text NOT NULL, error_code text,
  updated_at timestamptz NOT NULL, UNIQUE (logical_key,generation)
);
CREATE TABLE source_cache (
  cache_key text PRIMARY KEY, payload jsonb NOT NULL, fetched_at timestamptz NOT NULL,
  expires_at timestamptz NOT NULL
);
CREATE TABLE usage_counter (
  bucket text PRIMARY KEY, used int NOT NULL, expires_at timestamptz NOT NULL
);
```

- [ ] Use the singleton owner row for consent and context. Log opt-in and STOP in the append-only consent table without the phone. The Worker uses a narrowly scoped database operation to apply a verified STOP before acknowledging, even during Render sleep. Reject stale state reversals and deduplicate repeated STOP. If state cannot be persisted, return a retryable failure and block sends while consent is uncertain.
- [ ] Define validated request fields for topic, operation, event name, season, driver/team, and requested forecast aspect. Define result fields for text, source, freshness, event and optional next context. Reject unknown keys. Support HELP, SUPPORT, RESET, ALERTS, explicit confirmation, STATUS, STOP and START without an LLM. START alone restores messaging eligibility and does not silently subscribe to alerts. RESET clears memory only. Keep an allowlisted support contact in configuration.
- [ ] Run `.\.venv\Scripts\python.exe -m pytest -q tests/test_state.py`. Verify 24-hour context expiry, opt-out races, duplicate handling, Jolpica rate counters and one-user isolation with a temporary PostgreSQL schema.

### 2. Connect existing sources and chat handlers

Create `app/sources/website.py`, `app/sources/jolpica.py`, `app/handlers/race.py`, `app/handlers/stats.py`, `app/handlers/prediction.py`, `app/formatting.py`, `tests/test_sources.py`, `tests/test_handlers.py` and `tests/fixtures/`. Use synthetic or redacted fixtures, including two different GPs. Do not pin assertions to a changing production race.

- [ ] Contract-test the website adapter. Use a fixed HTTPS origin and route, bounded timeout, no arbitrary redirects and validated `ChatReply` sections. Convert a driver or team query into a canonical site question. Verify the expected intent and requested subject. A mismatch prompts clarification. Do not pass provider IDs, the user address or a transcript to the site.
- [ ] Implement the calendar and actual-results adapter. Limit direct calls to 1/second and 60/hour using shared counters. Include a descriptive User-Agent. Use a five-second per-attempt timeout, bounded retry with Retry-After for 429 and backoff for 5xx/timeouts. When a delay exceeds the request budget, return the dated cache or a short unavailable response. Reject missing timestamps and mismatched seasons/rounds. Test 403, 429, invalid data, empty pages, year rollover and cache reuse.
- [ ] Implement Race and Stats using the design’s source order. Include a test where the stats sync failed after a GP. A dated snapshot remains visibly dated and fallback driver profiles do not become current standings. Use the actual result only for its matching session.
- [ ] Implement Prediction as a caller of the existing website route. For “next”, require an upcoming verified calendar match. For named events preserve season and event, including follow-ups. Keep the website’s qualifying mode, source time, probability values, availability and cache labels. If the forecast is missing, request an actual result separately when available for a completed race. Never manufacture a forecast or winner odds.
- [ ] Run `.\.venv\Scripts\python.exe -m pytest -q tests/test_sources.py tests/test_handlers.py`. Require correct handling of a previous-week valid forecast, stale completed GP, wrong future GP, actual vs predicted qualifying, missing history, archive mismatch and a website outage.

### 3. Keep every chat path deterministic

Create `app/orchestrator.py`, `app/cli.py` and `tests/test_orchestrator.py`. Keep the existing website parser as the source of topic handling.

- [ ] Test clear phrases, mixed requests, misspellings, ambiguous drivers, pronouns, unknown text, outages and messages asking to ignore the rules. Stub the website and Jolpica and fail on any other network destination. Assert zero inference calls and verify the service starts with no OpenAI key.
- [ ] Process exact commands first. Normalize whitespace, aliases and approved follow-ups. Pass the bounded question and valid prediction context to the existing rule-based site route. Validate its intent, route each response to Race, Stats or Prediction formatting, and use a second factual lookup only for explicit mixed questions. Never send the text to a model.
- [ ] On ambiguity, ask one fixed clarification such as “Austin, Miami or Las Vegas?” On unsupported input show the five-topic menu. On missing data preserve the unavailable or dated response. Never fall back to generative chat.
- [ ] Run `.\.venv\Scripts\python.exe -m pytest -q tests/test_orchestrator.py` and `.\.venv\Scripts\python.exe -m app.cli --offline`. Try “Next race prediction” → “What about Leclerc?” → “Mexico 2026 results” → “RESET”. Confirm the event is carried only to relevant follow-ups and no messages are sent.

## C · Verify WhatsApp chat with a sleeping host

Create `edge/src/index.ts`, `edge/wrangler.jsonc`, `edge/package.json`, `edge/test/webhook.test.ts`, `app/main.py`, `app/meta_gateway.py`, `tests/test_delivery.py`, and `render.yaml` under `whatsapp/`.

- [ ] Use a single public HTTPS callback. On GET validate subscription mode and the verification token, then return the challenge. On POST verify the raw-body signature with Meta’s app secret before parsing. Inspect every entry and change in batched JSON, verify WhatsApp account and phone-number ID, match the owner number for inbound messages and known outbound IDs for status events. Persist STOP first. Acknowledge allowed messages after durable enqueue, respond 200 to irrelevant valid events, reject invalid signatures and signal transient persistence errors for retries. Subscribe to messages and delivery statuses.
- [ ] Use a single queue consumer with batch size one, bounded retries, a dead-letter queue and authenticated delivery to Render. Allow 100 seconds for a cold start. Require a structured receipt, not simply HTTP 200 from a loading page. Reject unsigned internal requests and stale or replayed delivery signatures. Use one processing lease per inbound message ID. Set a short maximum age for chat replies and process consent events independently. Cloudflare Free retains queued items for 24 hours. Alert on dead letters or delayed opt-outs.
- [ ] Implement internal authenticated inbound, status, reconcile and due endpoints plus public health. Send rule-based chat via the versioned Graph API POST /{phone-number-id}/messages with messaging_product=whatsapp, type=text and the fixed owner as destination. Enforce the 24-hour reply window from the last verified user event, using message time rather than queue receipt time. Save the returned WhatsApp message ID and reconcile signed delivered, read and failed statuses idempotently. Quarantine uncertain sends.
- [ ] When deployment is authorized, configure Render to use `Chloephmm/formula1_newbie` on `feature3` with root `whatsapp`, build `python -m pip install .`, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT` and a Free web instance. Keep the Render configuration at `whatsapp/render.yaml` and the Worker project at `whatsapp/edge/` relative to the repository root. Leave Vercel and Streamlit deployment settings unchanged. Use Neon TLS and pooled connections. Keep all durable state off the local disk. Paid upgrade changes the instance plan only.
- [ ] Store app secret, webhook verify token and restricted STOP writer credentials at the edge. Use a suitable production access token with whatsapp_business_messaging permission on Render. Keep template management credentials separate. Pin a supported Graph API version. Configure account ID, sender phone-number ID, owner number, approved template names/languages, database URL, support contact, internal signing keys and independent chat and alert switches. Keep secrets and raw messages out of logs. Clear prior owner state before a number change.
- [ ] Run `npm --prefix edge test` and `.\.venv\Scripts\python.exe -m pytest -q tests/test_delivery.py`. Verify one reply for replayed webhooks and one persisted STOP for duplicate events, even with a sleeping Render instance. Test a second phone, invalid signature, queue failure, fake 200 loading page, provider timeout and delayed callback.
- [ ] Connect the Meta test number to the edge after local acceptance. Let Render sleep for over 15 minutes, then send a question from the verified owner. Record webhook acknowledgement time, answer latency and one delivered message ID. Target acknowledgement under two seconds, one response within two minutes of cold start and under 15 seconds warm. Treat these as test targets, not guarantees. Run all five topics and an unavailable prediction through the phone.

- [ ] Verify the clock locally with synthetic races and mocked delivery. In a separate explicitly enabled developer test, schedule an available sample to the sole verified owner. Keep it separate from race alerts and never insert sports content into an unrelated template. Record the returned message ID and delivered event. A dashboard token expiring before dispatch must produce a clear diagnostic.
- [ ] **Deciding test.** Check the status, language and allowed template route of each F1 reminder in the test account. For eligible test sends, use the next real pre-race slots after the 24-hour service window has closed and verify each delivery without requiring the owner to start a chat. Keep start and consent checks enabled. If only examples are available, record “scheduler tested, custom unattended alerts unverified” and keep the F1 copy local. A sample success or an in-window reply is insufficient evidence. Never promise that test credentials will last the season.

## D · Pre-race reminders only

Create `app/reminders.py`, `app/reconcile.py`, `app/templates.py`, `docs/notification-copy.md`, `edge/src/clock.ts`, `edge/test/clock.test.ts`, `tests/test_reminders.py`, `tests/test_templates.py` and `tests/test_reconcile.py` inside `whatsapp/`. Create `.github/workflows/whatsapp-reminders.yml` at the `formula1_newbie` repository root. Extend the gateway and Worker configuration from C. Keep all tests offline by default.

### 1. Build and evaluate three notification agents

- [ ] Create an isolated `notifications/` job with its own dependencies, `notifications/prepare.py`, `notifications/contracts.py`, `notifications/agents/{researcher,copywriter,reviewer}.py`, `notifications/prompts/{researcher,copywriter,reviewer}.md`, `notifications/evals/cases.json`, `tests/test_notification_agents.py` and `docs/notification-copy.md`. Only this job gets the OpenAI key. It has no recipient address or messaging credentials. Keep the public F1 source read-only.
- [ ] Start with mocked model outputs, clock and tools. Use the Responses API with `gpt-6-luna`, `store=false`, reasoning effort none and strict typed output. Execute the following three roles sequentially on a single fixed GP record. A deterministic orchestrator issues one bounded request per role. Supply validated factual inputs before each call. For tool practice let the researcher select one allowlisted lookup, run it in code and pass the checked evidence to the writer without another completion.

| Role | System prompt | User content supplied by code | Expected structured output |
|---|---|---|---|
| Race Researcher | “Choose a relevant F1 theme and one allowed evidence lookup for this event. Abstain if the event is ambiguous. Never create a date or result.” | Verified event ID, alert kind, circuit and allowed lookup names | lookup from circuit, schedule or none, theme, abstain |
| Copywriter | “Use one playful race-engineer joke. In lab mode draft with the two literal variables. In selection mode choose only an approved candidate for this alert kind. Never change facts.” | Verified evidence and ID, mode, eligible variant IDs and wording, previous variant | variant ID or lab draft, evidence ID and reason code |
| Reviewer | “Independently compare the preview with the source. Reject invented details, timing errors, wrong GP, repeated jokes or the wrong reminder kind. Do not rewrite or send.” | Original record, approved inventory and rendered preview, without sender or recipient details | pass boolean and bounded reason codes |

- [ ] For the lab, use the system/user authoring example in the design to create alternative drafts. Review copy manually before any submission. In live preparation the writer selects only an active approved name and language for the right kind. Preserve verified placeholders and validate the selected ID again in code. With a single eligible variant, use the only option or evaluate alternatives privately. Do not send generated text through a variable.
- [ ] Keep a single preparation record keyed by season, round, kind and schedule generation. Store status, prompt versions, evidence IDs, variant ID, reviewer codes, latency, model version and token counts. No owner phone, credentials or transcript. A separate preparation lease prevents concurrent paid runs. The sender checks that the selected ID still belongs to that generation and remains approved. Accept no model-supplied routing or time data.
- [ ] Run a local evaluation set including stale data, wrong GP, invented results, unapproved IDs, broken variables, timezone changes, previous-evening wording, repeated jokes, malicious tool content, STOP and unavailable model. Require zero unsupported facts or unauthorized variants in accepted output. Compare two prompt versions on the same fixtures for validity, humour, repetition, latency and spend. Report false positives and failures separately. Run the model-backed lab with an explicit small budget and fake delivery. Never send evaluation messages to WhatsApp.
- [ ] Run `.\.venv\Scripts\python.exe -m pytest -q tests/test_notification_agents.py`. Expect three model responses per eligible reminder when all roles run, none for duplicate preparations, idle ticks or chat. Timeout, malformed output, rejection or a missing preparation permits a neutral approved fallback only when every other eligibility check succeeds. Without an approved fallback, skip.

### 2. Calculate a pair only from a verified GP

- [ ] Write failing fixtures first. Select only official championship race records with a season, round, stable circuit identity and a confirmed timezone-aware start. Reject testing, practice, sprint, qualifying, cancelled, postponed-without-new-time and malformed entries before calling this function. Deduplicate the same event across sources. Never infer an event from the day of the week.
- [ ] Implement the following reference calculation. The eight-hour rule applies to ordinary Sunday races, even if it lands overnight. The 8 a.m. Saturday and 8 p.m. previous-evening slots and cutoffs are proposed defaults for the owner's exceptions. Friday uses its own DST offset.

```python
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
UTC = timezone.utc

def targets(start: datetime) -> tuple[datetime, datetime]:
    if start.utcoffset() is None:
        raise ValueError("Missing verified start time zone")
    start = start.astimezone(UTC)
    local = start.astimezone(NY)
    day = local.date()
    if local.weekday() not in (5, 6):
        raise ValueError("Unexpected local race date needs review")
    friday = day - timedelta(days=local.weekday() - 4)
    weekend = datetime.combine(friday, time(10), tzinfo=NY).astimezone(UTC)
    if local.weekday() == 6 and local.hour >= 8:
        race = start - timedelta(hours=8)
    elif local.weekday() == 5 and local.hour >= 9:
        race = datetime.combine(day, time(8), tzinfo=NY).astimezone(UTC)
    else:
        race = datetime.combine(day - timedelta(days=1), time(20), tzinfo=NY).astimezone(UTC)
    if not weekend < race < start:
        raise ValueError("Invalid reminder order")
    return weekend, race

def due(now: datetime, target: datetime, start: datetime) -> bool:
    if any(t.utcoffset() is None for t in (now, target, start)):
        return False
    now, target, start = (t.astimezone(UTC) for t in (now, target, start))
    return target <= now < min(target + timedelta(minutes=10), start)

def utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

# Synthetic UTC timestamps, including the spring and fall clock changes.
for start, friday, race in [
    ("2027-03-14T15:00Z", "2027-03-12T15:00Z", "2027-03-14T07:00Z"),
    ("2027-07-11T18:00Z", "2027-07-09T14:00Z", "2027-07-11T10:00Z"),
    ("2027-11-07T17:00Z", "2027-11-05T14:00Z", "2027-11-07T09:00Z"),
    ("2027-07-10T20:00Z", "2027-07-09T14:00Z", "2027-07-10T12:00Z"),
    ("2027-07-11T05:00Z", "2027-07-09T14:00Z", "2027-07-11T00:00Z"),
    ("2027-07-10T07:00Z", "2027-07-09T14:00Z", "2027-07-10T00:00Z"),
]:
    first, second = targets(utc(start))
    assert (first, second) == (utc(friday), utc(race))
    assert due(second, second, utc(start))
    assert not due(second + timedelta(minutes=10), second, utc(start))
    assert not due(utc(start), second, utc(start))
```

- [ ] Include no-race January, testing-only February, a synthetic month with one actual GP, March’s two weekends, a sprint weekend, back-to-back GPs, a month boundary and the Las Vegas Saturday case. Expect 0, 0, 2 and 4 planned sends in the first four fixtures. A complete synthetic 24-GP season must yield 48 logical slots before eligibility checks. Compare to the actual season when confirmed data is published. The December 21 Jolpica check returned zero 2027 rows. Treat that as missing coverage and surface a diagnostic, without sending the owner any calendar-status WhatsApp messages.

### 3. Reconcile and dispatch

- [ ] Build and test reconciliation on `feature3`. Refresh a rolling 14-day calendar on opt-in and support a local dry run. On an unavailable feed, preserve known-good data for diagnostics and mark dispatch unverified. Retry on the next check. Do not treat missing data as a cancellation or an empty confirmed season.
- [ ] Define the new `formula1_newbie` workflow on `feature3` with schedule `17 */6 * * *` UTC, a manual dry run, read-only permissions, a single concurrency group and authenticated bounded calls to Render. Restrict runs to `refs/heads/feature3`. Use `whatsapp/` as the working directory for service commands.
- [ ] **Verify scheduling separately.** The default branch is currently `main`. A workflow present only on `feature3` cannot run on GitHub's schedule. Record scheduled reconciliation as inactive and test locally from `whatsapp/` with `.\.venv\Scripts\python.exe -m app.reconcile --dry-run`. Before any future rollout, review the branch restriction and confirm a successful scheduled run. Leave the default branch unchanged and do not merge or push to enable scheduling.
- [ ] Store two keys per confirmed GP in Neon, one for each kind. Store UTC target, UTC start, verified circuit and generation. Mirror a compact nonpersonal list of due times and opaque keys in Workers KV. Authenticate KV updates. Change the generation on a moved start and invalidate old hints. Keep delivered slots closed. Flag a circuit change or round renumbering for review to avoid duplicates. Invalidate pending slots on STOP or confirmed cancellation.
- [ ] Add a Worker UTC Cron Trigger every minute. Only read the KV hint list when idle. One hour before an eligible slot, enqueue a preparation event for a dedicated job with a restricted database role. Skip on unknown calendar coverage, no consent, duplicate generation or no active race. At send time read only a validated result for that slot. For a matching slot, send an authenticated warm-up two minutes before target and enqueue a due event at target. Retry missed ticks only inside the ten-minute window. Queue delivery may repeat. The clock has no authority to choose a number, compose text or bypass a database check.
- [ ] At dispatch, refresh the calendar and confirm the same GP, circuit, generation and start. Fail closed on 403, 429, timeout, empty results or mismatch. Reserve a unique attempt transactionally and recheck consent, delivery switches, approval, current clock and `due` immediately before sending. Submit approved name, language, ordered body variables and the fixed Canadian owner via Meta. Use the Cloud API messages endpoint for utility. For marketing use the onboarded marketing_messages endpoint with product_policy=STRICT. Skip and report ineligible sends. Never substitute unapproved text or catch up late.
- [ ] Save the provider message ID once accepted. If acceptance is uncertain, reconcile from signed callbacks or provider logs before any retry. Never open another attempt just because a callback is late. Keep delivered, failed, blocked, skipped, unknown and cancelled outcomes distinct. Do not generate an extra “failure” alert on WhatsApp.
- [ ] Run `.\.venv\Scripts\python.exe -m pytest -q tests/test_reminders.py tests/test_templates.py tests/test_reconcile.py`, `npm --prefix edge test` and `.\.venv\Scripts\python.exe -m app.reconcile --dry-run`. Repeat the dry run. Assert no real submissions. Simulate delayed queues, two simultaneous workers, stale KV, race start during a retry, midweek time change, STOP after warm-up and provider timeout after acceptance. No double submissions, no sends at or after start, and no race-related delivery when there is no confirmed GP.

## E · Registered owner pilot and rollback

- [ ] Decide on a production sender only after the developer milestone. If ongoing alerts are wanted, confirm Meta account eligibility, an existing spare number capable of SMS/voice verification, payment method, category and API onboarding for both templates. Compare direct registration with Twilio’s managed route if no spare number is available. Keep the receiving number unchanged. Check actual sender costs before any purchase. Verify STOP and re-enrollment and record both production deliveries over a real GP weekend.
- [ ] Run the isolated pytest suite and Worker tests. Confirm one recipient, zero model calls in chat and final dispatch, no OpenAI credentials in the chat or sender deployment, three agent traces for successful preparation and zero additional runs after replay. Compare actual tokens and delivered messages with the 48-alert estimates.
- [ ] Record redacted evidence in `docs/pilot-results.md` including both expected UTC times, provider submissions, delivery outcomes, categories, costs and follow-up source after qualifying. The pilot passes when an eligible weekend yields two distinct pre-race deliveries, no extra alerts, and no changes to the ML pipeline or Phase 1. Document unknown delivery or late network arrival honestly.
- [ ] Document rollback in `docs/runbook.md`. Disable sends in Render first, invalidate unsent rows and KV hints, then disable scheduler triggers. Continue processing STOP and callbacks until settled. A submitted message cannot necessarily be recalled.

**Explicitly deferred** — A future version could support more recipients with isolated consent, state, timezones and budgets. No related implementation or database migration is part of this plan.
