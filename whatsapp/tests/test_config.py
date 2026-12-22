import pytest
from pydantic import ValidationError

from app.config import Settings

LIVE = {
    "owner": "+14165550123",
    "sender": "+14165550124",
    "phone_id": "123",
    "account_id": "234",
    "token": "test",
    "support": "support@example.org",
    "graph_version": "v23.0",
    "database_url": "postgresql://localhost/example",
    "signing_key": "x" * 40,
    "chat": True,
}


def test_default_off():
    s = Settings()
    assert not (s.chat or s.alerts or s.sample)


@pytest.mark.parametrize("key", list(set(LIVE) - {"chat"}))
def test_missing(key):
    with pytest.raises(ValidationError):
        Settings(**{k: v for k, v in LIVE.items() if k != key})


@pytest.mark.parametrize(
    "value", [LIVE["sender"], ["+14165550123"], "+14165550123,+14165550124", ""]
)
def test_one_owner(value):
    with pytest.raises(ValidationError):
        Settings(**{**LIVE, "owner": value})


def test_templates_required():
    assert Settings(**LIVE).chat
    with pytest.raises(ValidationError):
        Settings(**LIVE, alerts=True)
