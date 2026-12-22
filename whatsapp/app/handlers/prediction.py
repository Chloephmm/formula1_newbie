import re

from ..contracts import Answer
from ..formatting import normalized, render
from ..sources.jolpica import Unavailable
from .race import actual, resolve


def handle(q, text, reply, context, source, now, mixed):
    if reply.heading in ("Published model accuracy", "How predictions work"):
        if "accuracy" not in text and "work" not in text:
            raise Unavailable()
        return Answer(text=render(reply))
    if not reply.context and not q.season and not context:
        return Answer(
            text=render(reply)
            if reply.heading == "Prediction unavailable" and not reply.sections
            else "Prediction unavailable. Please include the Grand Prix and season."
        )
    if context:
        race = resolve(normalized(context.raceName), context.season, source, now)
    else:
        race = resolve(text, q.season, source, now)

    def result():
        try:
            return actual(race, None, source, "qualifying" in text, now)
        except Unavailable:
            return "Official result unavailable."

    if not reply.context:
        message = "Prediction unavailable for " + race.name + "."
        if race.start <= now and q.season:
            message += "\nActual result\n" + result()
        return Answer(text=message, event=race.name)
    if (
        not context
        and not q.season
        and re.search(r"\b(next|latest|upcoming|current)\b", text)
        and (
            reply.context.season != race.season
            or normalized(reply.context.raceName) != normalized(race.name)
        )
    ):
        race = source.upcoming(now, True)
    if (
        reply.context.season != race.season
        or normalized(reply.context.raceName) != normalized(race.name)
        or normalized(reply.heading) != normalized(race.name + " prediction")
    ):
        raise Unavailable()
    if q.subject and normalized(q.subject) not in normalized(
        reply.body + " " + render(reply)
    ):
        raise Unavailable()
    if (
        ("post qualifying" in text or "actual qualifying" in text)
        and "post-qualifying" not in reply.body.lower()
        or ("pre qualifying" in text or "predicted qualifying" in text)
        and "predicted qualifying" not in reply.body.lower()
    ):
        return Answer(text="That qualifying version is unavailable.")
    message = render(reply)
    if mixed:
        message = "Forecast\n" + message + "\nActual result\n" + result()
    return Answer(
        text=message,
        context=reply.context,
        event=race.name,
        freshness=reply.sourceUpdatedAt,
    )
