"""Moving planned publications by hand and «Раскидать автоматически» (draft → «Применить» → «Вернуть»)."""
from datetime import time, timedelta

from rassylka.db import dt_parse
from tests.test_engine import setup


def runs_by_chat(repo):
    return {r.channel_id: dt_parse(r.planned_at) for r in repo.active_runs()}


def test_move_run_changes_time_and_refuses_past(engine, repo, content, clock):
    setup(engine, repo, content, 3)
    r = repo.active_runs()[0]
    new = clock.t + timedelta(days=3, hours=2)
    assert engine.move_run(r.id, new) == ""
    assert dt_parse(repo.run(r.id).planned_at) == new
    assert engine.move_run(r.id, clock.t - timedelta(minutes=5)) == "past"
    assert engine.move_run(99999, new) == "gone"


def test_shift_and_exact_time(engine, repo, content):
    setup(engine, repo, content, 2)
    r = repo.active_runs()[0]
    t0 = dt_parse(r.planned_at)
    assert engine.shift_run(r.id, 5) == ""
    assert dt_parse(repo.run(r.id).planned_at) == t0 + timedelta(minutes=5)
    assert engine.shift_run(r.id, -5) == ""
    assert engine.set_run_time(r.id, time(15, 7)) == ""
    got = dt_parse(repo.run(r.id).planned_at)
    assert got.date() == t0.date() and got.time() == time(15, 7)


def test_run_in_flight_cannot_be_moved(engine, repo, content, clock):
    setup(engine, repo, content, 2)
    r = repo.active_runs()[0]
    repo.update_run(r.id, attempt_at=clock.t)
    assert engine.move_run(r.id, clock.t + timedelta(days=2)) == "gone"
    assert engine.swap_runs(r.id, repo.active_runs()[1].id) == "gone"


def test_step_day_lands_on_schedule_days(engine, repo, content):
    setup(engine, repo, content, 2)  # default weekdays Fri, Sat of every week
    r = repo.active_runs()[0]
    cur = dt_parse(r.planned_at)
    assert cur.weekday() in (4, 5)
    assert engine.step_run_day(r.id, 1) == ""
    nxt = dt_parse(repo.run(r.id).planned_at)
    assert nxt.time() == cur.time() and nxt.weekday() in (4, 5) and nxt.date() > cur.date()
    assert engine.step_run_day(r.id, -1) == ""
    assert dt_parse(repo.run(r.id).planned_at) == cur
    # earlier than the first possible day: there is no such day any more
    assert engine.step_run_day(r.id, -1) == "none"


def test_swap(engine, repo, content):
    setup(engine, repo, content, 2)
    a, b = repo.active_runs()
    ta, tb = a.planned_at, b.planned_at
    assert engine.swap_runs(a.id, b.id) == ""
    assert repo.run(a.id).planned_at == tb and repo.run(b.id).planned_at == ta


def test_skip_run_makes_a_skipped_line_and_plans_the_next(engine, repo, content):
    setup(engine, repo, content, 2)
    r = repo.active_runs()[0]
    assert engine.skip_run(r.id) == ""
    done = repo.run(r.id)
    assert done.status == "skipped" and done.note == "manual"
    engine.ensure_planned()
    assert len([x for x in repo.active_runs() if x.channel_id == r.channel_id]) == 1


def test_spread_draft_changes_nothing_until_applied_and_can_be_reverted(engine, repo, content):
    setup(engine, repo, content, 6)
    before = runs_by_chat(repo)
    moves, err = engine.plan_spread()
    assert err == "" and moves
    assert runs_by_chat(repo) == before  # a draft only
    ids = {rid for rid, _ in moves}
    # the layout covers several days of the schedule and keeps the pause between chats
    all_t = sorted([t for rid, t in moves] + [dt_parse(r.planned_at) for r in repo.active_runs() if r.id not in ids])
    assert len({t.date() for t in all_t}) > 1
    lo, _ = engine.gap()
    assert all((b - a) >= timedelta(minutes=lo) for a, b in zip(all_t, all_t[1:]))
    assert engine.can_revert_moves() is False
    assert engine.apply_moves(moves) == len(moves)
    assert runs_by_chat(repo) != before and engine.can_revert_moves()
    assert engine.revert_moves() == len(moves)
    assert runs_by_chat(repo) == before and not engine.can_revert_moves()


def test_spread_with_nothing_planned(engine, repo, content):
    assert engine.plan_spread() == ([], "nothing")


def test_spread_without_days_says_so(engine, repo, content):
    setup(engine, repo, content, 3, day_mode="dates", dates=frozenset())
    moves, err = engine.plan_spread()
    assert moves == [] and err in ("no_days", "nothing")


def test_dice_of_one_publication_keeps_day_and_others(engine, repo, content):
    setup(engine, repo, content, 3)
    before = runs_by_chat(repo)
    r = repo.active_runs()[0]
    assert engine.can_reroll_run(r)
    assert engine.reroll_run(r.id) == ""
    after = runs_by_chat(repo)
    moved = [c for c in before if before[c] != after[c]]
    assert moved == [r.channel_id]
    assert after[r.channel_id].date() == before[r.channel_id].date()
    gap = timedelta(minutes=engine.gap()[0])
    assert all(abs(after[r.channel_id] - t) >= gap for c, t in after.items() if c != r.channel_id)
    assert engine.reroll_run(99999) == "gone"
