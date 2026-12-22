from typing import Literal

from app.contracts import Strict


class Research(Strict):
    lookup: Literal["circuit", "schedule", "none"]
    theme: Literal["pit", "snacks", "lights", "tyres"]
    abstain: bool


class Copy(Strict):
    variant: str
    draft: str
    evidence: str
    reason: Literal["match", "rotate", "draft", "abstain"]


class Review(Strict):
    passed: bool
    codes: list[
        Literal[
            "wrong_event",
            "wrong_time",
            "wrong_kind",
            "unapproved",
            "repeated",
            "unsupported",
            "unsafe",
        ]
    ]


class Result(Strict):
    variant: str | None = None
    draft: str | None = None
    trace: dict
