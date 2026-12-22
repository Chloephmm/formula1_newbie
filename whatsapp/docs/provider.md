# Single-owner setup

No account, number purchase, deployment, template registration or live send is part of local setup.

1. Start in the [Meta developer test dashboard](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started). Verify only your Canadian recipient. Use a separate sender. Canadian and US numbers share +1. Verify the country yourself and configure the exact E.164 number on both sides. Record account and phone-number IDs in secrets. Confirm the supported Graph version and permissions for the test account. A short-lived dashboard token can expire before a scheduled run.
2. Provision a dedicated Neon test database with TLS and a pooled runtime URL. Apply [001_whatsapp.sql](../migrations/001_whatsapp.sql) once with the migration owner. Create restricted, non-owner logins `wa_service`, `wa_edge` and `wa_job` and apply [roles.sql](../migrations/roles.sql). Use a distinct database and credentials for registered delivery. Never apply either script to the prediction database.
3. When authorized, use [render.yaml](../render.yaml) on `feature3`, root `whatsapp`. The public health check is `GET /health`. For local API development run `python -m uvicorn app.main:app --no-access-log` in the virtual environment. Set environment variables through the host. The app does not automatically load .env files.
4. Create Cloudflare queues `whatsapp-owner` and `whatsapp-owner-dead`, provision KV and replace the sentinel ID in [wrangler.jsonc](../edge/wrangler.jsonc). Install with `npm ci` in `edge/`. Use a distinct long random secret of at least 32 characters for each signed channel. Use HTTPS origins without trailing slashes.
5. Set Meta's callback to the Worker's `/webhook`. Configure the matching verification token and subscribe to messages and delivery updates. Verify challenge, signature, sender identity, duplicate handling and STOP with test resources before enabling anything else.
6. When authorized for a phone test, enable chat only. Try HELP and all five topics. Send ALERTS and review the disclosure before CONFIRM ALERTS. Test STOP, START and a new opt-in. For a separately authorized developer sample only, enable WA_SAMPLE on a test sender with consent and run `python -m app.sample --at <aware-ISO-time> --send-test-template-to-owner` for a time within one hour. The process must remain running. It uses only Meta's unmodified hello_world en_US sample if available. Disable sample mode afterwards.
7. Check custom approval independently for both F1 templates, including names, categories, variables, language, sender, billing eligibility and route. Test delivery outside the service window on a confirmed race weekend. Sample success does not establish custom-template eligibility. Keep alerts off until these checks and an authorized test window. If custom delivery is unavailable, keep copy in the lab. Only consider a registered business sender after reviewing actual costs and eligibility.

## Secret placement

| Host | Values |
|---|---|
| Render service | [WA_ settings](../.env.example). WA_DATABASE_URL uses wa_service. WA_KV_URL is the full Worker https URL ending in /hints. WA_GRAPH_VERSION must be pinned to a supported version. WA_SUPPORT is your chosen support address. No model key. |
| Worker | ACCOUNT_ID, PHONE_ID, OWNER matching the service, APP_SECRET, VERIFY_TOKEN, STOP_DATABASE_URL using wa_edge, SERVICE_URL, SIGNING_KEY matching WA_SIGNING_KEY. Optional JOB_URL and JOB_SIGNING_KEY. |
| GitHub Actions | WA_SERVICE_URL and WA_SCHEDULER_KEY matching the service. No provider or database credentials. |
| Isolated preparation host | JOB_DATABASE_URL using wa_job, JOB_SIGNING_KEY, JOB_TEMPLATES, JOB_MONTHLY_LIMIT, JOB_MARKETING and OPENAI_API_KEY. No WA_TOKEN, recipient, sender or service database login. |

Set WA_CHAT, WA_SAMPLE, WA_ALERTS, WA_MARKETING and WA_REGISTERED explicitly. Keep sample mode off on a registered sender. WA_REGISTERED indicates the operator's configured sender type. Confirm the real Meta account matches that choice. The approval inventory is operator-maintained. Disable withdrawn or reclassified templates immediately. Never put tokens, phone numbers or real messages in Git or test fixtures.
