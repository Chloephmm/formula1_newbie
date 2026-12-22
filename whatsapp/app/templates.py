from .reminders import NY


def valid(body):
    return (
        body.count("{{1}}") == body.count("{{2}}") == 1
        and body.index("{{1}}") < body.index("{{2}}")
        and not any(x in body.replace("{{1}}", "").replace("{{2}}", "") for x in "{}")
        and body.endswith("Reply STOP to mute.")
        and len(body) <= 200
    )


def eligible(templates, kind, marketing):
    return [
        t
        for t in templates
        if t.approved
        and t.kind == kind
        and valid(t.body)
        and (t.category == "utility" or marketing)
    ]


def variables(race):
    return [race.name, race.start.astimezone(NY).strftime("%a %b %d, %Y %I:%M %p %Z")]


def select(templates, kind, marketing, recommended):
    choices = eligible(templates, kind, marketing)
    return next(
        (t for t in choices if t.name == recommended),
        next((t for t in choices if t.neutral), None),
    )
