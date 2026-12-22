from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

import httpx
import psycopg
from fastapi import FastAPI, HTTPException, Request
from pydantic import Field, ValidationError
from starlette.concurrency import run_in_threadpool

from .auth import verify
from .commands import command
from .config import Settings
from .contracts import Strict
from .meta_gateway import Gateway, status, submit
from .orchestrator import answer
from .reconcile import dispatch, reconcile
from .sources.jolpica import Jolpica
from .sources.website import Website
from .store import Store


class Message(Strict):
    mid: str = Field(min_length=1, max_length=300)
    sender: str
    at: int = Field(gt=0, lt=4102444800)
    text: str = Field(min_length=1, max_length=500)


class Status(Strict):
    mid: str = Field(min_length=1, max_length=300)
    state: Literal["sent", "delivered", "read", "failed"]


class Hint(Strict):
    key: UUID


class Refresh(Strict):
    dry_run: bool


def clock():
    return datetime.now(UTC)


def receive(event, db, s, source, send):
    if not s.owner or event.sender != s.owner:
        return
    at = datetime.fromtimestamp(event.at, UTC)
    now = clock()
    action = " ".join(event.text.upper().split())
    if action == "STOP":
        command(db, action, event.mid, at, s.support)
        return
    if (
        at > now
        or now - at >= timedelta(hours=24)
        or (not s.chat and action != "START")
        or (action == "ALERTS" and now - at >= timedelta(minutes=5))
    ):
        return
    if not db.claim(event.mid, now):
        return
    try:
        text = command(db, event.text, event.mid, at, s.support)
        if action == "STATUS" and not s.alerts and text:
            text += " Automated sending is disabled."
        if action == "CONFIRM ALERTS" and db.enabled():
            if s.alerts:
                reconcile(db, s, source, now)
            else:
                text = "Consent recorded. Automated reminders are currently disabled."
        if not s.chat or now - at >= timedelta(minutes=5) or db.state() == "stopped":
            return
        if text is None:
            result = answer(event.text, db.context(now), Website(), source, now)
            text = result.text
            db.context_save(result.context, now)
        if text and db.reserve_chat(event.mid, at, clock()) and db.state() != "stopped":
            submit(db, "chat:" + event.mid, 1, send, text)
    except Exception:
        db.one(
            "UPDATE inbox SET lease_until=now() WHERE message_id=%s AND state='processing'",
            (event.mid,),
        )
        raise


def create_app(s, db):
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    source = Jolpica(db)
    gateway = Gateway(s)

    @api.get("/health")
    def health():
        return {"ok": True}

    def handle(action, body, headers):
        key = s.scheduler_key if action == "reconcile" else s.signing_key
        verify(db, key, "/" + action, headers, body)
        receipt = {"ok": True, "action": action}
        if action == "inbound":
            receive(Message.model_validate_json(body), db, s, source, gateway.send)
        elif action == "status":
            event = Status.model_validate_json(body)
            status(db, event.mid, event.state)
        elif action == "reconcile":
            if Refresh.model_validate_json(body).dry_run:
                receipt["dry_run"] = True
            else:
                db.prune()
                receipt["hints"] = len(reconcile(db, s, source, clock()))
        elif action == "due":
            hint = Hint.model_validate_json(body)
            receipt["result"] = dispatch(
                db, s, str(hint.key), source.year, gateway.send, clock
            )
        return receipt

    @api.post("/{action}")
    async def internal(
        action: Literal["inbound", "status", "reconcile", "due", "warm"],
        request: Request,
    ):
        body = await request.body()
        if len(body) > 8192:
            raise HTTPException(413)
        try:
            return await run_in_threadpool(handle, action, body, request.headers)
        except ValidationError:
            raise HTTPException(400) from None
        except HTTPException:
            raise
        except (psycopg.Error, httpx.HTTPError, TimeoutError):
            raise HTTPException(503) from None

    return api


settings = Settings.load()
app = create_app(settings, Store(settings.database_url))
