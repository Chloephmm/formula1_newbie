import logging
import time
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime

import httpx
from psycopg.types.json import Jsonb

from ..reminders import Race

BASE = "https://api.jolpi.ca/ergast/f1/"
log = logging.getLogger(__name__)


class Unavailable(Exception):
    """The requested data could not be verified."""


def calendar(data, year):
    try:
        root = data["MRData"]
        table = root["RaceTable"]
        rows = table["Races"]
        if not rows or int(table["season"]) != year or int(root["total"]) != len(rows):
            raise ValueError()
        races = {}
        for row in rows:
            if row.get("status", "scheduled").lower() not in (
                "scheduled",
                "confirmed",
                "completed",
            ) or row.get("cancelled"):
                raise ValueError()
            start = datetime.fromisoformat(row["date"] + "T" + row["time"])
            if (
                start.utcoffset() != timedelta(0)
                or start.year != year
                or int(row["season"]) != year
            ):
                raise ValueError()
            race = Race(
                season=year,
                round=row["round"],
                start=start,
                circuit=row["Circuit"]["circuitId"],
                name=row["raceName"],
            )
            if race.round in races and races[race.round] != race:
                raise ValueError()
            races[race.round] = race
        if sorted(races) != list(range(1, len(races) + 1)):
            raise ValueError()
        return sorted(races.values(), key=lambda r: r.start)
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise Unavailable("Incomplete or conflicting calendar") from exc


def retry_delay(response, attempt):
    value = response.headers.get("Retry-After")
    if value:
        try:
            return max(1.05, float(value))
        except ValueError:
            try:
                return max(
                    1.05,
                    (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds(),
                )
            except (ValueError, TypeError, OverflowError):
                raise Unavailable() from None
    return 1.05 * 2**attempt


class Jolpica:
    def __init__(self, db):
        self.db = db

    def download(self, path):
        deadline = time.monotonic() + 12
        for attempt in range(3):
            if not self.db.rate():
                time.sleep(1.05)
                if not self.db.rate():
                    break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                response = httpx.get(
                    BASE + path,
                    headers={
                        "User-Agent": "F1Buddy-WhatsApp/0.1 (single-owner calendar)"
                    },
                    timeout=min(5, remaining),
                    follow_redirects=False,
                )
                log.info("Jolpica %s %s", path, response.status_code)
                if response.status_code == 200:
                    return response.json()
                if response.status_code != 429 and response.status_code < 500:
                    break
                delay = retry_delay(response, attempt)
            except httpx.TransportError:
                delay = 1.05 * 2**attempt
            except ValueError:
                break
            if attempt == 2 or time.monotonic() + delay >= deadline:
                break
            time.sleep(delay)
        raise Unavailable("Jolpica request unavailable")

    def cached(self, path, hours, parse, force=False):
        # A short DB lease coalesces concurrent refreshes without holding a connection.
        start = datetime.now(UTC)
        for _ in range(60):
            now = datetime.now(UTC)
            row = self.db.one(
                "SELECT payload,fetched_at,expires_at FROM source_cache WHERE cache_key=%s",
                (path,),
            )
            if row and row[2] > now and (not force or row[1] >= start):
                return parse(row[0])
            acquired = self.db.one(
                """INSERT INTO usage_counter VALUES(%s,1,now()+interval '30 seconds')
                ON CONFLICT(bucket) DO UPDATE SET expires_at=excluded.expires_at
                WHERE usage_counter.expires_at<now() RETURNING bucket""",
                ("fetch:" + path,),
            )
            if acquired:
                break
            time.sleep(0.15)
        else:
            raise Unavailable()
        try:
            raw = self.download(path)
            result = parse(raw)
            self.db.one(
                """INSERT INTO source_cache VALUES(%s,%s,%s,%s) ON CONFLICT(cache_key)
                DO UPDATE SET payload=excluded.payload,fetched_at=excluded.fetched_at,expires_at=excluded.expires_at""",
                (path, Jsonb(raw), now, now + timedelta(hours=hours)),
            )
            return result
        except (KeyError, ValueError, TypeError, IndexError, AttributeError) as exc:
            raise Unavailable() from exc
        finally:
            self.db.one("DELETE FROM usage_counter WHERE bucket=%s", ("fetch:" + path,))

    def year(self, year, force=False):
        return self.cached(
            f"{int(year)}/races/", 6, lambda data: calendar(data, year), force
        )

    def last_schedule(self, now):
        # Diagnostic display only. Never used to select a prediction or a reminder.
        for year in (now.year, now.year + 1):
            row = self.db.one(
                "SELECT payload,fetched_at FROM source_cache WHERE cache_key=%s",
                (f"{year}/races/",),
            )
            if row:
                race = next((r for r in calendar(row[0], year) if r.start > now), None)
                if race:
                    return race, row[1]
        raise Unavailable()

    def upcoming(self, now, force=False):
        for year in (now.year, now.year + 1):
            races = self.year(year, force)
            match = next((r for r in races if r.start > now), None)
            if match:
                return match
        raise Unavailable()

    def result(self, race, qualifying=False):
        section = "qualifying" if qualifying else "results"

        def parse(data):
            rows = data["MRData"]["RaceTable"]["Races"]
            if len(rows) != 1:
                raise Unavailable()
            row = rows[0]
            if (int(row["season"]), int(row["round"])) != race.key or row["Circuit"][
                "circuitId"
            ] != race.circuit:
                raise Unavailable()
            items = row["QualifyingResults" if qualifying else "Results"]
            if not items:
                raise Unavailable()
            return "\n".join(
                f"P{int(i['position'])} {i['Driver']['familyName']}" for i in items[:5]
            )

        return self.cached(f"{race.season}/{race.round}/{section}/", 24, parse)

    def standings(self, year, constructors):
        key = "Constructor" if constructors else "Driver"

        def parse(data):
            row = data["MRData"]["StandingsTable"]["StandingsLists"][0]
            if int(row["season"]) != year:
                raise Unavailable()
            items = row[key + "Standings"]
            if not items:
                raise Unavailable()
            return f"{year} after round {int(row['round'])}\n" + "\n".join(
                f"{int(i['position'])}. {i[key]['name' if constructors else 'familyName']} — {i['points']} pts"
                for i in items[:5]
            )

        return self.cached(f"{int(year)}/{key.lower()}Standings/", 1, parse)
