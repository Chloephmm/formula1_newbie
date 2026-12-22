import re

from ..contracts import Answer
from ..formatting import normalized, render
from ..sources.jolpica import Unavailable
from ..templates import variables

ALIASES = {
    "mexico": "mexico city",
    "brazil": "sao paulo",
    "brazilian": "sao paulo",
    "austin": "united states",
    "vegas": "las vegas",
    "britain": "british",
    "japan": "japanese",
    "canada": "canadian",
    "australia": "australian",
    "italy": "italian",
    "spain": "spanish",
    "saudi arabia": "saudi arabian",
    "china": "chinese",
}


def resolve(text, season, source, now, actual=False):
    if re.search(r"\b(next|upcoming|latest|current)\b", text) and not actual:
        return source.upcoming(now)
    year = season or now.year
    races = source.year(year)
    found = []
    for race in races:
        name = normalized(race.name).split(" grand prix")[0]
        aliases = {name, normalized(race.circuit)} | {
            a for a, b in ALIASES.items() if name in (a, b)
        }
        if any(f" {alias} " in f" {text} " for alias in aliases):
            found.append(race)
    if len(found) == 1:
        return found[0]
    if found or season and not re.search(r"\b(last|previous)\b", text):
        raise Unavailable()
    if actual or re.search(r"\b(last|previous)\b", text):
        past = [r for r in races if r.start < now]
        if not past and not season:
            past = source.year(year - 1)
        if past:
            return past[-1]
        raise Unavailable()
    return source.upcoming(now)


def actual(race, reply, source, qualifying, now):
    session = "qualifying" if qualifying else "race result"
    if (
        reply
        and reply.intent == "race"
        and normalized(reply.heading) == normalized(race.name + " " + session)
        and str(race.season) in reply.body
        and any(
            s.kind == "ranking" and normalized(s.title) == session and s.items
            for s in reply.sections
        )
    ):
        return render(reply)
    if race.start > now and not qualifying:
        raise Unavailable()
    return f"{race.name} {race.season} {session} (Jolpica)\n" + source.result(
        race, qualifying
    )


def handle(q, text, reply, source, now):
    results = q.operation in ("results", "qualifying")
    try:
        race = resolve(text, q.season, source, now, results)
    except Unavailable:
        if results or not re.search(r"\b(next|upcoming)\b", text):
            raise
        race, stamp = source.last_schedule(now)
        return Answer(
            text=f"Unverified schedule saved {stamp.date()}. {race.name} — {variables(race)[1]}. Check again later.",
            freshness=stamp,
        )
    if results:
        return Answer(
            text=actual(race, reply, source, q.operation == "qualifying", now),
            event=race.name,
        )
    if reply and normalized(reply.heading) == normalized(race.name):
        expected = f"Round {race.round} of the {race.season} season."
        if expected not in reply.body:
            raise Unavailable()
        for section in reply.sections:
            if section.kind == "facts":
                for fact in section.items:
                    if (
                        fact.label == "Start"
                        and race.start.strftime("%H:%M") not in fact.value
                    ):
                        raise Unavailable()
        details = render(reply, skip={"Date", "Start"})
    elif reply and "Grand Prix" in reply.heading:
        raise Unavailable()
    else:
        details = f"{race.name} • Round {race.round}"
    return Answer(
        text=details + "\nRace start — " + variables(race)[1], event=race.name
    )
