"""Build future slots, publish anonymous hints and guard every provider submission."""

import argparse
import json
import logging
from datetime import UTC, datetime, timedelta

import httpx

from .meta_gateway import submit, template_body
from .reminders import Race, due, slots, targets
from .signing import signed
from .sources.jolpica import Unavailable
from .templates import select


def sync(db, races, now):
    with db.tx() as c:
        state, consent = c.execute(
            "SELECT consent_state,consent_at FROM owner_state FOR UPDATE"
        ).fetchone()
        if state != "on":
            return []
        c.execute("UPDATE reminder SET verified_at=NULL WHERE state='pending'")
        c.execute(
            "UPDATE reminder SET state='skipped' WHERE state='pending' AND due_at+interval '10 minutes'<=%s",
            (now,),
        )
        for race in races:
            if not now < race.start <= now + timedelta(days=14):
                continue
            try:
                pair = slots([race])
            except ValueError:
                continue
            conflict = c.execute(
                """SELECT 1 FROM reminder WHERE season=%s AND
                ((round_no=%s AND circuit_id<>%s) OR (round_no<>%s AND circuit_id=%s))""",
                (race.season, race.round, race.circuit, race.round, race.circuit),
            ).fetchone()
            if conflict:
                c.execute(
                    """UPDATE reminder SET state='review',verified_at=NULL WHERE season=%s AND
                    (round_no=%s OR circuit_id=%s) AND state='pending'""",
                    (*race.key, race.circuit),
                )
                continue
            for _, kind, target in pair:
                row = c.execute(
                    """SELECT state,start_at,race_name FROM reminder
                    WHERE season=%s AND round_no=%s AND kind=%s FOR UPDATE""",
                    (*race.key, kind),
                ).fetchone()
                if row and row[0] not in ("pending", "cancelled"):
                    continue
                if row and row == ("pending", race.start, race.name):
                    c.execute(
                        """UPDATE reminder SET verified_at=%s WHERE season=%s AND round_no=%s AND kind=%s""",
                        (now, *race.key, kind),
                    )
                    continue
                if target < max(now, consent):
                    continue
                c.execute(
                    """INSERT INTO reminder(season,round_no,kind,due_at,start_at,circuit_id,race_name,state,verified_at)
                    VALUES(%s,%s,%s,%s,%s,%s,%s,'pending',%s)
                    ON CONFLICT(season,round_no,kind) DO UPDATE SET generation=reminder.generation+1,
                    hint=gen_random_uuid(),due_at=excluded.due_at,start_at=excluded.start_at,
                    race_name=excluded.race_name,state='pending',verified_at=excluded.verified_at""",
                    (*race.key, kind, target, race.start, race.circuit, race.name, now),
                )
        return [
            {"key": str(k), "due": int(t.timestamp())}
            for k, t in c.execute(
                "SELECT hint,due_at FROM reminder WHERE state='pending' AND verified_at IS NOT NULL ORDER BY due_at"
            )
        ]


def reconcile(db, s, source, now):
    if not s.alerts:
        return []
    races = []
    if db.enabled():
        for y in sorted({now.year, (now + timedelta(days=14)).year}):
            try:
                races.extend(source.year(y, True))
            except Unavailable:
                logging.getLogger(__name__).warning(
                    "Calendar unverified for %s. Withholding affected slots.", y
                )
                continue
    hints = sync(db, races, now)
    body = json.dumps(hints).encode()
    httpx.post(
        s.kv_url, content=body, headers=signed(s.signing_key, "/hints", body), timeout=7
    ).raise_for_status()
    return hints


def pending(db, key):
    return db.one(
        """SELECT season,round_no,kind,due_at,start_at,circuit_id,race_name,generation
        FROM reminder WHERE hint=%s AND state='pending' AND verified_at IS NOT NULL
        AND EXISTS(SELECT 1 FROM owner_state WHERE consent_state='on' AND consent_at<=due_at)""",
        (key,),
    )


def match(row, year):
    season, number, kind, target, start, circuit, name, _ = row
    race = Race(season=season, round=number, name=name, circuit=circuit, start=start)
    if race not in year(season, True) or target != targets(start)[int(kind == "race")]:
        raise Unavailable()
    return race


def dispatch(db, s, key, year, send, clock):
    if not s.alerts:
        return "disabled"
    row = pending(db, key)
    if not row or not due(clock(), row[3], row[4]):
        return "skipped"
    try:
        race = match(row, year)
    except (Unavailable, ValueError):
        return "unverified"
    kind, target, start, generation = row[2], row[3], row[4], row[7]
    selection = db.one(
        "SELECT variant FROM preparation WHERE hint=%s AND state='approved'", (key,)
    )
    template = select(
        s.templates, kind, s.marketing, selection[0] if selection else None
    )
    if not template:
        return "blocked"
    logical = "alert:" + key
    with db.tx() as c:
        owner = c.execute(
            "SELECT consent_state,consent_at FROM owner_state FOR UPDATE"
        ).fetchone()
        if owner[0] != "on" or owner[1] > target or not due(clock(), target, start):
            return "skipped"
        if not c.execute(
            """UPDATE reminder SET state='submitting' WHERE hint=%s AND generation=%s
            AND state='pending' AND verified_at IS NOT NULL RETURNING hint""",
            (key, generation),
        ).fetchone():
            return "duplicate"
        c.execute(
            "INSERT INTO delivery(logical_key,generation,state) VALUES(%s,%s,'submitting')",
            (logical, generation),
        )
    if (
        not db.one(
            "SELECT 1 FROM owner_state WHERE consent_state='on' AND consent_at<=%s",
            (target,),
        )
        or not s.alerts
        or not due(clock(), target, start)
    ):
        with db.tx() as c:
            c.execute(
                "UPDATE delivery SET state='skipped' WHERE logical_key=%s", (logical,)
            )
            c.execute("UPDATE reminder SET state='skipped' WHERE hint=%s", (key,))
        return "skipped"
    return submit(db, logical, generation, send, template_body(template, race))


def dry_run():
    race = Race(
        season=2027,
        round=1,
        circuit="demo",
        name="Demo Grand Prix",
        start=datetime(2027, 3, 14, 15, tzinfo=UTC),
    )
    for _, kind, when in slots([race]):
        print("DRY RUN", kind, when.isoformat())
    print("Synthetic fixture only. Zero submissions.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", required=True)
    parser.parse_args()
    dry_run()
