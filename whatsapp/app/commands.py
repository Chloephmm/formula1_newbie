from datetime import timedelta

HELP = "Ask about races, standings, drivers, teams or predictions. Try Next race, Mercedes, Mexico 2026 results or Next podium prediction. ALERTS for reminders, RESET to forget the topic, SUPPORT for help."
COMMANDS = {
    "HELP",
    "SUPPORT",
    "STOP",
    "RESET",
    "START",
    "ALERTS",
    "STATUS",
    "CONFIRM ALERTS",
}
DISCLOSURE = "F1 Buddy sends up to two WhatsApp reminders per GP in New York time. Friday 10 am and 8 hours before Sunday races. Saturday or early starts use race morning or the previous evening. Reply CONFIRM ALERTS within 24 hours to opt in. Reply STOP to mute."


def command(db, text, mid, at, support):
    action = " ".join(text.upper().split())
    if action == "STOP":
        db.one("SELECT stop_owner(%s,%s)", (mid, at))
        return ""
    if action not in COMMANDS:
        return None
    with db.tx() as c:
        state, changed, offered = c.execute(
            "SELECT consent_state,changed_at,offered_at FROM owner_state FOR UPDATE"
        ).fetchone()
        if (
            changed
            and at < changed
            or state == "stopped"
            and (action != "START" or at <= changed)
        ):
            return ""
        if action == "HELP":
            return HELP
        if action == "SUPPORT":
            return "Support — " + support
        if action == "RESET":
            c.execute("UPDATE owner_state SET context=NULL,context_until=NULL")
            return "Conversation reset."
        if action == "STATUS":
            return "Alerts " + state + ". Send ALERTS for details."
        if action == "ALERTS":
            c.execute(
                "UPDATE owner_state SET offered_at=greatest(offered_at,%s)", (at,)
            )
            return "Alerts " + state + ". " + DISCLOSURE
        if action == "CONFIRM ALERTS" and not (
            offered and offered < at <= offered + timedelta(hours=24)
        ):
            return "Send ALERTS first to review the reminder settings."
        if action == "CONFIRM ALERTS" and state == "on":
            return "Race reminders are already enabled. Reply STOP to mute."
        if action == "START" and state != "stopped":
            return "Chat is enabled. Alerts " + state + "."
        if not c.execute(
            "INSERT INTO consent_event VALUES(%s,%s,'v1',%s) ON CONFLICT DO NOTHING RETURNING action",
            (mid, action, at),
        ).fetchone():
            return ""
        if action == "START":
            c.execute(
                "UPDATE owner_state SET consent_state='off',changed_at=%s,offered_at=NULL",
                (at,),
            )
            return "Chat enabled. Send ALERTS to opt in again."
        c.execute(
            """UPDATE owner_state SET consent_state='on',disclosure_version='v1',consent_at=%s,changed_at=%s,offered_at=NULL""",
            (at, at),
        )
        return "Race reminders enabled. Reply STOP to mute."
