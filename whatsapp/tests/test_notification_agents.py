from datetime import UTC, datetime

from test_templates import template

from app.reminders import Race
from notifications.evals.run import evaluate
from notifications.prepare import prepare


def test_lab():
    result = evaluate()
    assert len(result) >= 20
    assert all(r["expected"] == r["accepted"] for r in result)


def test_roles():
    race = Race(
        season=2027,
        round=1,
        circuit="demo",
        name="Demo Grand Prix",
        start=datetime(2027, 3, 14, 15, tzinfo=UTC),
    )
    calls = []

    def model(role, inputs, schema, version):
        calls.append(role)
        return [
            {"lookup": "schedule", "theme": "pit", "abstain": False},
            {
                "variant": "demo_race",
                "draft": "",
                "evidence": "2027-1-race-schedule",
                "reason": "match",
            },
            {"passed": True, "codes": []},
        ][len(calls) - 1], {"input_tokens": 10, "output_tokens": 6}

    result = prepare(race, "race", [template()], model)
    assert result.variant == "demo_race" and len(calls) == 3
    assert result.trace["output_tokens"] == 18
