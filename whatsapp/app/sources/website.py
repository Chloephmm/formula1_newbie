from datetime import datetime
from typing import Literal

import httpx
from pydantic import BaseModel, Field

from ..contracts import Context, Strict, Topic
from .jolpica import Unavailable

URL = "https://formula1-newbie.vercel.app/api/f1-buddy"


class Fact(Strict):
    label: str
    value: str


class Rank(Fact):
    rank: int
    image: str | None = None


class Facts(Strict):
    kind: Literal["facts"]
    items: list[Fact]


class Ranking(Strict):
    kind: Literal["ranking"]
    title: str
    items: list[Rank]


class Paragraph(Strict):
    kind: Literal["paragraph"]
    text: str


class Link(Strict):
    kind: Literal["link"]
    label: str
    href: str


class Reply(BaseModel):
    intent: Topic
    heading: str
    body: str
    sections: list[Facts | Ranking | Paragraph | Link] = Field(max_length=30)
    context: Context | None = None
    sourceUpdatedAt: datetime | None = None


class Website:
    def ask(self, message, context=None):
        if not message.strip() or len(message.encode("utf-16-le")) > 1000:
            raise Unavailable()
        payload = {"message": message}
        if context:
            payload["context"] = context.model_dump()
        try:
            response = httpx.post(URL, json=payload, timeout=7, follow_redirects=False)
            response.raise_for_status()
            return Reply.model_validate_json(response.content)
        except (ValueError, httpx.HTTPError) as exc:
            raise Unavailable("F1 Buddy website unavailable") from exc
