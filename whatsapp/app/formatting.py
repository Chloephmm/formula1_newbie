import re
import unicodedata

from .reminders import NY


def normalized(text):
    return " ".join(
        re.findall(
            r"[a-z0-9]+",
            unicodedata.normalize("NFKD", text)
            .encode("ascii", "ignore")
            .decode()
            .lower(),
        )
    )


def render(reply, *, head=None, skip=()):
    lines = [head or reply.heading, reply.body]
    for section in reply.sections:
        if section.kind == "paragraph":
            lines.append(section.text)
        elif section.kind == "ranking":
            lines.append(section.title)
            lines.extend(f"{r.rank}. {r.label} — {r.value}" for r in section.items[:10])
        elif section.kind == "facts":
            lines.extend(
                f"{r.label} — {r.value}" for r in section.items if r.label not in skip
            )
        elif section.kind == "link" and section.href in {
            "https://f1forecast.streamlit.app/",
            "https://formula1-newbie.vercel.app/",
        }:
            lines.append(section.href)
    if reply.sourceUpdatedAt:
        stamp = reply.sourceUpdatedAt
        lines.append(
            "Source date "
            + (
                stamp.astimezone(NY).strftime("%Y-%m-%d %H:%M %Z")
                if stamp.tzinfo
                else stamp.date().isoformat()
            )
        )
    return "\n".join(lines)[:3500]
