from datetime import UTC, datetime, timedelta

import pytest

from app.reminders import Race, due, slots, targets


@pytest.mark.parametrize(
    "start,friday,race",
    [
        ("2027-03-14T15:00Z", "2027-03-12T15:00Z", "2027-03-14T07:00Z"),
        ("2027-07-11T18:00Z", "2027-07-09T14:00Z", "2027-07-11T10:00Z"),
        ("2027-11-07T17:00Z", "2027-11-05T14:00Z", "2027-11-07T09:00Z"),
        ("2027-07-10T20:00Z", "2027-07-09T14:00Z", "2027-07-10T12:00Z"),
        ("2027-07-11T05:00Z", "2027-07-09T14:00Z", "2027-07-11T00:00Z"),
        ("2027-07-10T07:00Z", "2027-07-09T14:00Z", "2027-07-10T00:00Z"),
    ],
)
def test_pair(start, friday, race):
    start, a, b = map(datetime.fromisoformat, (start, friday, race))
    assert targets(start) == (a, b)
    assert due(b, b, start)
    assert not due(b + timedelta(minutes=10), b, start)
    assert not due(start, b, start)
    assert not due(b.replace(tzinfo=None), b, start)


def test_season():
    races = [
        Race(
            season=2027,
            round=i + 1,
            name="Demo Grand Prix",
            circuit=f"track_{i}",
            start=datetime(2027, 3, 14, 15, tzinfo=UTC) + timedelta(days=7 * i),
        )
        for i in range(24)
    ]
    assert [len(slots(races[:n] * 2)) for n in (0, 1, 2, 24)] == [0, 2, 4, 48]
    with pytest.raises(ValueError):
        targets(datetime(2027, 3, 14))
    for name in ["Testing", "Sprint", "Practice", "Qualifying"]:
        with pytest.raises(ValueError):
            Race(season=2027, round=1, name=name, circuit="track", start=races[0].start)
