import json
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

from fastapi.testclient import TestClient
from test_reconcile import NOW, RACES, S, active

from app.commands import command
from app.main import create_app
from app.reconcile import reconcile
from app.sample import sample
from app.signing import signed
from app.sources.jolpica import Jolpica


def test_signed_reconcile(db, respx_mock):
    active(db)
    client = TestClient(create_app(S, db))
    body = b'{"dry_run":true}'
    path = "/reconcile"
    assert (
        client.post(
            path, content=body, headers=signed(S.signing_key, path, body)
        ).status_code
        == 401
    )
    assert client.post(
        path, content=body, headers=signed(S.scheduler_key, path, body)
    ).json()["dry_run"]
    hints = respx_mock.post(S.kv_url).respond(200)
    source = Mock()
    source.year.return_value = RACES
    reconcile(db, S, source, NOW + timedelta(minutes=1))
    data = json.loads(hints.calls[0].request.content)
    assert len(data) == 4 and all(set(h) == {"key", "due"} for h in data)
    db.prune()


def test_year_rollover():
    source = Jolpica(None)
    source.year = Mock(side_effect=[[], RACES])
    assert source.upcoming(datetime(2026, 12, 30, tzinfo=UTC)) == RACES[0]
    assert source.year.call_count == 2


def test_synthetic_sample_gate(db):
    now = datetime.now(UTC)
    send = Mock(return_value="id")
    s = S.model_copy(update={"sample": True})
    assert sample(db, S, now, send) == "blocked"
    assert sample(db, s, now, send) == "blocked"
    command(db, "ALERTS", "a", now - timedelta(minutes=2), "")
    command(db, "CONFIRM ALERTS", "b", now - timedelta(minutes=1), "")
    assert sample(db, s, now, send) == "accepted"
    assert sample(db, s, now, send) == "duplicate"
    send.assert_called_once_with({"name": "hello_world"})


def test_no_offseason_sends(db):
    from app.reconcile import sync

    for month in (1, 2):
        now = datetime(2027, month, 1, tzinfo=UTC)
        command(db, "ALERTS", str(month) + "a", now, "")
        command(db, "CONFIRM ALERTS", str(month) + "b", now + timedelta(seconds=1), "")
        assert not sync(db, RACES, now + timedelta(minutes=1))
    assert db.one("select count(*) from reminder")[0] == 0


def test_eligibility_across_month_boundary():
    from app.reminders import targets

    first, second = targets(datetime(2027, 8, 1, 18, tzinfo=UTC))
    assert first.month == 7 and second.month == 8


def test_lab_copy():
    from notifications.prepare import prepare

    def model(role, inputs, schema, version):
        return {
            "researcher": {"theme": "pit", "lookup": "schedule", "abstain": False},
            "copywriter": {
                "variant": "",
                "draft": "🏁 Box for {{1}} at {{2}}. Reply STOP to mute.",
                "evidence": "2027-1-weekend-schedule",
                "reason": "draft",
            },
            "reviewer": {"passed": True, "codes": []},
        }[role], {"input_tokens": 1, "output_tokens": 1}

    result = prepare(RACES[0], "weekend", [], model, lab=True)
    assert result.draft and not result.variant
