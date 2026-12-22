from ..contracts import Review


def review(call, event, inventory, preview, previous, lab):
    return call(
        "reviewer",
        {
            "event": event,
            "inventory": inventory,
            "preview": preview,
            "previous": previous,
            "lab": lab,
        },
        Review,
    )
