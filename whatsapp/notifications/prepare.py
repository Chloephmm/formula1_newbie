import json
import os
import time
from pathlib import Path

import httpx

from app.templates import eligible, variables

from .agents.copywriter import write
from .agents.researcher import research
from .agents.reviewer import review
from .contracts import Result

MODEL = "gpt-6-luna"


def responses(role, inputs, schema, version):
    system = (Path(__file__).parent / "prompts" / (role + ".md")).read_text(
        encoding="utf8"
    )
    if version == "v2":
        system += " Check timing and reminder kind first. Prefer dry pit-wall humour."
    content = json.dumps(inputs, ensure_ascii=False)
    if len(content) > 4600:
        raise ValueError("Prompt budget exceeded")
    payload = {
        "model": MODEL,
        "store": False,
        "reasoning": {"effort": "none"},
        "max_output_tokens": 220,
        "input": [
            {"role": "system", "content": system},
            {"role": "user", "content": content},
        ],
        "text": {
            "format": {
                "type": "json_schema",
                "name": role,
                "strict": True,
                "schema": schema.model_json_schema(),
            }
        },
    }
    response = httpx.post(
        "https://api.openai.com/v1/responses",
        timeout=12,
        json=payload,
        headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
    )
    response.raise_for_status()
    data = response.json()
    if data["status"] != "completed":
        raise ValueError()
    parts = [
        c["text"]
        for item in data["output"]
        if item["type"] == "message"
        for c in item["content"]
        if c["type"] == "output_text"
    ]
    if len(parts) != 1:
        raise ValueError()
    return json.loads(parts[0]), data["usage"]


def prepare(
    race,
    kind,
    templates,
    model,
    *,
    lab=False,
    previous=None,
    version="v1",
    marketing=False,
):
    start = time.monotonic()
    trace = {
        "model": MODEL,
        "version": version,
        "roles": [],
        "input_tokens": 0,
        "output_tokens": 0,
        "codes": [],
    }
    result = Result(trace=trace)
    trace = result.trace

    def call(role, inputs, schema):
        trace["roles"].append(role)
        data, usage = model(role, inputs, schema, version)
        for k in ("input_tokens", "output_tokens"):
            trace[k] += int(usage[k])
        return schema.model_validate(data, strict=True)

    try:
        choices = eligible(templates, kind, marketing)
        if kind not in ("weekend", "race") or (not choices and not lab):
            raise ValueError()
        inventory = {t.name: {"body": t.body, "language": t.language} for t in choices}
        name, when = variables(race)
        event = {
            "id": f"{race.season}-{race.round}-{kind}",
            "kind": kind,
            "circuit": race.circuit,
            "gp": name,
            "start": when,
        }
        evidence = research(call, event)
        trace["evidence"] = evidence["id"]
        variant, body = write(call, event, evidence, inventory, previous, lab)
        preview = body.replace("{{1}}", name).replace("{{2}}", when)
        verdict = review(call, event, inventory, preview, previous, lab)
        trace["codes"] = verdict.codes
        if verdict.passed and not verdict.codes:
            result.variant = variant
            result.draft = body if lab else None
        elif not verdict.codes:
            trace["codes"] = ["rejected"]
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError, IndexError):
        trace["codes"] = ["unavailable_or_invalid"]
    trace["latency_ms"] = round((time.monotonic() - start) * 1000)
    return result
