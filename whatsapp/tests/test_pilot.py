import json
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import httpx
import pytest
from test_handlers import Site, Source
from test_reconcile import NOW, RACES, S, active
from test_sources import fixture
from test_templates import template

from app.commands import command
from app.meta_gateway import Gateway, template_body
from app.orchestrator import answer
from app.reconcile import dispatch, sync
from app.sources.jolpica import Jolpica, Unavailable, calendar
from app.sources.website import Reply
from notifications.job import run_job
from notifications.prepare import responses


def test_agent_job_to_dispatch(db, respx_mock, monkeypatch):
    hint = active(db)[0]
    when = datetime.fromtimestamp(hint["due"], UTC)
    monkeypatch.setenv("OPENAI_API_KEY", "dummy")
    outputs = [
        {"lookup": "circuit", "theme": "pit", "abstain": False},
        {
            "variant": "demo_weekend",
            "draft": "",
            "evidence": "2027-1-weekend-circuit",
            "reason": "match",
        },
        {"passed": True, "codes": []},
    ]

    def response(req):
        payload = json.loads(req.content)
        assert payload["store"] is False and payload["text"]["format"]["strict"]
        assert S.owner not in req.content.decode()
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "usage": {"input_tokens": 1, "output_tokens": 1},
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {"type": "output_text", "text": json.dumps(outputs.pop(0))}
                        ],
                    }
                ],
            },
        )

    model = respx_mock.post("https://api.openai.com/v1/responses").mock(
        side_effect=response
    )

    def job(offset):
        return run_job(
            db,
            hint["key"],
            S.templates,
            responses,
            lambda: when - timedelta(minutes=offset),
            lambda *_: RACES,
            2,
        )

    assert job(70) == "idle"
    assert job(60) == "approved"
    assert job(58) == "duplicate"
    assert model.call_count == 3 and not outputs
    meta = respx_mock.post("https://graph.facebook.com/v23.0/123/messages").respond(
        json={"messages": [{"id": "wamid.123"}]}
    )
    assert (
        dispatch(db, S, hint["key"], lambda *_: RACES, Gateway(S).send, lambda: when)
        == "accepted"
    )
    body = json.loads(meta.calls[0].request.content)
    assert body["template"] == template_body(S.templates[0], RACES[0])
    assert body["to"] == S.owner[1:]
    assert model.call_count == 3


def test_delay_and_uncertain(db):
    hint = active(db)[0]
    at = datetime.fromtimestamp(hint["due"], UTC)
    send = Mock(side_effect=httpx.ReadTimeout("timeout"))

    def run(clock, year=lambda *_: RACES):
        return dispatch(db, S, hint["key"], year, send, clock)

    assert run(lambda: at, lambda *_: []) == "unverified"
    assert run(lambda: at + timedelta(minutes=10)) == "skipped"
    assert run(lambda: at) == "unknown"
    assert run(lambda: at) == "skipped"
    assert send.call_count == 1
    assert db.one("select state from delivery")[0] == "unknown"


def test_consent_during_lookup(db):
    hint = active(db)[0]
    at = datetime.fromtimestamp(hint["due"], UTC)

    def refresh(*args):
        command(db, "STOP", "stop", at, "")
        return RACES

    send = Mock()
    dispatch(db, S, hint["key"], refresh, send, lambda: at)
    send.assert_not_called()


def test_expired_at_final_gate(db):
    hint = active(db)[0]
    at = datetime.fromtimestamp(hint["due"], UTC)
    send = Mock()
    checks = iter((at, at, RACES[0].start))
    dispatch(db, S, hint["key"], lambda *_: RACES, send, lambda: next(checks))
    send.assert_not_called()


def test_missing_calendar(db):
    h = active(db)
    assert not sync(db, [], NOW + timedelta(days=1))
    assert db.one("select count(*) from reminder where verified_at is null")[0] == 4
    assert sync(db, RACES, NOW + timedelta(days=1)) == h


def test_jolpica_limits(respx_mock):
    route = respx_mock.get("https://api.jolpi.ca/ergast/f1/2027/races/").respond(
        429, headers={"Retry-After": "3600"}
    )
    db = Mock()
    with pytest.raises(Unavailable):
        Jolpica(db).download("2027/races/")
    assert route.call_count == 1
    raw = fixture()
    raw["MRData"]["RaceTable"]["Races"][0]["raceName"] = (
        "Bahrain Grand Prix in Malaysia"
    )
    assert len(calendar(raw, 2027)) == 2
    for rows in ([], raw["MRData"]["RaceTable"]["Races"][:1]):
        raw["MRData"]["RaceTable"]["Races"] = rows
        with pytest.raises(Unavailable):
            calendar(raw, 2027)


def test_low_volume_budget(db):
    db.one(
        """insert into usage_counter select 'jolpica:'||i,1,now()+interval '59 minutes' from generate_series(1,60) i"""
    )
    assert not db.rate()


def test_archives_and_mixed():
    src = Source()
    src.result = Mock(return_value="P1 Actual")
    now = NOW + timedelta(days=7)
    reply = answer("Bahrain 2027 prediction and results", None, Site(), src, now)
    assert "51.4%" in reply.text and "P1 Actual" in reply.text
    assert not answer(
        "Bahrain 2027 post qualifying prediction", None, Site(), src, now
    ).context
    unavailable = Mock()
    unavailable.ask.return_value = Reply(
        intent="predictions",
        heading="Prediction unavailable",
        body="Unavailable",
        sections=[],
    )
    assert (
        "P1 Actual"
        in answer("Bahrain 2027 prediction", None, unavailable, src, now).text
    )
    assert not answer("Next race predicton", None, unavailable, src, NOW).context


def test_person_and_profile():
    site = Mock()
    site.ask.return_value = Reply(
        intent="teams", heading="Mercedes", body="Team", sections=[]
    )
    assert "Mercedes" in answer("Mercedes", None, site, Source(), NOW).text
    assert "Mercedes" not in answer("Ferrari", None, site, Source(), NOW).text
    site.ask.return_value = Reply(
        intent="drivers", heading="Lewis Hamilton", body="Driver", sections=[]
    )
    assert (
        "Hamilton"
        in answer("Lewis Hamilton career statistics", None, site, Source(), NOW).text
    )


def test_marketing_route(respx_mock):
    marketing = template().model_copy(update={"category": "marketing"})
    route = respx_mock.post(
        "https://graph.facebook.com/v23.0/123/marketing_messages"
    ).respond(json={"messages": [{"id": "wamid.m"}]})
    s = S.model_copy(update={"marketing": True, "templates": [marketing]})
    Gateway(s).send(template_body(marketing, RACES[0]))
    assert json.loads(route.calls[0].request.content)["product_policy"] == "STRICT"
