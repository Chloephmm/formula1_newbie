from contextlib import contextmanager
from datetime import timedelta

import psycopg
from psycopg.types.json import Jsonb

from .contracts import Context


class Store:
    def __init__(self, url):
        self.url = url

    @contextmanager
    def tx(self):
        with psycopg.connect(
            self.url, connect_timeout=5, prepare_threshold=None
        ) as conn:
            yield conn

    def one(self, sql, args=()):
        with self.tx() as c:
            result = c.execute(sql, args)
            return result.fetchone() if result.description else None

    def once(self, nonce):
        with self.tx() as c:
            c.execute(
                "DELETE FROM receipt WHERE created_at<now()-interval '10 minutes'"
            )
            return bool(
                c.execute(
                    "INSERT INTO receipt(nonce) VALUES(%s) ON CONFLICT DO NOTHING RETURNING nonce",
                    (nonce,),
                ).fetchone()
            )

    def state(self):
        return self.one("SELECT consent_state FROM owner_state")[0]

    def enabled(self):
        return self.state() == "on"

    def prune(self):
        with self.tx() as c:
            c.execute(
                "UPDATE owner_state SET context=NULL,context_until=NULL WHERE context_until<=now()"
            )
            c.execute("DELETE FROM inbox WHERE updated_at<now()-interval '30 days'")
            c.execute("""DELETE FROM delivery WHERE logical_key LIKE 'chat:%%'
                AND updated_at<now()-interval '30 days' AND state NOT IN ('unknown','submitting')""")

    def claim(self, mid, now):
        return bool(
            self.one(
                """INSERT INTO inbox(message_id,state,lease_until,received_at,updated_at)
            VALUES(%s,'processing',%s,%s,%s)
            ON CONFLICT(message_id) DO UPDATE SET lease_until=excluded.lease_until, updated_at=excluded.updated_at
            WHERE inbox.state='processing' AND inbox.lease_until<=excluded.updated_at
            RETURNING message_id""",
                (mid, now + timedelta(seconds=110), now, now),
            )
        )

    def reserve_chat(self, mid, sent, now):
        if not timedelta(0) <= now - sent < timedelta(minutes=5):
            return False
        with self.tx() as c:
            row = c.execute(
                """UPDATE owner_state SET last_inbound_at=greatest(last_inbound_at,%s)
                WHERE consent_state<>'stopped' AND (stopped_at IS NULL OR stopped_at<%s)
                RETURNING last_inbound_at""",
                (sent, sent),
            ).fetchone()
            if not row or now - row[0] >= timedelta(hours=24):
                return False
            if not c.execute(
                """UPDATE inbox SET state='submitting',updated_at=%s
                WHERE message_id=%s AND state='processing' AND lease_until>%s RETURNING message_id""",
                (now, mid, now),
            ).fetchone():
                return False
            return bool(
                c.execute(
                    """INSERT INTO delivery(logical_key,generation,state)
                VALUES(%s,1,'submitting') ON CONFLICT DO NOTHING RETURNING attempt_id""",
                    ("chat:" + mid,),
                ).fetchone()
            )

    def context(self, now):
        row = self.one("SELECT context FROM owner_state WHERE context_until>%s", (now,))
        return Context.model_validate(row[0]) if row and row[0] else None

    def context_save(self, ctx, now):
        self.one(
            """UPDATE owner_state SET context=%s,context_until=%s WHERE consent_state<>'stopped'""",
            (
                Jsonb(ctx.model_dump()) if ctx else None,
                now + timedelta(hours=24) if ctx else None,
            ),
        )

    def rate(self):
        # Serialize both global limits. Count retries too.
        with self.tx() as c:
            c.execute("SELECT pg_advisory_xact_lock(91742)")
            c.execute("DELETE FROM usage_counter WHERE expires_at<=clock_timestamp()")
            count, recent = (
                c.execute("""SELECT count(*),bool_or(expires_at>clock_timestamp()+interval '3599 seconds')
                FROM usage_counter WHERE bucket LIKE 'jolpica:%%'""").fetchone()
            )
            if recent or count >= 60:
                return False
            c.execute(
                """INSERT INTO usage_counter VALUES('jolpica:'||gen_random_uuid(),1,clock_timestamp()+interval '1 hour')"""
            )
            return True
