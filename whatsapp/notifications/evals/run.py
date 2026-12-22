"""Offline adversarial contract suite. No model credentials or provider access."""

import json
from datetime import UTC, datetime
from pathlib import Path

from app.contracts import Template
from app.reminders import Race

from ..prepare import prepare


def evaluate():
    rows = []
    for version in ("v1", "v2"):
        for case in json.loads(Path(__file__).with_name("cases.json").read_text()):
            race = Race(
                season=2027,
                round=1,
                circuit="demo",
                name="Demo Grand Prix",
                start=datetime(
                    2027, 3, 14, 5 if case == "previous_evening" else 15, tzinfo=UTC
                ),
            )
            templates = [
                Template(
                    name=name,
                    kind="race",
                    language="en",
                    category="utility",
                    approved=True,
                    body="Pit for " + name + " at {{1}} — {{2}}. Reply STOP to mute.",
                )
                for name in ("snacks", "tea")
            ]

            def mock(role, inputs, schema, v, case=case):
                if case == "outage":
                    raise TimeoutError()
                data = {
                    "researcher": {
                        "lookup": "shell" if case == "malicious" else "schedule",
                        "theme": "pit",
                        "abstain": False,
                    },
                    "copywriter": {
                        "variant": "fake" if case == "unapproved" else "tea",
                        "draft": "bad" if case == "broken_variables" else "",
                        "evidence": "wrong"
                        if case == "wrong_gp"
                        else "2027-1-race-schedule",
                        "reason": "match",
                    },
                    "reviewer": {
                        "passed": case != "invented_result",
                        "codes": ["unsupported"] if case == "invented_result" else [],
                    },
                }
                return data[role], {"input_tokens": 0, "output_tokens": 0}

            result = prepare(
                race,
                "race",
                [] if case in ("stop", "stale") else templates,
                mock,
                previous="tea" if case == "repeat" else None,
                version=version,
            )
            rows.append(
                {
                    "version": version,
                    "case": case,
                    "expected": case in ("valid", "timezone", "previous_evening"),
                    "accepted": bool(result.variant),
                    "trace": result.trace,
                }
            )
    return rows


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
