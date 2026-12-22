from app.templates import valid

from ..contracts import Copy


def write(call, event, evidence, inventory, previous, lab):
    copy = call(
        "copywriter",
        {
            "event": event,
            "evidence": evidence,
            "inventory": inventory,
            "previous": previous,
            "mode": "lab" if lab else "selection",
        },
        Copy,
    )
    if copy.evidence != evidence["id"] or copy.reason == "abstain":
        raise ValueError()
    if lab:
        if copy.variant or not valid(copy.draft):
            raise ValueError()
        return None, copy.draft
    if (
        copy.draft
        or copy.variant not in inventory
        or (copy.variant == previous and len(inventory) > 1)
    ):
        raise ValueError()
    return copy.variant, inventory[copy.variant]["body"]
