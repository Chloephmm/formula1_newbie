import httpx

from .templates import variables


class Rejected(Exception):
    pass


def template_body(t, race):
    return {
        "name": t.name,
        "language": {"code": t.language},
        "components": [
            {
                "type": "body",
                "parameters": [{"type": "text", "text": v} for v in variables(race)],
            }
        ],
    }


class Gateway:
    def __init__(self, settings):
        self.s = settings

    def send(self, body):
        s = self.s
        endpoint = "messages"
        if isinstance(body, str):
            if not s.chat:
                raise Rejected("chat_off")
            payload = {
                "type": "text",
                "text": {"body": body[:4000], "preview_url": False},
            }
        else:
            if body.get("name") == "hello_world" and s.sample and not s.registered:
                body = {"name": "hello_world", "language": {"code": "en_US"}}
            else:
                t = next(
                    (
                        t
                        for t in s.templates
                        if t.approved
                        and t.name == body["name"]
                        and t.language == body["language"]["code"]
                    ),
                    None,
                )
                if not (s.alerts and t):
                    raise Rejected("unapproved")
                if t.category == "marketing":
                    if not s.marketing:
                        raise Rejected("ineligible")
                    endpoint = "marketing_messages"
            payload = {"type": "template", "template": body}
        payload.update(messaging_product="whatsapp", to=s.owner[1:])
        if endpoint == "marketing_messages":
            payload["product_policy"] = "STRICT"
        r = httpx.post(
            f"https://graph.facebook.com/{s.graph_version}/{s.phone_id}/{endpoint}",
            headers={"Authorization": "Bearer " + s.token},
            json=payload,
            timeout=8,
            follow_redirects=False,
        )
        if 400 <= r.status_code < 500:
            raise Rejected("check_token" if r.status_code in (401, 403) else "rejected")
        r.raise_for_status()
        mid = r.json()["messages"][0]["id"]
        if not isinstance(mid, str) or not mid:
            raise ValueError()
        return mid


def submit(db, key, generation, send, body):
    # Commit a single attempt before calling this. Ambiguous failures stay closed.
    provider_id = error = None
    try:
        provider_id = send(body)
        state = "accepted"
    except Rejected as exc:
        state, error = "blocked", str(exc)
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, TimeoutError):
        state, error = "unknown", "verify_provider"
    with db.tx() as c:
        c.execute(
            """UPDATE delivery SET state=%s,provider_message_id=%s,error_code=%s,updated_at=now()
           WHERE logical_key=%s AND generation=%s""",
            (state, provider_id, error, key, generation),
        )
        if key.startswith("chat:"):
            c.execute(
                "UPDATE inbox SET reply_id=%s,state=%s,updated_at=now() WHERE message_id=%s",
                (provider_id, state, key[5:]),
            )
        elif key.startswith("alert:"):
            c.execute(
                "UPDATE reminder SET state=%s WHERE hint=%s AND generation=%s",
                (state, key[6:], generation),
            )
    return state


def status(db, mid, state):
    order = {"accepted": 0, "sent": 1, "failed": 2, "delivered": 3, "read": 4}
    with db.tx() as c:
        row = c.execute(
            "SELECT logical_key,state FROM delivery WHERE provider_message_id=%s FOR UPDATE",
            (mid,),
        ).fetchone()
        if not row or state not in order or order[state] <= order.get(row[1], 0):
            return
        c.execute(
            "UPDATE delivery SET state=%s,updated_at=now() WHERE provider_message_id=%s",
            (state, mid),
        )
        if row[0].startswith("alert:"):
            c.execute("UPDATE reminder SET state=%s WHERE hint=%s", (state, row[0][6:]))
        else:
            c.execute("UPDATE inbox SET state=%s WHERE reply_id=%s", (state, mid))
