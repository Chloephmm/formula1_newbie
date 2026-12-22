"""Run separately with a restricted DB role, signing key and model credential only."""

import os
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import FastAPI, Request
from psycopg.types.json import Jsonb
from pydantic import TypeAdapter
from starlette.concurrency import run_in_threadpool

from app.auth import verify
from app.contracts import Strict, Template
from app.reconcile import match
from app.sources.jolpica import Jolpica, Unavailable
from app.store import Store

from .prepare import prepare, responses

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Hint(Strict):
    key: UUID


def run_job(db, key, templates, model, clock, year, limit, marketing=False):
    def check():
        return db.one(
            "SELECT season,round_no,kind,due_at,start_at,circuit_id,race_name,generation FROM eligible_preparation WHERE hint=%s",
            (key,),
        )

    row = check()
    if not row or not timedelta(minutes=45) < row[3] - clock() <= timedelta(hours=1):
        return "idle"
    if db.one("SELECT 1 FROM preparation WHERE hint=%s", (key,)):
        return "duplicate"
    try:
        race = match(row, year)
    except (Unavailable, ValueError):
        return "unverified"
    with db.tx() as c:
        c.execute("SELECT pg_advisory_xact_lock(19766)")
        if (
            c.execute(
                "SELECT count(*) FROM preparation WHERE created_at>=date_trunc('month',now())"
            ).fetchone()[0]
            >= limit
        ):
            return "budget"
        if not c.execute(
            """INSERT INTO preparation(hint,state) SELECT hint,'running' FROM eligible_preparation
            WHERE hint=%s ON CONFLICT DO NOTHING RETURNING hint""",
            (key,),
        ).fetchone():
            return "duplicate"
        previous = c.execute(
            """SELECT p.variant FROM preparation p JOIN reminder r USING(hint)
           WHERE r.kind=%s AND p.state='approved' ORDER BY p.created_at DESC LIMIT 1""",
            (row[2],),
        ).fetchone()

    def bounded(*args):
        if check() != row or clock() >= row[3]:
            raise ValueError()
        return model(*args)

    result = prepare(
        race,
        row[2],
        templates,
        bounded,
        previous=previous[0] if previous else None,
        marketing=marketing,
    )
    state = "approved" if result.variant and check() == row else "rejected"
    db.one(
        "UPDATE preparation SET state=%s,variant=%s,trace=%s WHERE hint=%s",
        (state, result.variant, Jsonb(result.trace), key),
    )
    return state


def handle(headers, body):
    if any(
        os.getenv(k) for k in ("WA_TOKEN", "WA_OWNER", "WA_SENDER", "WA_DATABASE_URL")
    ):
        raise RuntimeError("Isolate preparation from sender credentials")
    db = Store(os.environ["JOB_DATABASE_URL"])
    verify(db, os.environ["JOB_SIGNING_KEY"], "/prepare", headers, body)
    key = str(Hint.model_validate_json(body).key)
    limit = int(os.getenv("JOB_MONTHLY_LIMIT", "0"))
    if limit > 0 and os.getenv("OPENAI_API_KEY"):
        templates = TypeAdapter(list[Template]).validate_json(
            os.getenv("JOB_TEMPLATES", "[]")
        )
        run_job(
            db,
            key,
            templates,
            responses,
            lambda: datetime.now(UTC),
            Jolpica(db).year,
            limit,
            os.getenv("JOB_MARKETING") == "true",
        )
    return {"ok": True, "action": "prepare"}


@app.post("/prepare")
async def endpoint(request: Request):
    return await run_in_threadpool(handle, request.headers, await request.body())
