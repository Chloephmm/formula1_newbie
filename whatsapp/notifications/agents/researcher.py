from ..contracts import Research


def research(call, event):
    choice = call(
        "researcher",
        {"event": event, "lookups": ["circuit", "schedule", "none"]},
        Research,
    )
    if choice.abstain:
        raise ValueError("abstained")
    lookup = {"circuit": event["circuit"], "schedule": event["start"], "none": None}
    return {
        "id": event["id"] + "-" + choice.lookup,
        "value": lookup[choice.lookup],
        "theme": choice.theme,
    }
