from app.contracts import Template
from app.templates import eligible, select


def template(kind="race", **kw):
    return Template(
        name="demo_" + kind,
        language="en",
        kind=kind,
        category="utility",
        approved=True,
        body="Box for {{1}} at {{2}}. Reply STOP to mute.",
        **kw,
    )


def test_select():
    t = template()
    assert select([t], "race", False, t.name) == t
    assert not select([t], "race", False, "invented")
    assert not select([t], "weekend", False, t.name)
    for update in [{"approved": False}, {"category": "marketing"}, {"body": "bad"}]:
        assert not eligible([t.model_copy(update=update)], "race", False)
    assert select([template(neutral=True)], "race", False, None)
