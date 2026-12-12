"""Hundreds of chats: a full window never spills into the night or onto a blocked day, planning and the missed
posts after a sleep stay quick, and days of simulated life (drops, FloodWait, crashes, the user clicking around)
keep every invariant (tests/sim.py; bigger runs: tools/stress.py)."""
import random
import time as _time
from datetime import datetime, time, timedelta

import pytest

from rassylka.content import Content
from rassylka.db import Repo, dt_parse
from rassylka.engine import Engine
from rassylka.gateway.fake import FakeGateway
from rassylka.schedule import Schedule, is_active
from tests.sim import Clock, Params, simulate

MON = datetime(2026, 12, 7).date()


def _engine(n, tmp_path, own=0.0):
    repo = Repo(":memory:")
    content = Content(repo, str(tmp_path / "files"))
    clock = Clock(datetime(2026, 12, 7, 6, 0))
    e = Engine(repo, content, FakeGateway(authorized=True), now=clock, rng=random.Random(7))
    content.set_global_text("Продам кафе")
    e.set_schedule(None, Schedule(cycle_start=MON, weekdays=[1], time_from=time(14), time_to=time(16)))
    for i in range(n):
        repo.add_channel(-100 - i, f"Чат {i}", "group", 10)
    e.give_own_schedules([c.id for c in repo.channels()][: int(n * own)])
    return e, repo, clock


@pytest.mark.parametrize("own", [0.0, 1.0, 0.5])
def test_full_window_goes_on_next_morning_not_at_night(tmp_path, own):
    e, repo, _ = _engine(300, tmp_path, own)
    e.set_blackout([{"from": "2026-12-09", "to": "2026-12-09"}])  # the day after the window is blocked
    e.ensure_planned()
    times = sorted(dt_parse(r.planned_at) for r in repo.active_runs())
    assert len(times) == 300 and e.plan_warning
    a_from, a_to = e.active_hours()
    assert all(is_active(t, a_from, a_to) for t in times), [t for t in times if not is_active(t, a_from, a_to)][:3]
    assert not any(t.date() == datetime(2026, 12, 9).date() for t in times)
    assert all(b - a >= timedelta(minutes=4) for a, b in zip(times, times[1:]))


def test_exact_time_typed_by_hand_is_kept_outside_active_hours(tmp_path):
    e, repo, _ = _engine(3, tmp_path)
    e.set_schedule(None, Schedule(cycle_start=MON, weekdays=[1], time_mode="fixed", time_fixed=time(22, 30)))
    times = sorted(dt_parse(r.planned_at) for r in repo.active_runs())
    assert times[0].time() == time(22, 30)  # the user's own time
    assert all(t.time() >= time(7) for t in times[1:])  # the queue after it waits for the morning
    assert times[1].date() == times[0].date() + timedelta(days=1)


def test_planning_and_missed_posts_stay_quick_with_500_chats(tmp_path):
    e, repo, clock = _engine(500, tmp_path, own=0.5)
    t0 = _time.perf_counter()
    e.ensure_planned()
    plan_s = _time.perf_counter() - t0
    clock.t = datetime(2026, 12, 10, 9, 0)  # the computer slept through Tuesday
    t0 = _time.perf_counter()
    e.handle_missed()
    missed_s = _time.perf_counter() - t0
    assert plan_s < 3 and missed_s < 5, (plan_s, missed_s)  # were 0.7 s and 33 s before the binary search
    assert len(repo.active_runs()) + len(repo.runs(statuses=("skipped",))) >= 500


@pytest.mark.parametrize("seed,extra", [
    (11, {}),
    (12, {"missed_policy": "skip", "daily_limit": 40}),
    (13, {"missed_policy": "asap", "crash": 0.05, "ui": 0.15}),
])
def test_days_of_simulated_life_keep_every_invariant(tmp_path, seed, extra):
    rep = simulate(Params(chats=80, days=10, seed=seed, **extra), str(tmp_path))
    assert rep.sends > 50
    assert not rep.violations, rep.text()
    assert not rep.log_errors, rep.text()
