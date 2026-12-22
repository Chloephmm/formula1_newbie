"""Synthetic offline chat session with no provider or model access."""

import argparse
from datetime import UTC, datetime

from .commands import HELP
from .orchestrator import answer
from .reminders import Race
from .sources.website import Reply


class Demo:
    def year(self, year, force=False):
        return [
            Race(
                season=year,
                round=1,
                circuit="demo",
                name="Mexico City Grand Prix" if year == 2026 else "Bahrain Grand Prix",
                start=datetime(year, 3, 14, 15, tzinfo=UTC),
            )
        ]

    def upcoming(self, *args):
        return self.year(2027)[0]

    def result(self, *args):
        return "P1 Example Driver"

    def ask(self, text, context=None):
        if "prediction" in text.lower() or context:
            return Reply(
                intent="predictions",
                heading="Bahrain Grand Prix prediction",
                body="Leclerc podium chance 25.0% • predicted qualifying",
                sections=[],
                context={"raceName": "Bahrain Grand Prix", "season": 2027},
            )
        if "results" in text:
            return Reply(
                intent="race", heading="Race results", body="Unavailable", sections=[]
            )
        return Reply(intent="unsupported", heading="Help", body=HELP, sections=[])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", required=True)
    parser.parse_args()
    print("Offline synthetic examples only. Enter a blank line to finish.")
    context = None
    while True:
        try:
            line = input("> ").strip()
        except EOFError:
            break
        if not line:
            break
        if line.upper() == "RESET":
            context = None
            print("Conversation reset.")
            continue
        result = answer(
            line, context, Demo(), Demo(), datetime(2027, 3, 10, tzinfo=UTC)
        )
        context = result.context
        print(result.text)
