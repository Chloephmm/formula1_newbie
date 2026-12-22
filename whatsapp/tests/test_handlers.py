from datetime import UTC, datetime

from test_sources import fixture

from app.orchestrator import answer
from app.sources.jolpica import Unavailable, calendar
from app.sources.website import Reply

NOW = datetime(2027, 3, 12, tzinfo=UTC)


class Source:
    def year(self, *args):
        return calendar(fixture(), 2027)

    def upcoming(self, *args):
        return self.year()[0]

    def standings(self, *args):
        raise Unavailable()


class Site:
    def __init__(self, name="Bahrain Grand Prix"):
        self.name = name

    def ask(self, text, context=None):
        return Reply(
            intent="predictions",
            heading=self.name + " prediction",
            body="Using cached publication. Predicted qualifying.",
            context={"season": 2027, "raceName": self.name},
            sourceUpdatedAt="2027-03-06T12:00:00Z",
            sections=[
                {
                    "kind": "ranking",
                    "title": "Podium probabilities",
                    "items": [
                        {"rank": 1, "label": "Charles Leclerc", "value": "51.4%"}
                    ],
                }
            ],
        )


def test_forecast():
    a = answer("Next race prediction", None, Site(), Source(), NOW)
    assert "51.4%" in a.text and "cached" in a.text and a.context
    assert "51.4%" in answer("And Leclerc?", a.context, Site(), Source(), NOW).text
    for name in ("Saudi Arabian Grand Prix", "Mexico Grand Prix"):
        assert (
            "51.4%"
            not in answer("Next prediction", None, Site(name), Source(), NOW).text
        )
    assert (
        "51.4%"
        not in answer("Saudi Arabian 2027 prediction", None, Site(), Source(), NOW).text
    )


def test_dated():
    class Saved:
        def ask(self, *args):
            return Reply(
                intent="standings",
                heading="Current standings",
                body="Saved standings",
                sections=[],
                sourceUpdatedAt="2027-03-12T00:00:00Z",
            )

    text = answer(
        "Driver standings", None, Saved(), Source(), datetime(2027, 3, 16, tzinfo=UTC)
    ).text
    assert "2027-03" in text and "stale" in text.lower()
