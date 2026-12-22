# F1 Buddy on WhatsApp

Phase 2 lives in `formula1_newbie/whatsapp` on `feature3`. One configured Canadian owner can ask F1 questions and opt into two reminders per confirmed GP. No provider credentials are needed for the local demo. All sending and paid inference are off by default.

## Try it on Windows

Run from the repository root. Use Python 3.11+ and Node 22+.

```powershell
Set-Location whatsapp
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements.lock -e '.[test]'
npm --prefix edge ci
.\.venv\Scripts\python.exe -m app.cli --offline
```

Try `Next race prediction`, `What about Leclerc?`, `Mexico 2026 results` and `RESET`. Enter a blank line to exit. This CLI uses a small synthetic fixture for the walkthrough. Live chat uses the existing site and Jolpica.

```powershell
.\.venv\Scripts\python.exe -m app.reconcile --dry-run
.\.venv\Scripts\python.exe -m notifications.evals.run
.\.venv\Scripts\python.exe -m pytest -q
npm --prefix edge run check
npm --prefix edge test
```

The dry run displays two UTC targets for one synthetic GP. The evaluation uses mocked responses. PostgreSQL tests use a temporary database per test. On Windows install the test binaries locally with `npm install --prefix .pgtools --ignore-scripts @embedded-postgres/windows-x64`. Alternatively set `WA_TEST_DATABASE_URL` to a disposable local PostgreSQL admin database with permission to create and remove test databases. Without either option the database tests skip. Never use your dashboard or live database for tests.

## Where things run

| Component | Responsibility |
|---|---|
| `edge/` | Authenticate Meta, filter one owner, persist STOP immediately, enqueue requests and check anonymous due times every minute |
| `app/main.py` | Signed FastAPI routes, conversation state, deterministic answers, verified delivery and status callbacks |
| `app/sources/` | Read the [website API](../web/app/api/f1-buddy/route.ts) for five topics. Use bounded Jolpica requests for calendars, results and stale standings. |
| `app/reconcile.py` | Plan 14 days ahead, issue a fresh opaque key for a changed start and recheck calendar, consent, clock and template before dispatch |
| `notifications/job.py` | Separate authenticated preparation process. Researcher, copywriter and reviewer have no WhatsApp credentials. |
| [GitHub workflow](../.github/workflows/whatsapp-reminders.yml) | Request reconciliation every six hours once enabled. Manual requests are dry runs. |

Chat commands are `HELP`, `SUPPORT`, `RESET`, `ALERTS`, `CONFIRM ALERTS`, `STATUS`, `STOP` and `START`. STOP suppresses replies and pending alerts. START restores chat only. The next opt-in requires a new ALERTS disclosure and confirmation. No transcript is stored in PostgreSQL. Queue entries temporarily contain message text and the sender for verification.

The [prediction reader](../web/lib/chatbot/prediction-feed.ts) on the website reads Streamlit publications from `main`. WhatsApp does not run ML, infer missing probabilities or maintain a second forecast cache. A verified match is required for an upcoming prediction.

**Scheduling is inactive on this branch.** The scheduled workflow needs the repository's default branch, currently `main`, and the job is restricted to `feature3`. A workflow present only on this branch cannot be dispatched through GitHub either. Review the restriction before any future rollout. Opt-in reconciliation alone covers at most 14 days.

See [provider setup](docs/provider.md), [copy and agents](docs/notification-copy.md), [pilot evidence](docs/pilot-results.md), [operations](docs/runbook.md) and the [implementation checklist](../docs/superpowers/plans/2026-12-21-phase-2-whatsapp.md).
