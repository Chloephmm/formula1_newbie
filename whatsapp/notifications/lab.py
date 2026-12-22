"""Private draft only. No sending API. Explicitly authorize a maximum of three calls."""

import argparse
from datetime import UTC, datetime

from app.reminders import Race

from .prepare import prepare, responses

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--allow-three-paid-calls", action="store_true", required=True)
    p.add_argument("--kind", choices=["weekend", "race"], required=True)
    p.add_argument("--version", choices=["v1", "v2"], default="v1")
    args = p.parse_args()
    race = Race(
        season=2027,
        round=1,
        circuit="demo",
        name="Demo Grand Prix",
        start=datetime(2027, 3, 14, 15, tzinfo=UTC),
    )
    print(
        prepare(
            race, args.kind, [], responses, lab=True, version=args.version
        ).model_dump_json()
    )
