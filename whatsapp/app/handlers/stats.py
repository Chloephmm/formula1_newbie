from ..contracts import Answer
from ..formatting import normalized, render
from ..sources.jolpica import Unavailable


def handle(q, text, reply, source, now):
    if q.topic in ("teams", "drivers"):
        heading = normalized(reply.heading)
        if q.subject and normalized(q.subject) not in heading:
            return Answer(text="Which driver or team do you mean? Try the full name.")
        if not any(
            w in text.split()
            for w in heading.split()
            if len(w) >= 3 and w not in ("team", "driver", "information")
        ):
            return Answer(text="Please include the full driver or team name.")
        return Answer(text=render(reply), freshness=reply.sourceUpdatedAt)
    if reply.heading == "How F1 scoring works":
        return Answer(text=render(reply))
    stamp = reply.sourceUpdatedAt
    year = q.season or now.year
    try:
        stale = (
            not stamp
            or not stamp.tzinfo
            or stamp.year != year
            or any(stamp < r.start < now for r in source.year(year))
        )
    except Unavailable:
        stale = True
    if stale:
        try:
            live = source.standings(year, "constructor" in text or "team" in text)
            return Answer(text=live, source="Jolpica")
        except Unavailable:
            if q.season and (not stamp or stamp.year != year):
                return Answer(text="Standings unavailable for that season.")
            return Answer(
                text="Potentially stale. " + render(reply, head="Saved standings"),
                freshness=stamp,
            )
    return Answer(text=render(reply), freshness=stamp)
