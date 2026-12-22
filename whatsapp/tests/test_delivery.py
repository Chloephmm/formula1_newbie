import json
from datetime import UTC, datetime

import httpx
from fastapi.testclient import TestClient
from test_config import LIVE

from app.config import Settings
from app.main import create_app
from app.meta_gateway import status
from app.signing import signed


def test_signed_replay(db, respx_mock):
    s = Settings(**LIVE)
    client = TestClient(create_app(s, db))
    path = "/inbound"
    body = json.dumps(
        {
            "mid": "abc",
            "text": "HELP",
            "sender": s.owner,
            "at": int(datetime.now(UTC).timestamp()),
        }
    ).encode()
    route = respx_mock.post("https://graph.facebook.com/v23.0/123/messages").respond(
        json={"messages": [{"id": "wamid.1"}]}
    )
    headers = signed(s.signing_key, path, body)
    assert client.post(path, content=body).status_code == 401
    assert client.post(path, content=body, headers=headers).json()["ok"]
    assert client.post(path, content=body, headers=headers).status_code == 409
    assert client.post(
        path, content=body, headers=signed(s.signing_key, path, body)
    ).json()["ok"]
    assert (
        route.call_count == 1
        and json.loads(route.calls[0].request.content)["to"] == s.owner[1:]
    )
    status(db, "wamid.1", "delivered")
    status(db, "wamid.1", "sent")
    assert db.one("select state from delivery")[0] == "delivered"


def test_timeout(db, respx_mock):
    s = Settings(**LIVE)
    client = TestClient(create_app(s, db))
    route = respx_mock.post("https://graph.facebook.com/v23.0/123/messages").mock(
        side_effect=httpx.ReadTimeout("timeout")
    )
    for number, age in [
        (s.owner, 86401),
        ("+14165550125", 0),
        (s.owner, 1),
        (s.owner, 1),
    ]:
        body = json.dumps(
            {
                "mid": "x" + str(age),
                "text": "HELP",
                "sender": number,
                "at": int(datetime.now(UTC).timestamp()) - age,
            }
        ).encode()
        assert (
            client.post(
                "/inbound",
                content=body,
                headers=signed(s.signing_key, "/inbound", body),
            ).status_code
            == 200
        )
    assert route.call_count == 1
    assert db.one("select state from delivery")[0] == "unknown"
