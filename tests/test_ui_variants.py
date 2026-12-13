"""Interface variants (Пульт / Планировщик / Мессенджер / Классический): the choice is saved, the default is Пульт."""
from tests.test_backend import bk, qapp  # noqa: F401  (fixtures)


def test_default_variant_is_pult(bk):  # noqa: F811
    st = bk.settings
    assert st["uiVariant"] == "pult"
    assert st["uiVariants"] == ["pult", "planner", "messenger", "classic"]


def test_variant_is_saved_and_unknown_ignored(bk):  # noqa: F811
    for v in ("planner", "messenger", "classic", "pult"):
        bk.setSetting("uiVariant", v)
        assert bk.settings["uiVariant"] == v
        assert bk.repo.get("ui_variant") == v
    bk.setSetting("uiVariant", "nonsense")
    assert bk.settings["uiVariant"] == "pult"


def test_broken_stored_value_falls_back_to_pult(bk):  # noqa: F811
    bk.repo.set("ui_variant", "zzz")
    assert bk.settings["uiVariant"] == "pult"


def test_bridge_edits_the_queue_and_spread_draft(bk):  # noqa: F811
    import random
    ids = [bk.repo.add_channel(-100100 - i, f"Чат {i}", "group", 100) for i in range(5)]
    bk.content.set_global_text("Продам кафе")
    bk.engine.replan()
    bk.refresh_all()
    rows = bk.upcoming.items()
    assert len(rows) == 5
    r0 = rows[0]
    assert r0["cid"] in ids and r0["iso"] and r0["time"] and r0["dayIso"]
    # a time typed by hand
    assert bk.setRunTime(r0["id"], "23:50")
    assert next(x for x in bk.upcoming.items() if x["id"] == r0["id"])["time"] == "23:50"
    assert bk.setRunTime(r0["id"], "ab:cd") is False
    # the draft changes nothing until «Применить»
    before = sorted((x["id"], x["iso"]) for x in bk.upcoming.items())
    bk.engine.rng = random.Random(3)
    bk.startSpread()
    sp = bk.spread
    assert sp["active"] and sp["count"] > 0 and sp["items"][0]["toIso"] and sp["title"]
    assert sorted((x["id"], x["iso"]) for x in bk.upcoming.items()) == before
    ghosts = [i for c in bk.planCalendar["cells"] for i in c["items"] if i["ghost"]]
    drafts = [d for c in bk.planCalendar["cells"] for d in c["draft"]]
    assert len(drafts) == sp["count"] and len(ghosts) <= sp["count"]
    bk.applySpread()
    assert not bk.spread["active"] and bk.spread["canRevert"]
    assert sorted((x["id"], x["iso"]) for x in bk.upcoming.items()) != before
    bk.revertSpread()
    assert sorted((x["id"], x["iso"]) for x in bk.upcoming.items()) == before
    bk.startSpread()
    bk.cancelSpread()
    assert not bk.spread["active"]
