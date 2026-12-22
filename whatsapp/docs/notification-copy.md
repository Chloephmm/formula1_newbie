# Agent lab and template inventory

Run `python -m notifications.evals.run` from `whatsapp/` to exercise two prompt versions on twelve mocked cases each. These checks exercise contract handling. They cannot score a real model's humour or reasoning. Keep provider and owner credentials out of the lab.

Only after authorizing paid inference, run `python -m notifications.lab --kind weekend --version v1 --allow-three-paid-calls` in an isolated environment with an OpenAI key. Repeat with race or v2 only within the chosen budget. Each run allows at most three [Responses API](https://developers.openai.com/api/docs/quickstart) calls to [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna), with strict JSON schemas, no storage and a 220-token output ceiling per call. Record acceptance, false positives, factual errors, joke quality, repetition, latency and actual usage. Do not publish a draft automatically.

The separate job uses the same repository and root `whatsapp`. Install from `notifications/` with `python -m pip install -r requirements.txt` in its own environment, then run from `whatsapp/` with `uvicorn notifications.job:app --host 0.0.0.0 --port $PORT --no-access-log`. Expose only signed POST /prepare. A positive JOB_MONTHLY_LIMIT authorizes that many preparation attempts per database month. The default is zero. Configure a provider budget as well. Failures and timeouts consume the lease. Never replay an uncertain paid attempt automatically.

The researcher selects a lookup on a verified GP. Code supplies the evidence. The writer chooses an inventory ID or creates private lab copy. The reviewer checks the rendered preview. A rejected or missing preparation can use only an eligible neutral fallback. The sender supplies GP name and New York start directly from the calendar.

Example inventory for WA_TEMPLATES and JOB_TEMPLATES follows. Both examples are unapproved. Store as a JSON array in the host configuration. Use the exact approved body and category. Only mark neutral alternatives after review. If the only approved variant is neutral, it can also serve as the normal choice.

```json
[
  {"name":"f1_weekend","kind":"weekend","category":"marketing","language":"en","approved":false,"neutral":false,"body":"🏁 Box, box! It’s {{1}} weekend. Lights out {{2}}. Fresh tyres ready. How about snacks? Reply STOP to mute."},
  {"name":"f1_race","kind":"race","category":"marketing","language":"en","approved":false,"neutral":false,"body":"🚦 The couch is on pole. The {{1}} starts {{2}}. Last call for a snack pit stop! Reply STOP to mute."}
]
```

The two literal placeholders must appear once in order. Marketing requires confirmed onboarding and explicit WA_MARKETING and JOB_MARKETING enablement. There is no free-form fallback or fallback to another template category. The provider still makes the final eligibility decision.
