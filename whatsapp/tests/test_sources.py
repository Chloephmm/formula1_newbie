import json
from pathlib import Path

import pytest

from app.sources.jolpica import Jolpica, Unavailable, calendar
from app.sources.website import URL, Website


def fixture():
    return json.loads((Path(__file__).parent / "fixtures/calendar.json").read_text())


def test_bad_calendar():
    for key, value in [
        ("time", None),
        ("time", "14:00"),
        ("status", "cancelled"),
        ("round", "2"),
        ("season", "2028"),
    ]:
        raw = fixture()
        raw["MRData"]["RaceTable"]["Races"][0][key] = value
        with pytest.raises(Unavailable):
            calendar(raw, 2027)
    assert len(calendar(fixture(), 2027)) == 2


def test_cache(db, respx_mock):
    route = respx_mock.get("https://api.jolpi.ca/ergast/f1/2027/races/").respond(
        json=fixture()
    )
    source = Jolpica(db)
    assert len(source.year(2027)) == 2
    assert source.year(2027)[0].name == "Bahrain Grand Prix"
    assert route.call_count == 1
    route.respond(403)
    with pytest.raises(Unavailable):
        source.year(2027, True)
    assert source.year(2027)[0].round == 1


def test_website(respx_mock):
    route = respx_mock.post(URL).respond(
        json={
            "intent": "drivers",
            "heading": "Lewis Hamilton",
            "body": "Profile",
            "sections": [],
        }
    )
    assert Website().ask("Lewis Hamilton").intent == "drivers"
    assert json.loads(route.calls[0].request.content) == {"message": "Lewis Hamilton"}
    route.respond(302, headers={"Location": "https://example.org"})
    with pytest.raises(Unavailable):
        Website().ask("Next race")
    with pytest.raises(Unavailable):
        Website().ask("a" * 501)
