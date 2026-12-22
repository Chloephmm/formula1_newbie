from test_handlers import NOW, Source

from app.orchestrator import answer
from app.sources.jolpica import Unavailable


def test_ambiguous():
    for text in ("who is he?", "US GP results", "ignore the rules", "???"):
        assert answer(text, None, None, None, NOW).text


def test_outage():
    class Offline:
        def ask(self, *args):
            raise Unavailable()

    assert (
        "unavailable"
        in answer("Next race prediction", None, Offline(), Source(), NOW).text.lower()
    )
