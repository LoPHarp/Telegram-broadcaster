"""«Добавить пост»: a post at a time of its own next to the schedule, with a variant or a text and files of its own."""
import os
from datetime import timedelta

from rassylka import errors
from rassylka.db import dt_parse
from tests.test_backend import bk, qapp  # noqa: F401
from tests.test_engine import run, setup


def _send(engine, clock, repo, rid):
    clock.t = dt_parse(repo.run(rid).planned_at)
    repo.set("next_send_allowed", "")
    run(engine.tick())
    return repo.run(rid)


def test_the_schedule_keeps_its_own_post(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    planned = repo.regular_runs(cid)[0]
    rid, err = engine.add_post(cid, clock.t + timedelta(hours=1), text="Только сегодня")
    assert err == "" and repo.run(rid).extra == 1
    engine.ensure_planned()
    assert [r.id for r in repo.regular_runs(cid)] == [planned.id]
    done = _send(engine, clock, repo, rid)
    assert done.status == "sent" and gw.sent[-1].text == "Только сегодня" and done.sent_text == "Только сегодня"
    # the cycle is not used up by it: the planned one is where it was
    kept = repo.regular_runs(cid)
    assert [r.id for r in kept] == [planned.id] and kept[0].planned_at == planned.planned_at


def test_replan_dice_and_spread_leave_it_alone(engine, repo, content, clock):
    ids = setup(engine, repo, content, 4)
    when = clock.t + timedelta(days=1, hours=2)
    rid, _ = engine.add_post(ids[0], when, variant=0)
    engine.replan()
    engine.reroll()
    engine.reroll(ids[0])
    moves, _ = engine.plan_spread()
    assert rid not in {m[0] for m in moves}
    assert dt_parse(repo.run(rid).planned_at) == when and len(repo.regular_runs(ids[0])) == 1
    assert not engine.can_reroll_run(repo.run(rid))
    assert engine.step_run_day(rid, 1) == "" and dt_parse(repo.run(rid).planned_at) == when + timedelta(days=1)
    assert engine.step_run_day(rid, -1) == ""


def test_variants_go_in_turn_past_it(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    content.add_variant(None, 0)
    content.set_variant(None, 1, "Второй вариант")
    rid, _ = engine.add_post(cid, clock.t + timedelta(hours=1), variant=1)
    plan = content.variant_plan(cid, repo.active_runs(cid))
    assert plan[rid] == 1 and plan[repo.regular_runs(cid)[0].id] == 0
    _send(engine, clock, repo, rid)
    assert gw.sent[-1].text == "Второй вариант"
    assert content.upcoming_variants(cid, 1) == [0]  # the turn has not moved
    # «the next in turn» does move it
    rid, _ = engine.add_post(cid, clock.t + timedelta(hours=1))
    _send(engine, clock, repo, rid)
    assert gw.sent[-1].text == "Продам кафе" and content.upcoming_variants(cid, 1) == [1]


def test_a_removed_variant_does_not_leave_a_wrong_number(engine, repo, content, clock):
    (cid,) = setup(engine, repo, content, 1)
    for i, t in enumerate(("два", "три"), 1):
        content.add_variant(None, i - 1)
        content.set_variant(None, i, t)
    a, _ = engine.add_post(cid, clock.t + timedelta(hours=1), variant=1)
    b, _ = engine.add_post(cid, clock.t + timedelta(hours=2), variant=2)
    content.remove_variant(None, 1)
    assert repo.run(a).want_variant is None and repo.run(b).want_variant == 1
    assert content.post_for_run(repo.run(b))[0].text == "три"
    repo.update_run(b, want_variant=9)  # e.g. the chat now follows a shorter announcement
    assert content.post_for_run(repo.run(b))[0].text in ("Продам кафе", "три")


def test_own_files_are_copied_and_cleaned_up(engine, repo, content, clock, gw, make_file):
    (cid,) = setup(engine, repo, content, 1)
    rid, _ = engine.add_post(cid, clock.t + timedelta(hours=1), text="С картинкой")
    a, b = make_file("a.jpg"), make_file("b.jpg")
    content.set_run_files(rid, [a, b])
    rows = repo.attachments("run", rid)
    assert [r.name for r in rows] == ["a.jpg", "b.jpg"] and all(os.path.isfile(r.file_path) for r in rows)
    content.set_run_files(rid, [rows[1].file_path])  # one is taken away
    assert not os.path.isfile(rows[0].file_path) and [r.name for r in repo.attachments("run", rid)] == ["b.jpg"]
    done = _send(engine, clock, repo, rid)
    assert done.status == "sent" and gw.sent[-1].kind == "album"
    assert not repo.attachments("run", rid) and not os.path.isfile(rows[1].file_path)
    assert os.path.isfile(a)  # the user's own files are never touched


def test_a_half_sent_one_is_finished_with_its_own_text(engine, repo, content, clock, gw, make_file):
    (cid,) = setup(engine, repo, content, 1)
    repo.set_global_caption_mode(False)
    rid, _ = engine.add_post(cid, clock.t + timedelta(hours=1), text="{Раз|Два} {раз|два}")
    content.set_run_files(rid, [make_file("a.jpg")])
    gw.failures[repo.channel(cid).tg_peer_id] = [None, errors.FloodWait(seconds=60)]
    r1 = _send(engine, clock, repo, rid)
    assert r1.partial and repo.attachments("run", rid)
    clock.t += timedelta(minutes=5)
    assert _send(engine, clock, repo, rid).status == "sent"
    assert [x.kind for x in gw.sent] == ["album", "text"] and "{" not in gw.sent[-1].text


def test_refusals_and_a_switched_off_chat(engine, repo, content, clock):
    (cid,) = setup(engine, repo, content, 1)
    assert engine.add_post(cid, clock.t)[1] == "past"
    assert engine.add_post(999, clock.t + timedelta(hours=1))[1] == "gone"
    rid, _ = engine.add_post(cid, clock.t + timedelta(hours=1), text="x")
    assert engine.edit_post(repo.regular_runs(cid)[0].id, clock.t + timedelta(hours=3)) == "gone"  # only one-off posts
    assert engine.edit_post(rid, clock.t + timedelta(hours=3), text="y") == "" and repo.run(rid).own_text == "y"
    engine.set_channel_enabled(cid, False)
    assert repo.run(rid).status == "skipped" and repo.run(rid).note == "chat_off"
    assert engine.add_post(cid, clock.t + timedelta(hours=1))[1] == "off"


def test_the_dialog_saves_shows_and_changes_a_post(bk, make_file):  # noqa: F811
    cid = bk.repo.add_channel(1, "A", "group", 5)
    bk.content.set_global_text("Общий")
    bk.engine.ensure_planned()
    d = bk.postDraft(0, 0)
    assert d["cid"] == cid and d["runId"] == 0 and [c["key"] for c in bk.postChoices(cid)] == [0, -2]
    day = (bk.engine.now() + timedelta(days=1)).date().isoformat()
    assert bk.savePost(0, cid, day, "03:15", -2, "  ", []) == bk.t("post_empty")
    assert bk.savePost(0, cid, "2020-01-01", "12:00", 0, "", []) == bk.t("arr_past")
    pic = make_file("p.jpg")
    # a time at night chosen by the user stays as it is
    assert bk.savePost(0, cid, day, "03:15", -2, "**Свой** текст", [pic]) == ""
    row = next(r for r in bk.chatRuns(cid, 10) if r["oneOff"])
    assert row["time"] == "03:15" and row["ownText"] and row["text"] == "Свой текст"
    d = bk.postDraft(cid, row["id"])
    assert d["choice"] == -2 and d["text"] == "**Свой** текст" and [f["name"] for f in d["files"]] == ["p.jpg"]
    assert bk.savePost(row["id"], cid, day, "04:00", 0, "", []) == ""
    r = bk.repo.run(row["id"])
    assert r.want_variant == 0 and r.own_text is None and not bk.repo.attachments("run", r.id)
    assert len(bk.repo.regular_runs(cid)) == 1


def test_removing_a_chat_takes_its_files(engine, repo, content, clock, make_file):
    (cid,) = setup(engine, repo, content, 1)
    rid, _ = engine.add_post(cid, clock.t + timedelta(hours=1), text="x")
    content.set_run_files(rid, [make_file("a.jpg")])
    path = repo.attachments("run", rid)[0].file_path
    content.remove_channel(cid)
    assert not repo.q("SELECT id FROM attachment WHERE owner_type='run'") and not os.path.isfile(path)
