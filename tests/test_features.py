"""Text variants, substitutions, auto switch-off, blackout days, daily summary, views."""
import asyncio
import os
import random
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from rassylka import errors, spin, summary
from rassylka.db import Repo, dt_parse, dt_str
from rassylka.gateway.base import SAVED
from tests.test_engine import MON, planned, setup


def run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------- substitutions
def test_spin_picks_one_option_per_group():
    seen = {spin.spin("{Продаю|Предлагаю} кафе", random.Random(i)) for i in range(40)}
    assert seen == {"Продаю кафе", "Предлагаю кафе"}


def test_spin_nested_and_count():
    t = "{Срочно|{Очень|Крайне} выгодно}!"
    assert spin.count(t) == 3
    seen = {spin.spin(t, random.Random(i)) for i in range(60)}
    assert seen == {"Срочно!", "Очень выгодно!", "Крайне выгодно!"}


def test_plain_braces_and_markup_stay_as_text():
    for t in ("цена {договорная}", "a { b", "a } b | c", "**жирно** [сайт](https://t.me/x)"):
        assert spin.spin(t) == t
        assert not spin.has_spin(t)
        assert spin.count(t) == 1


def test_longest_used_for_length_check():
    assert spin.longest("{a|bbbb|cc} {x|yy}") == "bbbb yy"


# ---------------------------------------------------------------- variants
def test_variants_rotate_and_neighbours_differ(engine, repo, content, clock, gw):
    ids = setup(engine, repo, content, 2)
    content.add_variant(None)
    content.set_variant(None, 1, "Второй текст")
    # first sends: neighbouring chats start from different variants
    first = [content.next_variant(cid) for cid in ids]
    assert sorted(first) == [0, 1]
    clock.t = planned(repo)[-1]
    run(engine.tick())
    sent = repo.runs(statuses=("sent",))[0]
    ch = repo.channel(sent.channel_id)
    assert ch.last_variant == sent.variant
    assert content.next_variant(ch.id) == 1 - sent.variant  # in turn


def test_empty_variant_is_skipped(repo, content):
    (cid,) = [repo.add_channel(-1001, "Чат", "group")]
    content.set_global_text("Основной")
    content.add_variant(None)
    content.set_variant(None, 1, "   ")
    assert all(content.next_variant(cid) == 0 for _ in range(3))


def test_random_order_setting(repo, content):
    cid = repo.add_channel(-1001, "Чат", "group")
    content.set_global_text("A")
    content.add_variant(None)
    content.set_variant(None, 1, "B")
    repo.set("variant_order", "random")
    got = {content.next_variant(cid, random.Random(i)) for i in range(30)}
    assert got == {0, 1}


def test_channel_own_text_copies_all_general_variants(repo, content):
    cid = repo.add_channel(-1001, "Чат", "group")
    repo.set("mode", "detailed")
    content.set_global_text("A")
    content.add_variant(None)
    content.set_variant(None, 1, "B")
    content.set_variant(cid, 1, "B свой")
    assert content.variants(cid) == (["A", "B свой"], True)
    assert content.variants(None) == (["A", "B"], False)
    content.apply_global_to_channel(cid)
    assert content.variants(cid) == (["A", "B"], False)
    assert repo.extra_variants("channel", cid) == []


def test_remove_variant_keeps_at_least_one(repo, content):
    content.set_global_text("A")
    content.add_variant(None)
    content.remove_variant(None, 0)
    assert content.variants(None)[0] == ["A"]  # the copy is left
    content.remove_variant(None, 0)
    assert content.variants(None)[0] == ["A"]


def test_sent_text_has_substitutions_resolved(engine, repo, content, clock, gw):
    setup(engine, repo, content, 1)
    content.set_global_text("{Продаю|Предлагаю} кафе")
    clock.t = planned(repo)[0]
    run(engine.tick())
    assert gw.sent[0].text in ("Продаю кафе", "Предлагаю кафе")


def test_test_message_uses_chosen_variant(engine, repo, content, gw):
    content.set_global_text("A")
    content.add_variant(None)
    content.set_variant(None, 1, "B")
    run(engine.send_test(None, 1))
    assert gw.sent[-1].peer_id == SAVED and gw.sent[-1].text == "B"


# ---------------------------------------------------------------- auto switch-off
def _fail_once(engine, repo, clock, gw, cid, exc):
    gw.failures[repo.channel(cid).tg_peer_id] = [exc]
    clock.t = max(clock.t, dt_parse(repo.active_runs(cid)[0].planned_at))
    repo.set("next_send_allowed", "")
    run(engine.tick())


def test_chat_switched_off_after_two_blocking_errors(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    events = []
    engine.listeners.append(events.append)
    _fail_once(engine, repo, clock, gw, cid, errors.WriteForbidden("CHAT_WRITE_FORBIDDEN"))
    assert repo.channel(cid).enabled and repo.channel(cid).fail_streak == 1
    assert repo.runs(cid, ("error",))[0].error_detail == "CHAT_WRITE_FORBIDDEN"
    _fail_once(engine, repo, clock, gw, cid, errors.WriteForbidden())
    ch = repo.channel(cid)
    assert not ch.enabled and ch.disabled_reason == "write_forbidden" and ch.disabled_at
    assert repo.active_runs(cid) == []
    assert "auto_disabled" in events
    engine.set_channel_enabled(cid, True)
    ch = repo.channel(cid)
    assert ch.enabled and ch.disabled_reason is None and ch.fail_streak == 0 and repo.active_runs(cid)


def test_success_or_other_errors_reset_streak(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    _fail_once(engine, repo, clock, gw, cid, errors.Banned())
    _fail_once(engine, repo, clock, gw, cid, RuntimeError("boom"))  # unknown error: not the chat's fault
    assert repo.channel(cid).enabled and repo.channel(cid).fail_streak == 0


def test_auto_disable_can_be_turned_off(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    repo.set("auto_disable", False)
    for _ in range(3):
        _fail_once(engine, repo, clock, gw, cid, errors.ChatNotFound())
    assert repo.channel(cid).enabled


# ---------------------------------------------------------------- blackout days
def test_blackout_moves_publications_to_other_days(engine, repo, content):
    setup(engine, repo, content, 2)  # Fri/Sat of the week
    fri = MON + timedelta(days=4)
    engine.set_blackout([{"from": fri.isoformat(), "to": fri.isoformat()}])
    assert all(t.date() != fri for t in planned(repo))


def test_whole_window_blocked_skips_the_cycle(engine, repo, content):
    setup(engine, repo, content, 1)
    engine.set_blackout([{"from": MON.isoformat(), "to": (MON + timedelta(days=6)).isoformat()}])
    assert planned(repo)[0].date() >= MON + timedelta(days=7)


def test_missed_publication_not_moved_into_blackout(engine, repo, content, clock):
    setup(engine, repo, content, 1)
    t = planned(repo)[0]
    repo.set("missed_policy", "asap")
    clock.t = t + timedelta(hours=1)
    repo.set("blackout", f'[{{"from": "{clock.t.date().isoformat()}"}}]')
    engine.handle_missed()
    r = repo.runs(statuses=("rescheduled", "skipped"))[0]
    assert r.status == "skipped" or dt_parse(r.planned_at).date() != clock.t.date()


# ---------------------------------------------------------------- daily summary
def test_summary_sent_once_at_midnight(engine, repo, content, clock, gw):
    (a, b) = setup(engine, repo, content, 2)
    gw.permanent[repo.channel(b).tg_peer_id] = errors.WriteForbidden()
    ts = planned(repo)
    repo.set("summary_last", dt_str(datetime.combine(ts[0].date(), datetime.min.time())))  # last one went out at 00:00
    clock.t = ts[-1]
    run(engine.tick())
    clock.t = dt_parse(repo.get("next_send_allowed"))
    run(engine.tick())
    assert not run(engine.maybe_send_summary())  # the day is not over yet
    clock.t = datetime.combine(ts[0].date() + timedelta(days=1), datetime.min.time()) + timedelta(minutes=5)
    assert run(engine.maybe_send_summary())
    text = gw.sent[-1].text
    assert gw.sent[-1].peer_id == SAVED and "Чат 0" in text and "Чат 1" in text
    assert ts[0].strftime("%d.%m") in text  # about the day that ended
    assert not run(engine.maybe_send_summary())  # once a day


def test_summary_time_from_settings(repo):
    repo.set("summary_time", "21:30")
    repo.set("summary_last", "2026-12-07T00:00:00")
    assert not summary.due(repo, datetime(2026, 12, 7, 21, 0))
    assert summary.due(repo, datetime(2026, 12, 7, 21, 31))


def test_summary_skipped_when_nothing_happened(engine, repo, content, clock, gw):
    setup(engine, repo, content, 1)
    clock.t = datetime(2026, 12, 7, 22, 0)
    assert not run(engine.maybe_send_summary())
    assert gw.sent == [] and repo.get("summary_last")


def test_summary_off(repo):
    repo.set("summary_daily", False)
    assert not summary.due(repo, datetime(2026, 12, 7, 23, 0))


# ---------------------------------------------------------------- views
def test_views_loaded_for_channels_only(engine, repo, content, clock, gw):
    ch_id = repo.add_channel(-1001000000001, "Канал", "channel")
    gr_id = repo.add_channel(-1001000000002, "Группа", "group")
    for cid in (ch_id, gr_id):
        rid = repo.add_run(cid, clock.t)
        repo.update_run(rid, status="sent", sent_at=clock.t, tg_message_ids=[1001])
    assert run(engine.refresh_views()) == 1
    assert repo.runs(ch_id)[0].views > 0 and repo.runs(gr_id)[0].views is None
    assert run(engine.refresh_views()) == 0  # not more often than every 30 min


def test_views_one_request_per_channel(engine, repo, content, clock, gw):
    ch_id = repo.add_channel(-1001000000001, "Канал", "channel")
    for i in range(5):
        rid = repo.add_run(ch_id, clock.t - timedelta(days=i))
        repo.update_run(rid, status="sent", sent_at=clock.t - timedelta(days=i), tg_message_ids=[1000 + i])
    assert run(engine.refresh_views()) == 5
    assert gw.views_requests == 1


# ---------------------------------------------------------------- old database gets the new columns
def test_migration_adds_columns(tmp_path):
    p = tmp_path / "old.db"
    con = sqlite3.connect(p)
    con.executescript("CREATE TABLE channel(id INTEGER PRIMARY KEY, tg_peer_id INTEGER NOT NULL UNIQUE,"
                      " title TEXT NOT NULL, kind TEXT NOT NULL);"
                      "CREATE TABLE run(id INTEGER PRIMARY KEY, channel_id INTEGER NOT NULL, planned_at TEXT NOT NULL,"
                      " status TEXT NOT NULL);")
    con.close()
    repo = Repo(str(p))
    cols = {r.name for r in repo.q("PRAGMA table_info(channel)")}
    assert {"last_variant", "fail_streak", "disabled_reason"} <= cols
    assert "views" in {r.name for r in repo.q("PRAGMA table_info(run)")}


def test_dt_helpers_roundtrip():
    d = datetime(2026, 12, 7, 9, 30)
    assert dt_parse(dt_str(d)) == d and date(2026, 12, 7) == d.date()


# ---------------------------------------------------------------- one-file backup
def test_backup_roundtrip(tmp_path, make_file):
    from rassylka import backup
    from rassylka.content import Content
    src_repo = Repo(":memory:")
    src = Content(src_repo, str(tmp_path / "a"))
    cid = src_repo.add_channel(-1001, "Чат", "group", 50)
    src_repo.set("mode", "detailed")
    src.set_global_text("Общий {А|Б}")
    src.add_variant(None)
    src.set_variant(cid, 1, "Свой второй")
    src.add_file(None, make_file("photo.jpg", 30))
    src_repo.set("gap_min", "5")
    src_repo.set("seen_error_id", "77")
    path = backup.export(src_repo, str(tmp_path / "copy"))
    assert path.endswith(".rassylka")

    dst_repo = Repo(":memory:")
    dst = Content(dst_repo, str(tmp_path / "b"))
    old = dst_repo.add_channel(-2002, "Лишний", "group")
    backup.restore(dst_repo, str(tmp_path / "b"), path)
    assert old and dst_repo.channel_by_peer(-2002) is None
    (ch,) = dst_repo.channels()
    assert ch.tg_peer_id == -1001 and ch.title == "Чат"
    assert dst.variants(None)[0] == ["Общий {А|Б}", "Общий {А|Б}"]
    assert dst.variants(ch.id) == (["Общий {А|Б}", "Свой второй"], True)
    (att,) = dst_repo.attachments("global", 0)
    assert os.path.getsize(att.file_path) == 30 and att.file_path.startswith(str(tmp_path / "b"))
    assert dst_repo.get("gap_min") == "5" and dst_repo.get("seen_error_id") == "0"


def test_backup_rejects_other_files(tmp_path):
    from rassylka import backup
    p = tmp_path / "x.rassylka"
    p.write_bytes(b"not a zip")
    import pytest
    with pytest.raises(backup.BadBackup):
        backup.restore(Repo(":memory:"), str(tmp_path / "f"), str(p))


def test_spin_group_at_cursor():
    from rassylka import spin
    t = "Мы {продаём|сдаём} {дом|{новую|старую} квартиру}"
    g = spin.group_at(t, t.index("сдаём"))
    assert g["options"] == ["продаём", "сдаём"] and t[g["start"]:g["end"]] == "{продаём|сдаём}"
    g = spin.group_at(t, t.index("старую"))
    assert g["options"] == ["новую", "старую"]
    g = spin.group_at(t, t.index("дом"))
    assert g["options"] == ["дом", "{новую|старую} квартиру"]
    assert spin.group_at(t, 1) is None
    assert spin.group_at("{просто скобки}", 3) is None
    assert spin.make(["а", "б"]) == "{а|б}"


# ---------------------------------------------------------------- pictures per text variant
def _names(post):
    return [f.name for f in post.attachments]


def test_variant_pictures_own_and_shared(tmp_path, make_file):
    from rassylka.content import Content
    repo = Repo(":memory:")
    c = Content(repo, str(tmp_path / "f"))
    c.set_global_text("один")
    c.add_file(None, make_file("a.jpg"), 0)
    v2 = c.add_variant(None)
    # a new variant uses the pictures of the previous one
    assert c.media_choice(None, v2) == 0 and _names(c.effective_post(None, v2)) == ["a.jpg"]
    v3 = c.add_variant(None)
    assert c.media_choice(None, v3) == 0  # «as in variant 1» is remembered
    c.set_media_source(None, v2, None)        # own pictures start from those it showed
    assert _names(c.effective_post(None, v2)) == ["a.jpg"]
    c.add_file(None, make_file("b.jpg"), v2)
    assert _names(c.effective_post(None, v2)) == ["a.jpg", "b.jpg"] and _names(c.effective_post(None, 0)) == ["a.jpg"]
    v4 = c.add_variant(None)
    assert c.media_choice(None, v4) == 0
    # no loops: 0 → 1 while 1 → 0 is refused
    c.set_media_source(None, v2, 0)
    c.set_media_source(None, 0, v2)
    assert c.media_choice(None, 0) is None


def test_removing_variant_keeps_pictures_of_others(tmp_path, make_file):
    from rassylka.content import Content
    repo = Repo(":memory:")
    c = Content(repo, str(tmp_path / "f"))
    c.set_global_text("один")
    c.add_variant(None)                       # 1 → as in 0
    c.set_media_source(None, 1, None)
    c.add_file(None, make_file("b.jpg"), 1)
    c.add_variant(None, 1)                    # 2 = copy of 1 → pictures as in 1
    assert c.media_choice(None, 2) == 1
    c.remove_variant(None, 1)                 # 2 becomes 1 and gets its own copy of b.jpg
    assert c.media_choice(None, 1) is None and _names(c.effective_post(None, 1)) == ["b.jpg"]


def test_sent_post_uses_pictures_of_its_variant(tmp_path, make_file):
    from rassylka.content import Content
    repo = Repo(":memory:")
    c = Content(repo, str(tmp_path / "f"))
    cid = repo.add_channel(-1, "Чат", "group")
    c.set_global_text("один")
    c.add_file(None, make_file("a.jpg"), 0)
    c.add_variant(None)
    c.set_media_source(None, 1, None)
    c.remove_file(None, c.attachments_for(None, 1)[0][0].id, 1)
    c.add_file(None, make_file("b.jpg"), 1)
    post, idx = c.post_for_send(cid, random.Random(1), 1)
    assert idx == 1 and _names(post) == ["b.jpg"]


# ---------------------------------------------------------------- schedule by picked dates
def test_dates_mode_publishes_only_on_picked_days():
    from rassylka.schedule import Schedule, candidate_days, cycle_index
    d0 = date(2026, 12, 14)
    s = Schedule(day_mode="dates", cycle_start=d0, dates=frozenset({d0 + timedelta(days=2), d0 + timedelta(days=5)}))
    days = [d for n in range(10) for d in candidate_days(s, n)]
    assert days == [d0 + timedelta(days=2), d0 + timedelta(days=5)]
    assert cycle_index(s, d0 + timedelta(days=5)) == 5


def test_dates_schedule_saved_and_planned(engine, repo, content):
    (cid,) = setup(engine, repo, content, 1)
    day = MON + timedelta(days=3)
    from rassylka.schedule import Schedule
    engine.set_schedule(None, Schedule(day_mode="dates", cycle_start=MON, dates=frozenset({day})))
    assert engine.global_schedule()[1].dates == frozenset({day})
    (r,) = repo.active_runs(cid)
    assert dt_parse(r.planned_at).date() == day


def test_backup_keeps_variant_pictures(tmp_path, make_file):
    from rassylka import backup
    from rassylka.content import Content
    r1 = Repo(":memory:")
    c1 = Content(r1, str(tmp_path / "a"))
    c1.set_global_text("один")
    c1.add_file(None, make_file("a.jpg"), 0)
    c1.add_variant(None)
    c1.add_variant(None)
    c1.set_media_source(None, 1, None)
    c1.remove_file(None, c1.attachments_for(None, 1)[0][0].id, 1)
    c1.add_file(None, make_file("b.jpg"), 1)
    path = backup.export(r1, str(tmp_path / "copy"))
    r2 = Repo(":memory:")
    c2 = Content(r2, str(tmp_path / "b"))
    backup.restore(r2, str(tmp_path / "b"), path)
    assert _names(c2.effective_post(None, 1)) == ["b.jpg"] and _names(c2.effective_post(None, 2)) == ["a.jpg"]


# ---------------------------------------------------------------- own or common schedule, chat by chat
def test_own_and_common_schedules_side_by_side(engine, repo, content):
    from datetime import time
    from rassylka.schedule import Schedule
    a, b, c = setup(engine, repo, content, 3)
    engine.set_own_schedule(a, True)
    own = Schedule(cycle_start=MON, day_mode="fixed", fixed_day_offset=2, time_from=time(10), time_to=time(10, 30))
    engine.set_schedule(a, own)
    runs = {r.channel_id: dt_parse(r.planned_at) for r in repo.active_runs()}
    assert runs[a].date() == date(2026, 12, 9) and time(10) <= runs[a].time() <= time(10, 30)
    assert all(runs[x].weekday() in (4, 5) for x in (b, c))  # the common schedule stays as it was
    # a change to the common schedule moves only the chats that follow it
    engine.set_schedule(b, Schedule(cycle_start=MON, day_mode="fixed", fixed_day_offset=3))
    runs = {r.channel_id: dt_parse(r.planned_at) for r in repo.active_runs()}
    assert runs[b].date() == runs[c].date() == date(2026, 12, 10) and runs[a].date() == date(2026, 12, 9)
    engine.set_own_schedule(a, False)
    assert not engine.has_own_schedule(repo.channel(a))
    assert dt_parse(repo.active_runs(a)[0].planned_at).date() == date(2026, 12, 10)


def test_new_chats_get_own_schedule(engine, repo, content):
    (a,) = setup(engine, repo, content, 1)
    engine.give_own_schedules([a])
    assert engine.has_own_schedule(repo.channel(a))
    assert engine.schedule_for(repo.channel(a)).weekdays == engine.global_schedule()[1].weekdays


def test_old_same_for_all_data_migrates_to_common(tmp_path):
    p = str(tmp_path / "d.db")
    r = Repo(p)
    cid = r.add_channel(-1001, "Чат", "group", 10)
    from rassylka.schedule import Schedule
    r.update_channel(cid, schedule_id=r.save_schedule(None, Schedule()))
    r.set("sched_per_chat", "")
    r.set("same_for_all", True)
    r.con.close()
    r = Repo(p)
    assert r.channel(cid).schedule_id is None and r.get("sched_per_chat") == "1"


def test_picked_day_with_own_time(engine, repo, content):
    from datetime import time
    from rassylka.schedule import Schedule
    (a,) = setup(engine, repo, content, 1)
    d1, d2 = date(2026, 12, 9), date(2026, 12, 10)
    s = Schedule(cycle_start=MON, day_mode="dates", dates=frozenset({d1, d2}), per_day_time=True,
                 date_times={d1: time(9, 15)}, time_from=time(14), time_to=time(15))
    engine.set_schedule(None, s)
    t = dt_parse(repo.active_runs(a)[0].planned_at)
    assert t == datetime(2026, 12, 9, 9, 15)
    s2 = engine.global_schedule()[1]
    assert s2.per_day_time and s2.date_times == {d1: time(9, 15)}


def test_active_hours_can_be_off(engine, repo):
    repo.set("active_on", False)
    a, b = engine.active_hours()
    assert a == b  # all day
    repo.set("active_on", True)
    assert engine.active_hours()[0] != engine.active_hours()[1]


def test_pause_below_three_minutes_is_allowed(engine, repo):
    repo.set("gap_min", 1)
    repo.set("gap_max", 2)
    assert engine.gap() == (1, 2)


def test_random_time_stays_inside_active_hours(engine, repo, content):
    from datetime import time
    (a,) = setup(engine, repo, content, 1, time_from=time(5), time_to=time(8))  # active hours 07:00–21:00
    for _ in range(5):
        engine.reroll(a)
        assert time(7) <= dt_parse(repo.active_runs(a)[0].planned_at).time() <= time(8)
    repo.set("active_on", False)
    engine.replan()
    assert engine.global_schedule()[1].active is None


def test_exact_time_kept_outside_active_hours(engine, repo, content):
    from datetime import time
    (a,) = setup(engine, repo, content, 1, time_mode="fixed", time_fixed=time(5, 30))
    assert dt_parse(repo.active_runs(a)[0].planned_at).time() == time(5, 30)


def test_own_day_time_queues_common_chats_without_warning(engine, repo, content):
    from datetime import time
    from rassylka.schedule import Schedule
    setup(engine, repo, content, 3)
    d = date(2026, 12, 9)
    engine.set_schedule(None, Schedule(cycle_start=MON, day_mode="dates", dates=frozenset({d}), per_day_time=True,
                                       date_times={d: time(11)}))
    ts = planned(repo)
    assert ts[0] == datetime(2026, 12, 9, 11, 0) and len(ts) == 3 and engine.plan_warning is None


def test_nearest_day_takes_earliest_weekday(engine, repo, content):
    from rassylka.schedule import Schedule
    (a,) = setup(engine, repo, content, 1)
    engine.set_schedule(None, Schedule(cycle_start=MON, weekdays=[4, 5, 6], nearest=True))
    for _ in range(4):
        engine.reroll(a)
        assert dt_parse(repo.active_runs(a)[0].planned_at).date() == date(2026, 12, 11)  # Friday, not Sat/Sun
    assert engine.global_schedule()[1].nearest


def test_reroll_time_keeps_day_and_day_keeps_time(engine, repo, content):
    (a,) = setup(engine, repo, content, 1)  # Fri/Sat, 14:00–16:00
    engine.set_own_schedule(a, True)
    t0 = dt_parse(repo.active_runs(a)[0].planned_at)
    for _ in range(4):
        engine.reroll(a, "time")
        t = dt_parse(repo.active_runs(a)[0].planned_at)
        assert t.date() == t0.date()
    engine.reroll(a, "day")
    t2 = dt_parse(repo.active_runs(a)[0].planned_at)
    assert t2.date() != t.date() and t2.time() == t.time()


def test_random_range_keeps_length_inside_active_hours(engine, repo, content):
    from datetime import time
    setup(engine, repo, content, 1)
    for _ in range(5):
        engine.random_range(None)
        s = engine.global_schedule()[1]
        assert time(7) <= s.time_from and s.time_to <= time(21)
        assert (s.time_to.hour * 60 + s.time_to.minute) - (s.time_from.hour * 60 + s.time_from.minute) == 120


# ---------------------------------------------------------------- text and pictures taken from other variants
def _chat_content(tmp_path):
    from rassylka.content import Content
    repo = Repo(":memory:")
    repo.set("mode", "detailed")
    c = Content(repo, str(tmp_path / "f"))
    cid = repo.add_channel(-1, "Чат", "group")
    c.set_global_text("A")
    c.add_variant(None, None)
    c.set_variant(None, 1, "B")
    c.add_variant(None, None)
    c.set_variant(None, 2, "C")
    return repo, c, cid


def test_variant_text_as_in_another_variant(tmp_path):
    repo, c, _ = _chat_content(tmp_path)
    assert c.variants(None)[0] == ["A", "B", "C"]   # «empty» new variants start empty
    c.set_text_source(None, 2, 0)
    assert c.variants(None)[0] == ["A", "B", "A"] and c.text_choice(None, 2) == 0
    c.set_variant(None, 0, "A2")
    assert c.variants(None)[0][2] == "A2"           # follows the source
    c.set_text_source(None, 0, 2)                    # no loops
    assert c.text_choice(None, 0) is None
    c.set_text_source(None, 2, None)                 # own again: keeps the text it showed
    c.set_variant(None, 0, "A3")
    assert c.variants(None)[0] == ["A3", "B", "A2"]


def test_chat_takes_only_some_general_variants(tmp_path, make_file):
    repo, c, cid = _chat_content(tmp_path)
    assert c.text_choice(cid, 1) == -2 and not c.has_own(cid)
    c.set_variant(cid, 1, "B свой")
    c.remove_variant(cid, 2)                         # only two variants in this chat
    assert c.variants(cid)[0] == ["A", "B свой"] and c.text_choice(cid, 0) == -1
    c.set_variant(None, 0, "A new")                  # the linked one follows the general text
    assert c.variants(cid)[0] == ["A new", "B свой"]
    v = c.add_variant(cid, general=2)                # a new chat variant = general variant 3
    assert v == 2 and c.variants(cid)[0][2] == "C" and c.text_choice(cid, 2) == -3
    # pictures: the general ones until the chat picks its own
    c.set_media_source(None, 2, None)
    c.add_file(None, make_file("g.jpg"), 2)
    assert _names(c.effective_post(cid, 2)) == ["g.jpg"] and c.media_choice(cid, 2) == -3
    c.set_media_source(cid, 0, -3)
    assert _names(c.effective_post(cid, 0)) == ["g.jpg"]
    # removing a general variant: chats keep its text and pictures as their own
    c.remove_variant(None, 2)
    assert c.variants(cid)[0][2] == "C" and c.text_choice(cid, 2) is None
    assert _names(c.effective_post(cid, 0)) == ["g.jpg"] and c.media_choice(cid, 0) is None
    assert c.has_own(cid)


def test_backup_keeps_text_links(tmp_path):
    from rassylka import backup
    from rassylka.content import Content
    repo, c, cid = _chat_content(tmp_path)
    c.set_text_source(None, 2, 0)
    c.set_variant(cid, 1, "свой")
    path = backup.export(repo, str(tmp_path / "copy"))
    r2 = Repo(":memory:")
    c2 = Content(r2, str(tmp_path / "b"))
    backup.restore(r2, str(tmp_path / "b"), path)
    cid2 = r2.channels()[0].id
    assert c2.text_choice(None, 2) == 0 and c2.text_choice(cid2, 0) == -1 and c2.variants(cid2)[0][1] == "свой"


def test_daily_backup_once_a_day_and_only_last_seven(repo, content, tmp_path, make_file):
    from datetime import date, timedelta

    from rassylka import backup
    from tests.conftest import add_channels
    folder = str(tmp_path / "backups")
    assert backup.auto_backup(repo, folder, date(2026, 12, 1)) is None  # nothing set up yet
    add_channels(repo, 2)
    content.set_global_text("Продам кафе")
    content.add_file(None, make_file("cafe.jpg"))
    first = backup.auto_backup(repo, folder, date(2026, 12, 1))
    assert first and backup.auto_backup(repo, folder, date(2026, 12, 1)) is None  # today's copy exists
    for i in range(1, 10):
        backup.auto_backup(repo, folder, date(2026, 12, 1) + timedelta(days=i))
    files = sorted(os.listdir(folder))
    assert len(files) == 7 and files[-1] == "rassylka-2026-12-10.rassylka" and not any(".part" in f for f in files)
    data, z = backup.load(os.path.join(folder, files[-1]))  # a copy that can be loaded back
    assert len(data["channels"]) == 2
    z.close()


def test_installer_version_matches_the_program():
    import pathlib
    import re

    from rassylka import __version__
    iss = (pathlib.Path(__file__).parent.parent / "installer" / "rassylka.iss").read_text(encoding="utf-8-sig")
    assert re.search(r'#define AppVersion "([^"]+)"', iss).group(1) == __version__


# ---------------------------------------------------------------- templates
def test_template_saves_text_and_files_and_goes_into_a_variant(tmp_path, make_file):
    from rassylka.content import Content
    repo = Repo(":memory:")
    c = Content(repo, str(tmp_path / "f"))
    repo.set("mode", "detailed")
    cid = repo.add_channel(-1001, "Чат", "group", 50)
    c.set_global_text("**Сдаётся** вилла у моря\nЗвоните")
    c.add_file(None, make_file("villa.jpg", 40))
    assert Content.default_template_name(c.variants(None)[0][0]) == "Сдаётся вилла у моря"
    tid = c.save_template("", None, 0)
    (t,) = repo.templates()
    assert t.name == "Сдаётся вилла у моря" and t.text.startswith("**Сдаётся**")
    (ta,) = repo.attachments("template", tid)
    # the general text changes, its picture is removed: the template keeps both (and the file stays on disk)
    c.set_global_text("Другое")
    c.remove_file(None, repo.attachments("global", 0)[0].id)
    assert os.path.isfile(ta.file_path)
    # into variant 2 of the chat: text and pictures replaced there, variant 1 untouched
    c.add_variant(cid, None)
    assert c.apply_template(tid, cid, 1)
    assert c.variants(cid)[0] == ["Другое", "**Сдаётся** вилла у моря\nЗвоните"]
    assert [a.name for a in c.attachments_for(cid, 1)[0]] == ["villa.jpg"] and c.attachments_for(cid, 0)[0] == []
    assert repo.template(tid).uses == 1 and repo.template(tid).used_at
    # same name → replaced, not doubled; rename refuses a taken name
    c.save_template("Сдаётся вилла у моря", None, 0)
    (t,) = repo.templates()
    assert t.text == "Другое" and repo.attachments("template", t.id) == []
    t2 = c.save_template("Второй", cid, 1)
    assert not c.rename_template(t2, "сдаётся вилла у моря") and c.rename_template(t2, "Вилла")
    # the chat still uses the file; deleting the template does not remove it
    c.delete_template(t2)
    assert [x.name for x in repo.templates()] == ["Сдаётся вилла у моря"] and os.path.isfile(ta.file_path)
    assert c.apply_template(9999, None, 0) is False


def test_template_into_general_variant_that_used_other_pictures(tmp_path, make_file):
    from rassylka.content import Content
    repo = Repo(":memory:")
    c = Content(repo, str(tmp_path / "f"))
    c.set_global_text("Первый")
    c.add_file(None, make_file("one.jpg", 10))
    c.add_variant(None)  # variant 2 shows the pictures of variant 1
    tid = c.save_template("Пустой без файлов", None, 0)
    for a in repo.attachments("template", tid):
        repo.remove_attachment(a.id)
    c.apply_template(tid, None, 1)
    assert c.attachments_for(None, 1)[0] == [] and [a.name for a in c.attachments_for(None, 0)[0]] == ["one.jpg"]
    assert c.variants(None)[0] == ["Первый", "Первый"]


def test_backup_carries_templates(tmp_path, make_file):
    from rassylka import backup
    from rassylka.content import Content
    a = Repo(":memory:")
    ca = Content(a, str(tmp_path / "a"))
    ca.set_global_text("Текст шаблона")
    ca.add_file(None, make_file("p.jpg", 25))
    ca.save_template("Мой шаблон", None, 0)
    path = backup.export(a, str(tmp_path / "copy"))
    b = Repo(":memory:")
    Content(b, str(tmp_path / "b")).save_template("Старый", None, 0)
    backup.restore(b, str(tmp_path / "b"), path)
    (t,) = b.templates()
    assert t.name == "Мой шаблон" and t.text == "Текст шаблона"
    (f,) = b.attachments("template", t.id)
    assert os.path.getsize(f.file_path) == 25


def test_upcoming_variants_follow_the_turn(tmp_path):
    from rassylka.content import Content
    repo = Repo(":memory:")
    c = Content(repo, str(tmp_path / "f"))
    a = repo.add_channel(-1, "A", "group")
    c.set_global_text("один")
    assert c.upcoming_variants(a, 3) is None  # one variant: nothing to say
    c.add_variant(None, None)
    c.set_variant(None, 1, "два")
    c.add_variant(None, None)  # empty: skipped
    repo.update_channel(a, last_variant=0)
    assert c.upcoming_variants(a, 3) == [1, 0, 1]
    repo.set("variant_order", "random")
    assert c.upcoming_variants(a, 3) is None


@pytest.mark.parametrize("name, lang", [("GUIDE.md", "en"), ("GUIDE.ru.md", "ru"), ("README.md", "en"), ("README.ru.md", "ru")])
def test_guides_match_the_app(name, lang):
    """Pictures and headings the guide links to exist, and so does every error message it explains."""
    import re
    from pathlib import Path
    from rassylka.strings import LANGS
    root = Path(__file__).resolve().parents[1]

    def anchors(text):
        heads = re.findall(r"^#+ (.+)$", text, flags=re.M)
        return {re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-") for h in heads}

    md = (root / name).read_text(encoding="utf-8")
    pics = re.findall(r'<img src="(media/[^"]+)"', md) + re.findall(r"\]\((media/[^)]+)\)", md)
    assert pics and [p for p in pics if not (root / p).is_file()] == []
    for page, anchor in re.findall(r"\]\(([\w.]*)#([^)]+)\)", md):
        assert anchor in anchors((root / (page or name)).read_text(encoding="utf-8")), anchor
    if name.startswith("GUIDE"):
        part = re.split(r"^## (?:Error messages|Сообщения об ошибках)$", md, flags=re.M)[1].split("\n**")[0]
        rows = re.findall(r"^\| ([^|]+) \|", part, flags=re.M)[1:]
        assert len(rows) > 10 and [r for r in rows if r not in LANGS[lang].values()] == []
