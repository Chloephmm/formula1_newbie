# Phase 2 verification record

## Local and public read-only checks

| Check | Observation |
|---|---|
| Checkout | Existing formula1_newbie feature3 at 0da7152. No production application changes. |
| Website | Public API returned the expected intents for next race, constructor standings, Lewis Hamilton, Mercedes and prediction requests. A 501-character request returned HTTP 400. |
| Forecast | Next forecast was unavailable during inspection. Mexico 2026 resolved to the Streamlit archive with predicted qualifying and published podium values. |
| Calendar | The Python adapter parsed 23 entries for 2026, including a GP name with a location suffix. The 2027 request returned zero rows. Treat that season as unverified. A separate PowerShell request also encountered a provider challenge. |
| Schedule | Two identical dry runs produced Friday 2027-03-12 15:00 UTC and Sunday 2027-03-14 07:00 UTC for a synthetic 15:00 UTC Sunday start. No real submissions. |
| Database | Temporary local PostgreSQL databases exercised claims, STOP, re-enrollment, concurrent dispatch, generation changes, stale hints, timeouts and usage limits. Hosted Neon and production roles remain untested. |
| Automated tests | 55 Python tests and seven Worker tests passed. One Starlette warning concerns HTTPX TestClient deprecation. TypeScript, Ruff, Python compilation and dependency checks passed. |
| Agent lab | Two prompt versions × 12 synthetic contract cases passed with mocked outputs. The integration path used three mocked responses and a fake Meta submission. No provider spend, real humour scoring, or measured model quality. |

## Outstanding live pilot

**Scheduler tested locally, custom unattended alerts unverified.** There is no live deployment or active GitHub schedule. Before authorizing delivery, verify the exact recipient, account access, sender, token lifetime, template language, category, route and approval in Meta. Confirm the restricted Neon roles, signatures, queue retries and STOP during a cold start in a separate test environment.

Record the following without credentials, phone numbers, message bodies or full provider IDs.

| Evidence | Friday reminder | Pre-race reminder |
|---|---|---|
| Confirmed GP, UTC target and start | Pending | Pending |
| Consent, closed service window, approved template and category | Pending | Pending |
| Redacted submission reference and delivery callback time | Pending | Pending |
| Cold and warm latency, duplicate check | Pending | Pending |
| Model version, measured tokens and provider cost | Pending | Pending |
| Prediction source after qualifying | Pending | Pending |

Check that one eligible GP yields exactly two pre-race submissions and neither passes the start time. Verify a webhook acknowledgement under two seconds, a cold reply within two minutes after 15 minutes of sleep and a warm reply under 15 seconds. These are acceptance targets. Verify all five chat topics, missing forecasts and opt-out separately. See [provider setup](provider.md) and [rollback](runbook.md).
