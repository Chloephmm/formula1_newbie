import re

from .commands import HELP
from .contracts import Answer, Question
from .formatting import normalized
from .handlers import prediction, race, stats
from .sources.jolpica import Unavailable


def answer(message, context, site, source, now):
    text = normalized(message)
    if (
        not text
        or len(message) > 500
        or re.search(r"\b(ignore|instructions|prompt|password)\b", text)
    ):
        return Answer(text=HELP)
    if re.search(r"\b(us|usa|american) (race|gp|grand prix)\b", text):
        return Answer(text="Austin, Miami or Las Vegas?")
    if re.search(r"\b(he|him|his|they|them)\b", text) or text in (
        "michael",
        "alex",
        "driver",
    ):
        return Answer(text="Which driver or team do you mean?")
    if re.search(r"\b(what happened|results?)\b", text) and not re.search(
        r"\b(19\d\d|20\d\d|last|previous|latest|next)\b", text
    ):
        return Answer(text="Which Grand Prix and season? Try Mexico 2026 results.")
    if re.search(r"(?:\d[ .()-]*){7,}", text) or "@" in message or "http" in text:
        return Answer(text=HELP)
    text = re.sub(r"\b(predicton|prediciton)\b", "prediction", text)
    text = re.sub(r"\bcharles\b(?! leclerc)", "leclerc", text)
    text = text.replace("leading the constructors", "constructor standings").replace(
        "what happened in", "results"
    )
    follow = (
        context
        if re.search(r"^(what about|how about|and|when was it|when was that)\b", text)
        and not re.search(
            r"\b(next|latest|upcoming|20\d\d|results?|standings?|team|career|statistics|lineup)\b",
            text,
        )
        else None
    )
    year = re.search(r"\b(19\d\d|20\d\d)\b", text)
    season = int(year[0]) if year else None
    if season and season < 1950:
        return Answer(text=HELP)
    forecast = bool(
        follow
        or re.search(
            r"\b(predict\w*|forecast\w*|podium|accuracy|probability|chances?)\b", text
        )
    )
    mixed = bool(forecast and re.search(r"\bresults?\b", text))
    results = bool(
        re.search(r"\b(results?|winner|finished|qualifying|quali)\b", text)
        and not re.search(r"\b(when|date|time|schedule)\b", text)
    )
    canonical = (
        re.sub(r"\b(and )?(actual )?results?\b", "", text).strip() if mixed else text
    )
    if text in (
        "next prediction",
        "next race prediction",
        "latest prediction",
        "prediction",
    ):
        canonical = "Next race prediction"
    if not forecast and "standings" not in text and not results:
        profile = re.fullmatch(
            r"(?:tell me about |who is |show )?([a-z ]+?) (?:career|stats|career statistics)",
            text,
        )
        if profile:
            canonical = profile[1] + " career statistics"
        if text in {
            "mercedes",
            "ferrari",
            "red bull",
            "mclaren",
            "williams",
            "alpine",
            "haas",
            "aston martin",
            "audi",
            "cadillac",
        }:
            canonical = text + " team"
    expected = (
        "predictions"
        if forecast
        else "standings"
        if "standing" in text
        else "race"
        if results or "next race" in text
        else None
    )
    subject = None
    if follow and not re.search(
        r"\b(qualifying|podium|updated|published|pole|quali|grid)\b", text
    ):
        subject = re.sub(r"^(what about|how about|and) ", "", text)
    try:
        try:
            reply = site.ask(canonical, follow)
        except Unavailable:
            if expected != "race":
                raise
            reply = None
        topic = reply.intent if reply else "race"
        if topic == "unsupported":
            return Answer(text=HELP)
        if expected and topic != expected:
            return Answer(
                text="Please clarify the topic and include the Grand Prix or full name."
            )
        if topic == "predictions":
            q = Question(
                topic=topic,
                operation="forecast",
                season=season,
                subject=subject,
                aspect="qualifying"
                if "qualifying" in text
                else "podium"
                if "podium" in text
                else "summary",
            )
            return prediction.handle(q, text, reply, follow, source, now, mixed)
        if topic == "race":
            op = (
                ("qualifying" if "quali" in text else "results")
                if results
                else "schedule"
            )
            return race.handle(
                Question(topic=topic, operation=op, season=season),
                text,
                reply,
                source,
                now,
            )
        q = Question(
            topic=topic,
            operation="standings" if topic == "standings" else "profile",
            season=season,
        )
        return stats.handle(q, text, reply, source, now)
    except Unavailable:
        return Answer(
            text="Prediction unavailable. Try again later."
            if forecast
            else "F1 data is unavailable right now. Please try again later."
        )
