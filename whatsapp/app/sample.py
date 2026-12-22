"""Operator-only test sender check. Never part of the GP clock."""

import argparse
import time
from datetime import UTC, datetime

from .config import Settings
from .meta_gateway import Gateway, submit
from .store import Store


def sample(db, s, when, send):
    if not s.sample or s.registered or not db.enabled():
        return "blocked"
    if not 0 <= (datetime.now(UTC) - when).total_seconds() < 60:
        return "skipped"
    key = "developer-sample:" + str(int(when.timestamp()))
    if not db.one(
        """INSERT INTO delivery(logical_key,generation,state)
        SELECT %s,1,'submitting' FROM owner_state WHERE consent_state='on'
        ON CONFLICT DO NOTHING RETURNING attempt_id""",
        (key,),
    ):
        return "duplicate"
    return submit(db, key, 1, send, {"name": "hello_world"})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--at", type=datetime.fromisoformat, required=True)
    p.add_argument("--send-test-template-to-owner", action="store_true", required=True)
    args = p.parse_args()
    s = Settings.load()
    if args.at.utcoffset() is None:
        p.error("Supply an aware ISO timestamp")
    wait = (args.at - datetime.now(UTC)).total_seconds()
    if not s.sample or s.registered or not 0 <= wait <= 3600:
        p.error("Enable test mode and specify a future time within an hour")
    time.sleep(wait)
    print(sample(Store(s.database_url), s, args.at, Gateway(s).send))
