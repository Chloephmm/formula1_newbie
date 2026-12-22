from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from app.commands import command
from app.contracts import Context


def test_claim(db):
    now = datetime.now(UTC)
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(lambda _: db.claim("abc", now), range(2))) == 1
    later = now + timedelta(minutes=3)
    assert db.claim("abc", later)
    assert db.reserve_chat("abc", later, later)
    assert not db.claim("abc", later + timedelta(minutes=10))


def test_consent(db):
    now = datetime.now(UTC)

    def send(text, n):
        return command(db, text, "msg" + str(n), now + timedelta(seconds=n), "help")

    send("CONFIRM ALERTS", 0)
    assert not db.enabled()
    send("ALERTS", 1)
    send("CONFIRM ALERTS", 2)
    assert db.enabled()
    db.context_save(Context(season=2026, raceName="Mexico"), now)
    assert db.context(now).season == 2026
    assert not db.context(now + timedelta(hours=24))
    send("RESET", 3)
    assert db.enabled()
    send("STOP", 5)
    send("STOP", 5)
    send("START", 4)
    assert db.state() == "stopped"
    send("START", 6)
    assert db.state() == "off"
    assert db.one("select count(*) from consent_event where action='STOP'")[0] == 1


def test_rate(db):
    assert db.rate()
    assert not db.rate()
    assert not db.rate()
