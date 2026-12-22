from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from test_config import LIVE
from test_sources import fixture
from test_templates import template

from app.commands import command
from app.config import Settings
from app.reconcile import dispatch, sync
from app.sources.jolpica import calendar

NOW = datetime(2027, 3, 10, tzinfo=UTC)
RACES = calendar(fixture(), 2027)
S = Settings(
    **LIVE,
    alerts=True,
    templates=[template(k, neutral=True) for k in ("weekend", "race")],
    kv_url="https://example.org/hints",
    scheduler_key="y" * 40,
)


def active(db):
    command(db, "ALERTS", "1", NOW, "")
    command(db, "CONFIRM ALERTS", "2", NOW + timedelta(seconds=10), "")
    return sync(db, RACES, NOW + timedelta(minutes=1))


def test_two_workers(db):
    hints = active(db)
    assert len(hints) == 4
    first = hints[0]
    sent = []

    def send(payload):
        sent.append(payload)
        return "wamid.1"

    def run(_):
        dispatch(
            db,
            S,
            first["key"],
            lambda y, force: RACES,
            send,
            lambda: datetime.fromtimestamp(first["due"], UTC),
        )

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(run, range(2)))
    assert len(sent) == 1
    assert sent[0]["name"] == "demo_weekend"
    assert len(sync(db, RACES, NOW + timedelta(days=1))) == 3


def test_stop_and_move(db):
    h = active(db)
    moved = RACES[0].model_copy(update={"start": RACES[0].start + timedelta(hours=1)})
    newer = sync(db, [moved], NOW + timedelta(hours=1))
    assert not {x["key"] for x in newer}.intersection(x["key"] for x in h)
    command(db, "STOP", "3", NOW + timedelta(days=1), "")
    assert not sync(db, RACES, NOW + timedelta(days=2))
    assert not db.one("select count(*) from reminder where state='pending'")[0]
