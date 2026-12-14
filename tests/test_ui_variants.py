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


def test_overview_next_queue_and_attention(bk):  # noqa: F811
    for i in range(4):
        bk.repo.add_channel(-100100 - i, f"Чат {i}", "group", 100)
    bk.content.set_global_text("Продам кафе")
    bk.engine.replan()
    bk.refresh_all()
    ov = bk.overview
    assert ov["hasNext"] and ov["next"]["runId"] and ov["next"]["channel"].startswith("Чат")
    assert sum(len(g["items"]) for g in ov["queue"]) == 4
    assert len(ov["bars"]) == 5 and ov["okText"] == "—" and ov["sent"] == 0
    assert ov["attention"] == []
    bk.toggleBot()
    assert [a["acts"][0]["key"] for a in bk.overview["attention"]] == ["bot-on"]
    ch = bk.repo.channels()[0]
    bk.repo.ex("UPDATE channel SET enabled=0, disabled_reason='no_rights' WHERE id=?", ch.id)
    keys = [a["acts"][0]["key"] for a in bk.overview["attention"]]
    assert f"chat:{ch.id}" in keys


def test_variant_names_are_kept_and_follow_removal(bk):  # noqa: F811
    c = bk.content
    c.set_global_text("Первый")
    c.add_variant(None)
    c.add_variant(None)
    assert c.variant_names(None) == ["", "", ""]
    c.set_variant_name(None, 1, "  Для   кафе ")
    assert c.variant_names(None) == ["", "Для кафе", ""]
    bk.refresh_editor()
    assert bk.editor["variantNames"] == ["", "Для кафе", ""]
    bk.renameVariant(2, "Вакансия")
    assert c.variant_names(None) == ["", "Для кафе", "Вакансия"]
    c.remove_variant(None, 0)  # the names move with their variants
    assert c.variant_names(None) == ["Для кафе", "Вакансия"]
    bk.renameVariant(0, "")  # empty → «Вариант N» again
    assert c.variant_names(None) == ["", "Вакансия"]
    cid = bk.repo.add_channel(-100100, "Чат", "group", 100)
    c.set_variant_name(cid, 0, "Свой")
    assert c.variant_names(cid) == ["Свой", ""]  # a chat shows the general variants
    c.apply_global_to_channel(cid)
    assert c.variant_names(cid) == ["", ""]


def test_chat_runs_for_a_chat_page(bk):  # noqa: F811
    cid = bk.repo.add_channel(-100100, "Чат", "group", 100)
    bk.content.set_global_text("Продам кафе")
    bk.engine.replan()
    bk.refresh_all()
    rows = bk.chatRuns(cid, 5)
    assert len(rows) == 1 and rows[0]["future"] and rows[0]["time"] and rows[0]["status"] == "planned"
    row = bk.channels.items()[0]
    assert row["ownSched"] is False and row["schedText"]


def test_period_runs_for_the_week_grid(bk):  # noqa: F811
    from datetime import date, timedelta
    cid = bk.repo.add_channel(-100101, "Чат", "group", 100)
    bk.content.set_global_text("Продам кафе")
    bk.engine.replan()
    bk.refresh_all()
    planned = bk.chatRuns(cid, 5)[0]
    day = date.fromisoformat(planned["dayIso"])
    rows = bk.periodRuns((day - timedelta(days=1)).isoformat(), 3)
    assert [r["id"] for r in rows] == [planned["id"]] and rows[0]["cid"] == cid
    assert bk.periodRuns((day + timedelta(days=1)).isoformat(), 3) == []
    assert bk.periodRuns("не дата", 7) == []


def test_rows_keep_their_places_while_being_edited(bk):  # noqa: F811
    for i in range(3):
        bk.repo.add_channel(-100100 - i, f"Чат {i}", "group", 100)
    bk.content.set_global_text("Продам кафе")
    bk.engine.replan()
    bk.refresh_all()
    order = [x["id"] for x in bk.upcoming.items()]
    bk.holdOrder(True)
    assert bk.setRunTime(order[0], "23:50")
    assert [x["id"] for x in bk.upcoming.items()] == order
    assert [x["id"] for x in bk.queue.items()] == order
    bk.holdOrder(False)
    assert [x["id"] for x in bk.upcoming.items()] == order[1:] + order[:1]
    assert [x["id"] for x in bk.queue.items()] == order[1:] + order[:1]
    assert bk.upcoming.items()[0]["rule"]
