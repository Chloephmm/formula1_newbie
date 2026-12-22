# Operating the WhatsApp pilot

All automated targets use America/New_York. Friday is 10 a.m. Ordinary Sunday races use eight elapsed hours before the start. Saturday starts at or after 9 a.m. use 8 a.m. Saturday. Earlier Saturday starts and Sunday starts before 8 a.m. use 8 p.m. the previous evening. An unusual race day requires review. The Worker prepares an hour ahead, warms Render two minutes ahead and retries eligible due checks for less than ten minutes. No sends at or after the start.

## Troubleshooting

- Check /health, then verify signed receipts, database connectivity, schedule coverage and trigger history. GitHub scheduling remains inactive on feature3. A manually invoked dry run cannot enable delivery.
- Configure monitoring for queue age, dead letters, repeated 503s, failed STOP persistence, missing reconciliations, and stuck submitting or running records. Do not forward raw event bodies to logs. Keep statuses enabled during an incident.
- On a STOP persistence failure the Worker requests a retry and sets the KV flag `stop-uncertain`. Disable sends immediately. Verify the STOP in Neon and cancelled reminders before clearing the flag. KV propagation can lag. Never treat KV as proof of consent. START does not reactivate reminders.
- A missing calendar invalidates pending hints. Preserve the dated cache for diagnosis. Check the published season, start times and circuit IDs. Never infer a start from a Friday or Sunday. A changed start invalidates the previous key. Resolve circuit changes or renumbering manually.
- Check the access token and permissions on check_token errors. Treat provider timeout, an interrupted submission and a missing callback as uncertain. Inspect signed callbacks and provider logs before manual intervention. A provider acceptance is distinct from delivery. Do not automatically resubmit an uncertain attempt.
- Inspect preparation traces by opaque hint only. Compare prompt versions, evidence, reviewer codes, token counts, model and latency. Reconcile prunes old inbox and settled chat delivery metadata after 30 days. Context expires after 24 hours. Retain reminder evidence through the season and consent evidence according to the applicable retention policy.

## Rollback

Turn off WA_ALERTS, WA_CHAT and WA_SAMPLE on the service. Set JOB_MONTHLY_LIMIT to zero. Cancel pending reminders in the dedicated WhatsApp database and clear the due key in Worker KV. Disable reconciliation and cron triggers. Leave the webhook, queue and callback handler available for STOP and delivery events until settled. Already submitted messages may still arrive. Review outstanding attempts before restart. Use a clean database and new consent before changing owners. No change to the website, published forecasts or prediction pipeline is required.
