from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Context(Strict):
    raceName: str = Field(min_length=1, max_length=100)
    season: int = Field(ge=1950, le=2100)


Topic = Literal["race", "standings", "drivers", "teams", "predictions", "unsupported"]
Kind = Literal["weekend", "race"]


class Question(Strict):
    topic: Topic
    operation: Literal[
        "schedule", "results", "qualifying", "profile", "standings", "forecast"
    ]
    event: str | None = None
    season: int | None = Field(None, ge=1950, le=2100)
    subject: str | None = None
    aspect: Literal[
        "summary", "qualifying", "podium", "driver", "updated", "winner"
    ] = "summary"


class Answer(Strict):
    text: str
    source: str = "F1 Buddy"
    freshness: datetime | None = None
    event: str | None = None
    context: Context | None = None


class Template(Strict):
    name: str = Field(pattern=r"^[a-z0-9_]{1,100}$")
    language: str = Field(pattern=r"^en(_[A-Z]{2})?$")
    kind: Kind
    category: Literal["utility", "marketing"]
    body: str = Field(max_length=200)
    approved: bool = False
    neutral: bool = False
