"""п.6.3 planning, п.8 queue, п.9 errors, п.10 missed — on the fake gateway."""
import asyncio
import json
import random
from datetime import datetime, time, timedelta

from rassylka import errors
from rassylka.db import dt_parse, ids_parse
from rassylka.engine import Engine
from rassylka.gateway.fake import FakeGateway
from rassylka.schedule import Schedule
from tests.conftest import add_channels

MON = datetime(2026, 12, 7).date()


def run(coro):
    return asyncio.run(coro)


def planned(repo):
    return sorted(dt_parse(r.planned_at) for r in repo.active_runs())


def setup(engine, repo, content, n=3, **sk):
    ids = add_channels(repo, n)
    content.set_global_text("Продам кафе")
    sid, _ = engine.global_schedule()
    s = Schedule(cycle_start=MON, **sk)
    engine.set_schedule(None, s)
    return ids


def test_plans_one_run_per_channel_with_gap(engine, repo, content):
    setup(engine, repo, content, 5)
    ts = planned(repo)
    assert len(ts) == 5
    assert all(timedelta(minutes=4) <= b - a <= timedelta(minutes=10) for a, b in zip(ts, ts[1:]))
    assert all(t.weekday() in (4, 5) and time(14) <= t.time() <= time(16) for t in ts)


def test_independent_schedules_respect_gap(engine, repo, content):
    ids = setup(engine, repo, content, 6)
    engine.set_same_for_all(False)
    narrow = Schedule(cycle_start=MON, day_mode="fixed", fixed_day_offset=4, time_from=time(14), time_to=time(14, 40))
    for cid in ids:
        engine.set_schedule(cid, narrow.copy())
    ts = planned(repo)
    assert len(ts) == 6
    assert all(b - a >= timedelta(minutes=3) for a, b in zip(ts, ts[1:]))
    assert all(t.date() == datetime(2026, 12, 11).date() for t in ts)


def test_window_full_warning(engine, repo, content):
    setup(engine, repo, content, 25, time_from=time(14), time_to=time(15))
    assert engine.plan_warning and engine.plan_warning["count"] == 25


def test_reroll_changes_time_but_stays_in_window(engine, repo, content):
    (cid,) = setup(engine, repo, content, 1)
    before = planned(repo)[0]
    seen = {before}
    for _ in range(5):
        engine.reroll(cid)
        t = planned(repo)[0]
        assert t.weekday() in (4, 5) and time(14) <= t.time() <= time(16)
        seen.add(t)
    assert len(seen) > 1
    assert len(repo.active_runs()) == 1


def test_schedule_change_replans(engine, repo, content):
    setup(engine, repo, content, 2)
    engine.set_schedule(None, Schedule(cycle_start=MON, day_mode="fixed", fixed_day_offset=2,
                                       time_mode="fixed", time_fixed=time(10)))
    ts = planned(repo)
    assert ts[0] == datetime(2026, 12, 9, 10, 0) and len(ts) == 2


def test_queue_sends_with_pause_and_plans_next_cycle(engine, repo, content, clock, gw):
    setup(engine, repo, content, 3)
    ts = planned(repo)
    clock.t = ts[-1] + timedelta(minutes=1)  # all three are due at once (e.g. after a hang)
    assert run(engine.tick()) is not None
    assert run(engine.tick()) is None  # pause between chats is enforced
    nxt = dt_parse(repo.get("next_send_allowed"))
    assert timedelta(minutes=4) <= nxt - clock.t <= timedelta(minutes=10)
    clock.t = nxt
    assert run(engine.tick()) is not None
    assert len(gw.sent) == 2
    sent = repo.runs(statuses=("sent",))
    assert len(sent) == 2
    # next cycle planned for sent channels
    nxt_runs = [dt_parse(r.planned_at) for r in repo.active_runs(sent[0].channel_id)]
    assert len(nxt_runs) == 1 and nxt_runs[0] > datetime(2026, 12, 13)


def test_bot_disabled_sends_nothing(engine, repo, content, clock):
    setup(engine, repo, content, 1)
    engine.set_bot_enabled(False)
    clock.t = planned(repo)[0] + timedelta(minutes=1)
    assert run(engine.tick()) is None


def _due(engine, repo, clock):
    clock.t = planned(repo)[0]
    return repo.active_runs()[0]


def test_flood_wait_waits_and_retries(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    r = _due(engine, repo, clock)
    gw.failures[repo.channel(cid).tg_peer_id] = [errors.FloodWait(seconds=600)]
    run(engine.tick())
    r2 = repo.run(r.id)
    assert r2.status == "rescheduled" and r2.note == "flood_wait" and r2.error_arg == 10
    assert dt_parse(r2.planned_at) == clock.t + timedelta(minutes=10)
    clock.t += timedelta(minutes=10)
    run(engine.tick())
    assert repo.run(r.id).status == "sent"


def test_slow_mode_moves_publication(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    r = _due(engine, repo, clock)
    gw.failures[repo.channel(cid).tg_peer_id] = [errors.SlowMode(seconds=1800)]
    run(engine.tick())
    r2 = repo.run(r.id)
    assert r2.status == "rescheduled" and r2.note == "slow_mode"
    assert dt_parse(r2.planned_at) >= clock.t + timedelta(minutes=30)


def test_fatal_errors_mark_channel_and_do_not_block_others(engine, repo, content, clock, gw):
    a, b = setup(engine, repo, content, 2)
    for cid, exc in ((a, errors.WriteForbidden()), (b, None)):
        if exc:
            gw.permanent[repo.channel(cid).tg_peer_id] = exc
    clock.t = planned(repo)[-1]
    run(engine.tick())
    clock.t = dt_parse(repo.get("next_send_allowed"))
    run(engine.tick())
    assert repo.channel(a).last_status == "error" and repo.channel(a).last_error == "write_forbidden"
    assert repo.channel(b).last_status == "ok"
    err = repo.runs(a, ("error",))
    assert len(err) == 1  # not retried
    assert repo.unseen_errors() == 1
    repo.mark_errors_seen()
    assert repo.unseen_errors() == 0


def test_banned_and_not_found(engine, repo, content, clock, gw):
    for exc, code in ((errors.Banned(), "banned"), (errors.ChatNotFound(), "chat_not_found")):
        repo.ex("DELETE FROM run")
        repo.ex("DELETE FROM channel")
        repo.set("next_send_allowed", "")
        (cid,) = setup(engine, repo, content, 1)
        gw.permanent[repo.channel(cid).tg_peer_id] = exc
        _due(engine, repo, clock)
        run(engine.tick())
        assert repo.runs(cid, ("error",))[0].error == code
        gw.permanent.clear()


def test_network_retry_then_give_up(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    peer = repo.channel(cid).tg_peer_id
    r = _due(engine, repo, clock)
    gw.permanent[peer] = errors.NetworkError()
    run(engine.tick())
    r2 = repo.run(r.id)
    assert r2.status == "rescheduled" and dt_parse(r2.planned_at) == clock.t + timedelta(minutes=5)
    for _ in range(400):
        clock.t = dt_parse(repo.run(r.id).planned_at)
        run(engine.tick())
        if repo.run(r.id).status == "error":
            break
    assert repo.run(r.id).error == "network"
    assert clock.t.time() <= time(21)


def test_delete_previous_announcement(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    repo.set("mode", "detailed")
    repo.update_channel(cid, delete_previous=1)
    peer = repo.channel(cid).tg_peer_id
    _due(engine, repo, clock)
    run(engine.tick())
    first_ids = ids_parse(repo.runs(cid, ("sent",))[0].tg_message_ids)
    clock.t = planned(repo)[0]
    run(engine.tick())
    assert gw.deleted == [(peer, first_ids)]
    # deletion failure → note, but publication still goes out
    gw.delete_fail.add(peer)
    clock.t = planned(repo)[0]
    run(engine.tick())
    last = repo.runs(cid, ("sent",), order="id")[-1]
    assert last.note == "delete_failed"
    # simple mode: toggle ignored
    repo.set("mode", "simple")
    gw.deleted.clear()
    gw.delete_fail.clear()
    clock.t = planned(repo)[0]
    run(engine.tick())
    assert gw.deleted == []


def test_too_long_text_is_error_not_sent(engine, repo, content, clock, gw, make_file):
    (cid,) = setup(engine, repo, content, 1)
    content.add_file(None, make_file("a.jpg"))
    content.set_global_text("я" * 2000)
    _due(engine, repo, clock)
    run(engine.tick())
    assert repo.runs(cid, ("error",))[0].error == "too_long"
    assert gw.sent == []


# ---- п.10 missed publications
def _miss(engine, repo, content, clock, policy, n=2):
    repo.set("missed_policy", policy)
    setup(engine, repo, content, n)
    last = planned(repo)[-1]
    clock.t = last + timedelta(hours=1)  # app was off
    engine.handle_missed()


def test_missed_skip(engine, repo, content, clock):
    _miss(engine, repo, content, clock, "skip")
    assert len(repo.runs(statuses=("skipped",))) == 2
    assert all(dt_parse(r.planned_at) > clock.t for r in repo.active_runs())


def test_missed_asap_in_queue_with_pause(engine, repo, content, clock):
    _miss(engine, repo, content, clock, "asap", 3)
    resch = repo.runs(statuses=("rescheduled",))
    ts = sorted(dt_parse(r.planned_at) for r in resch)
    assert len(ts) == 3 and ts[0] >= clock.t - timedelta(minutes=1)
    assert all(b - a >= timedelta(minutes=3) for a, b in zip(ts, ts[1:]))


def test_missed_asap_at_night_waits_for_active_hours(engine, repo, content, clock):
    repo.set("missed_policy", "asap")
    setup(engine, repo, content, 1)
    clock.t = datetime(2026, 12, 11, 23, 30)
    repo.ex("UPDATE run SET planned_at='2026-12-11T15:00:00'")
    engine.handle_missed()
    r = repo.runs(statuses=("rescheduled",))[0]
    assert dt_parse(r.planned_at) == datetime(2026, 12, 12, 7, 0)
    assert r.original_planned_at == "2026-12-11T15:00:00"


def test_missed_nearest_respects_distance_and_gap(engine, repo, content, clock):
    _miss(engine, repo, content, clock, "nearest", 3)
    ts = sorted(dt_parse(r.planned_at) for r in repo.runs(statuses=("rescheduled",)))
    assert len(ts) == 3
    assert all(time(7) <= t.time() <= time(21) for t in ts)
    assert all(b - a >= timedelta(minutes=3) for a, b in zip(ts, ts[1:]))


def test_missed_too_close_to_next_cycle_is_skipped(engine, repo, content, clock):
    repo.set("missed_policy", "nearest")
    setup(engine, repo, content, 1, period_days=2, day_mode="fixed", time_mode="fixed", time_fixed=time(10))
    # run on Mon 10:00 missed; next cycle Wed 10:00. App starts Tue 20:00 → nearest slot Tue 20:00 < 24h before Wed
    repo.ex("UPDATE run SET planned_at='2026-12-07T10:00:00'")
    clock.t = datetime(2026, 12, 8, 20, 0)
    engine.handle_missed()
    r = repo.runs(statuses=("skipped",))
    assert len(r) == 1 and r[0].note == "missed_too_close"
    assert planned(repo)[0] == datetime(2026, 12, 9, 10, 0)


def test_missed_never_sent_as_batch(engine, repo, content, clock, gw):
    _miss(engine, repo, content, clock, "asap", 4)
    clock.t += timedelta(hours=3)
    sent = 0
    for _ in range(10):
        if run(engine.tick()):
            sent += 1
    assert sent == 1


def test_send_test_to_saved_messages(engine, repo, content, gw):
    (cid,) = setup(engine, repo, content, 1)
    run(engine.send_test(cid))
    assert gw.sent[-1].peer_id == "me" and gw.sent[-1].text == "Продам кафе"


def test_missing_attachment_is_reported_by_name(engine, repo, content, clock, gw, make_file):
    (cid,) = setup(engine, repo, content, 1)
    content.add_file(None, make_file("фото.jpg"))
    att = repo.attachments("global", 0)[0]
    import os
    os.remove(att.file_path)  # the copy in the app folder is gone (deleted by hand, disk cleaned…)
    _due(engine, repo, clock)
    run(engine.tick())
    r = repo.runs(cid, ("error",))[0]
    assert r.error == "file_missing" and "фото.jpg" in r.error_detail
    assert gw.sent == []
    assert repo.channel(cid).fail_streak == 0  # not the chat's fault: never switches the chat off
    assert repo.active_runs(cid)  # the next cycle is planned


def test_media_rejected_by_telegram_is_its_own_error(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    gw.failures[repo.channel(cid).tg_peer_id] = [errors.MediaInvalid("PHOTO_INVALID_DIMENSIONS")]
    _due(engine, repo, clock)
    run(engine.tick())
    r = repo.runs(cid, ("error",))[0]
    assert r.error == "media_invalid" and repo.channel(cid).fail_streak == 0


# ---- the account itself is refused (not one chat): stop everything
def test_spam_limit_stops_the_whole_mailing(engine, repo, content, clock, gw):
    a, b = setup(engine, repo, content, 2)
    gw.permanent[repo.channel(a).tg_peer_id] = errors.SpamLimited("PEER_FLOOD")
    gw.permanent[repo.channel(b).tg_peer_id] = errors.SpamLimited("PEER_FLOOD")
    clock.t = planned(repo)[-1]
    run(engine.tick())
    assert not engine.enabled  # switched off: every next attempt would make the limit worse
    errs = repo.runs(statuses=("error",))
    assert len(errs) == 1 and errs[0].error == "spam_limited"
    assert repo.channel(errs[0].channel_id).fail_streak == 0  # not the chat's fault
    alert = engine.account_alert()
    assert alert["code"] == "spam_limited" and "PEER_FLOOD" in alert["detail"]
    clock.t += timedelta(hours=1)
    assert run(engine.tick()) is None  # nothing else goes out
    assert gw.sent == []


def test_lost_login_halts_without_losing_the_publication(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    r = _due(engine, repo, clock)
    gw.failures[repo.channel(cid).tg_peer_id] = [errors.AuthLost("AUTH_KEY_UNREGISTERED")]
    events = []
    engine.listeners.append(events.append)
    run(engine.tick())
    assert engine.halted == "auth_lost" and "account" in events
    assert repo.run(r.id).status == "planned"  # still waits for its turn
    assert engine.enabled  # the user's switch is left as it was
    assert run(engine.tick()) is None
    engine.halted = None  # a new login (run_forever starts again and clears it)
    run(engine.tick())
    assert repo.run(r.id).status == "sent"


# ---- a post of several messages that fails in the middle
def _two_step_post(content, make_file, text="Продам кафе"):
    content.add_file(None, make_file("a.jpg"))
    content.add_file(None, make_file("b.jpg"))
    content.repo.set_global_caption_mode(False)  # album first, then the text as a reply
    content.set_global_text(text)


def test_partial_send_is_finished_not_repeated(engine, repo, content, clock, gw, make_file):
    (cid,) = setup(engine, repo, content, 1)
    _two_step_post(content, make_file, "{Продам|Отдам} кафе")
    peer = repo.channel(cid).tg_peer_id
    r = _due(engine, repo, clock)
    gw.failures[peer] = [None, errors.FloodWait(seconds=120)]  # the album goes out, the text hits FloodWait
    run(engine.tick())
    r1 = repo.run(r.id)
    assert r1.status == "rescheduled" and r1.partial
    assert [x.kind for x in gw.sent] == ["album"]
    import json
    saved_text = json.loads(r1.partial)["text"]
    clock.t += timedelta(minutes=11)  # after the FloodWait and the usual pause that the album started
    run(engine.tick())
    assert [x.kind for x in gw.sent] == ["album", "text"]  # the album is not sent a second time
    album, text = gw.sent
    assert text.reply_to == album.ids[0] and text.text == saved_text  # the same wording as the first attempt
    done = repo.run(r.id)
    assert done.status == "sent" and ids_parse(done.tg_message_ids) == album.ids + text.ids and not done.partial


def test_partial_send_then_refused_keeps_the_sent_part(engine, repo, content, clock, gw, make_file):
    (cid,) = setup(engine, repo, content, 1)
    _two_step_post(content, make_file)
    peer = repo.channel(cid).tg_peer_id
    r = _due(engine, repo, clock)
    gw.failures[peer] = [None, errors.WriteForbidden("CHAT_SEND_PLAIN_FORBIDDEN")]
    run(engine.tick())
    r1 = repo.run(r.id)
    assert r1.status == "error" and r1.note == "partial"
    assert ids_parse(r1.tg_message_ids) == gw.sent[0].ids and r1.link


def test_old_announcement_deleted_only_after_the_new_one_is_out(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    repo.update_channel(cid, delete_previous=1)
    peer = repo.channel(cid).tg_peer_id
    _due(engine, repo, clock)
    run(engine.tick())
    first = ids_parse(repo.runs(cid, ("sent",))[0].tg_message_ids)
    clock.t = planned(repo)[0]
    gw.failures[peer] = [errors.WriteForbidden()]
    run(engine.tick())
    assert gw.deleted == []  # the new one failed: the old one stays in the chat
    clock.t = planned(repo)[0]
    run(engine.tick())
    assert gw.deleted == [(peer, first)]
    order = [x.kind for x in gw.sent]
    assert order == ["text", "text"]


def test_send_cut_off_by_quitting_is_not_repeated(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    r = _due(engine, repo, clock)
    gw.send_delay = 5

    async def quit_in_the_middle():
        t = asyncio.ensure_future(engine.tick())
        await asyncio.sleep(0.05)
        t.cancel()  # the app quits while Telegram is answering
        try:
            await t
        except asyncio.CancelledError:
            pass
    run(quit_in_the_middle())
    gw.send_delay = 0
    assert repo.run(r.id).attempt_at  # left over: nobody knows whether the post went out
    assert engine.handle_interrupted() == 1  # the next start
    r2 = repo.run(r.id)
    assert r2.status == "error" and r2.error == "interrupted" and not r2.attempt_at
    assert repo.active_runs(cid)  # the next cycle is planned instead of a possible duplicate now
    assert repo.channel(cid).fail_streak == 0


def test_normal_outcomes_clear_the_attempt_mark(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    r = _due(engine, repo, clock)
    gw.failures[repo.channel(cid).tg_peer_id] = [errors.FloodWait(seconds=60)]
    run(engine.tick())
    assert not repo.run(r.id).attempt_at
    clock.t += timedelta(minutes=2)
    run(engine.tick())
    assert repo.run(r.id).status == "sent" and not repo.run(r.id).attempt_at
    assert engine.handle_interrupted() == 0


def _send_all_due(engine, repo, clock, limit=10):
    sent = 0
    for _ in range(limit):
        nxt = dt_parse(repo.get("next_send_allowed") or None)
        due = planned(repo)[0]
        clock.t = max(due, nxt or due)
        if run(engine.tick()) is None:
            break
        sent += 1
    return sent


def test_daily_limit_is_off_by_default(engine, repo, content, clock, gw):
    setup(engine, repo, content, 3)
    assert engine.daily_limit() == 0
    assert _send_all_due(engine, repo, clock, 3) == 3


def test_daily_limit_moves_the_rest_to_the_next_day(engine, repo, content, clock, gw):
    setup(engine, repo, content, 3)
    repo.set("daily_limit_on", True)
    repo.set("daily_limit", 2)
    assert _send_all_due(engine, repo, clock) == 2  # the third one is held
    day = dt_parse(repo.runs(statuses=("sent",))[0].sent_at).date()
    moved = [r for r in repo.active_runs() if r.note == "daily_limit"]
    assert len(moved) == 1 and moved[0].status == "rescheduled" and moved[0].original_planned_at
    t = dt_parse(moved[0].planned_at)
    assert t.date() == day + timedelta(days=1) and time(7) <= t.time() <= time(21)  # inside active hours
    clock.t = t
    assert run(engine.tick()) == moved[0].id
    assert len(gw.sent) == 3 and engine.sent_on(t.date()) == 1


def test_daily_limit_skips_when_the_chat_posts_daily(engine, repo, content, clock, gw):
    setup(engine, repo, content, 2, period_days=1)
    repo.set("daily_limit_on", True)
    repo.set("daily_limit", 1)
    assert _send_all_due(engine, repo, clock) == 1
    skipped = repo.runs(statuses=("skipped",))
    assert len(skipped) == 1 and skipped[0].note == "limit_skip"  # tomorrow's own post goes instead
    assert len(repo.active_runs(skipped[0].channel_id)) == 1


def test_publish_now_counts_for_its_cycle(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    r = repo.active_runs()[0]
    planned_t = dt_parse(r.planned_at)  # Fri/Sat of this week
    assert engine.send_now(r.id)
    assert run(engine.tick()) == r.id  # Monday 09:00: goes at once
    done = repo.run(r.id)
    assert done.status == "sent" and done.note == "send_now" and dt_parse(done.original_planned_at) == planned_t
    nxt = repo.active_runs(cid)
    assert len(nxt) == 1 and dt_parse(nxt[0].planned_at) > planned_t + timedelta(days=3)  # next week, not twice now


def test_publish_now_respects_the_pause_and_refuses_finished(engine, repo, content, clock, gw):
    a, b = setup(engine, repo, content, 2)
    ra, rb = repo.active_runs(a)[0], repo.active_runs(b)[0]
    engine.send_now(ra.id)
    engine.send_now(rb.id)
    assert run(engine.tick()) is not None and run(engine.tick()) is None  # the second waits for the pause
    assert not engine.send_now(repo.runs(statuses=("sent",))[0].id)


def test_publish_now_with_posting_off_waits(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    engine.set_bot_enabled(False)
    assert engine.send_now(repo.active_runs(cid)[0].id)
    assert run(engine.tick()) is None and gw.sent == []


def test_new_chat_does_not_follow_a_post_moved_by_hand_off_the_schedule(repo, content, clock):
    """A post moved by hand to another day must not drag the chats added later onto that day."""
    content.set_global_text("x")
    eng = Engine(repo, content, FakeGateway(), now=clock, rng=random.Random(3))
    a = repo.add_channel(-1001, "A", "group", 1)
    eng.ensure_planned()
    s = eng.global_schedule()[1]
    moved = clock().replace(hour=23, minute=30)                      # tonight: not a schedule day, not active hours
    assert moved.weekday() not in s.weekdays
    repo.update_run(repo.active_runs(a)[0].id, planned_at=moved.isoformat(timespec="seconds"))
    b = repo.add_channel(-1002, "B", "group", 1)
    eng.ensure_planned()
    t = dt_parse(repo.active_runs(b)[0].planned_at)
    assert t.weekday() in s.weekdays, t
    assert 7 <= t.hour < 21, t


def test_a_queue_that_runs_past_midnight_does_not_post_on_a_blocked_day(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    r = repo.active_runs(cid)[0]
    day = dt_parse(r.planned_at).date()
    after = day + timedelta(days=1)
    engine.set_blackout([{"from": after.isoformat(), "to": after.isoformat()}])
    r = repo.active_runs(cid)[0]
    # the queue was slow (long uploads, FloodWait): the post of the evening is still waiting after midnight
    repo.update_run(r.id, planned_at=datetime.combine(day, time(23, 50)))
    clock.t = datetime.combine(after, time(0, 5))
    assert run(engine.tick()) is None and not gw.sent
    moved = repo.run(r.id)
    assert moved.status == "skipped" or dt_parse(moved.planned_at).date() > after


def _evening(engine, repo, content, clock, planned: time, now: datetime):
    """One chat whose post stood at `planned` on its day; the clock is moved to `now` (relative to that day)."""
    (cid,) = setup(engine, repo, content, 1)
    r = repo.active_runs(cid)[0]
    day = dt_parse(r.planned_at).date()
    repo.update_run(r.id, planned_at=datetime.combine(day, planned))
    clock.t = datetime.combine(day, now.time()) + timedelta(days=(now.date() - MON).days)
    return r.id, day


def test_a_queue_that_runs_late_goes_on(engine, repo, content, clock, gw):
    """Decided by the owner: active hours shape the times the app picks; a post that is late is not moved."""
    rid, _ = _evening(engine, repo, content, clock, time(20, 50), datetime.combine(MON, time(23, 0)))
    assert run(engine.tick()) == rid


def test_a_night_time_set_by_hand_and_publish_now_go_at_night(engine, repo, content, clock, gw):
    rid, _ = _evening(engine, repo, content, clock, time(23, 0), datetime.combine(MON, time(23, 1)))
    assert run(engine.tick()) == rid
    nxt = repo.active_runs()[0]
    repo.set("next_send_allowed", "")
    assert engine.send_now(nxt.id) and run(engine.tick()) == nxt.id


def test_a_retry_does_not_slip_into_a_blocked_day(engine, repo, content, clock, gw):
    """After FloodWait the post's own time *is* the retry's time: it looked as if somebody had put it there."""
    rid, day = _evening(engine, repo, content, clock, time(20, 50),
                        datetime.combine(MON + timedelta(days=1), time(0, 40)))
    repo.update_run(rid, planned_at=clock.t - timedelta(minutes=1), status="rescheduled", note="flood_wait",
                    original_planned_at=datetime.combine(day, time(20, 50)))
    today = clock.t.date().isoformat()
    repo.set("blackout", json.dumps([{"from": today, "to": today}]))
    assert run(engine.tick()) is None and not gw.sent
    # the same time chosen by hand after the FloodWait is the user's decision
    repo.update_run(rid, note="flood_wait")
    clock.t += timedelta(minutes=5)
    assert engine.move_run(rid, clock.t + timedelta(minutes=10)) == ""
    clock.t += timedelta(minutes=11)
    assert run(engine.tick()) == rid


def test_new_chats_queue_does_not_go_on_through_the_night(engine, repo, content, clock, gw):
    """Posting on Tue and Sat: chats added later continue Tuesday's queue. It went on past the active hours and
    through the night, because everything up to Saturday counted as «inside the window»."""
    setup(engine, repo, content, 3, weekdays=[1, 5])
    tue = MON + timedelta(days=1)
    for i, r in enumerate(repo.active_runs()):
        repo.update_run(r.id, planned_at=datetime.combine(tue, time(15, 30 + i * 10)))
    for i in range(80):
        repo.add_channel(-100900000 - i, f"new {i}", "group")
    engine.ensure_planned()
    late = [r.planned_at for r in repo.active_runs() if not time(7) <= dt_parse(r.planned_at).time() <= time(21)]
    assert len(repo.active_runs()) == 83 and not late


def test_the_text_that_went_out_is_kept(engine, repo, content, clock, gw):
    (cid,) = setup(engine, repo, content, 1)
    content.set_global_text("{Продаю|Предлагаю} **кафе**")
    clock.t = dt_parse(repo.active_runs()[0].planned_at) + timedelta(seconds=30)
    rid = run(engine.tick())
    kept = repo.run(rid).sent_text
    assert kept in ("Продаю **кафе**", "Предлагаю **кафе**")
    content.set_global_text("совсем другое")
    assert repo.run(rid).sent_text == kept


def test_publish_now_stays_publish_now_through_a_retry(engine, repo, content, clock, gw):
    """Pressed at night, the connection blinked: the retry forgot it was the user's order and waited for morning."""
    (cid,) = setup(engine, repo, content, 1)
    rid = repo.active_runs(cid)[0].id
    clock.t = datetime.combine(MON, time(23, 0))
    assert engine.send_now(rid)
    repo.update_run(rid, note="network_retry", status="rescheduled", planned_at=clock.t + timedelta(minutes=5))
    clock.t += timedelta(minutes=6)
    assert run(engine.tick()) == rid
    assert repo.run(rid).status == "sent" and repo.run(rid).note == "send_now"


def test_the_app_never_picks_a_night_time_but_keeps_the_users(engine, repo, content, clock, gw):
    ids = setup(engine, repo, content, 25, time_mode="random_range", time_from=time(18), time_to=time(23, 30))
    day = lambda: [dt_parse(r.planned_at).time() for r in repo.active_runs()]
    assert len(ids) == 25 and all(time(7) <= t <= time(21) for t in day())
    moves, _ = engine.plan_spread()
    engine.apply_moves(moves)
    for r in repo.active_runs():
        engine.reroll_run(r.id)
    assert all(time(7) <= t <= time(21) for t in day())
    # typed by hand: it stays through new planning and a restart, and goes out at that time
    r = repo.active_runs()[0]
    assert engine.set_run_time(r.id, time(23, 40)) == ""
    engine.ensure_planned()
    engine.handle_missed()
    when = dt_parse(repo.run(r.id).planned_at)
    assert when.time() == time(23, 40)
    repo.ex("DELETE FROM run WHERE id<>?", r.id)
    clock.t = when + timedelta(seconds=20)
    assert run(engine.tick()) == r.id and repo.run(r.id).status == "sent"


def test_a_night_post_gets_its_retries(engine, repo, content, clock, gw):
    """«Нет связи» at 23:40 gave up at once: the day was counted as over at the end of the active hours."""
    (cid,) = setup(engine, repo, content, 1)
    r = repo.active_runs(cid)[0]
    when = datetime.combine(dt_parse(r.planned_at).date(), time(23, 40))
    assert engine.move_run(r.id, when) == ""
    gw.failures[repo.channel(cid).tg_peer_id] = [errors.NetworkError("offline")]
    clock.t = when + timedelta(seconds=20)
    run(engine.tick())
    assert repo.run(r.id).status == "rescheduled"
    clock.t += timedelta(minutes=6)
    assert run(engine.tick()) == r.id and repo.run(r.id).status == "sent"
