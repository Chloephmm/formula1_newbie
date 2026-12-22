import re
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, Field, field_validator

from .contracts import Strict

NY = ZoneInfo("America/New_York")


class Race(Strict):
    season: int = Field(ge=1950, le=2100)
    round: int = Field(ge=1, le=100)
    name: str = Field(min_length=4, max_length=100)
    circuit: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    start: AwareDatetime

    @field_validator("name")
    @classmethod
    def check_name(cls, value):
        if not re.fullmatch(
            r"[\w .’'()-]+ Grand Prix(?: in [\w .’'()-]+)?", value
        ) or re.search(
            r"(?i)\b(testing|sprint|practice|qualifying|cancelled|postponed)\b", value
        ):
            raise ValueError("Expected a championship Grand Prix")
        return value

    @property
    def key(self):
        return (self.season, self.round)


def targets(start: datetime):
    if start.utcoffset() is None:
        raise ValueError("Missing start zone")
    start = start.astimezone(UTC)
    local = start.astimezone(NY)
    day = local.date()
    if local.weekday() not in (5, 6):
        raise ValueError("Unexpected local race date")
    friday = day - timedelta(days=local.weekday() - 4)
    weekend = datetime.combine(friday, time(10), NY).astimezone(UTC)
    if local.weekday() == 6 and local.hour >= 8:
        race = start - timedelta(hours=8)
    elif local.weekday() == 5 and local.hour >= 9:
        race = datetime.combine(day, time(8), NY).astimezone(UTC)
    else:
        race = datetime.combine(day - timedelta(days=1), time(20), NY).astimezone(UTC)
    if not weekend < race < start:
        raise ValueError("Unexpected race order")
    return weekend, race


def slots(races):
    seen = {}
    output = []
    for race in races:
        if race.key in seen:
            if race != seen[race.key]:
                raise ValueError("Conflicting calendar records")
            continue
        seen[race.key] = race
        output.extend(
            (race, kind, target)
            for kind, target in zip(("weekend", "race"), targets(race.start))
        )
    return output


def due(now, target, start):
    if any(t.utcoffset() is None for t in (now, target, start)):
        return False
    now, target, start = (t.astimezone(UTC) for t in (now, target, start))
    return target <= now < min(target + timedelta(minutes=10), start)
