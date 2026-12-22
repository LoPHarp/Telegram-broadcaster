"""п.6 — windows, randomness (fixed seed), collisions, active hours."""
import random
from datetime import date, datetime, time, timedelta

from rassylka.schedule import (Schedule, candidate_days, cycle_index, find_free, group_fits, is_active, next_active,
                               outside_active, pick_time, plan_group, window_intervals)

MON = date(2026, 12, 7)


def sched(**kw):
    return Schedule(cycle_start=MON, **kw)


def test_cycles_and_candidate_days():
    s = sched(period_days=7, day_mode="weekdays", weekdays=[4, 5])
    assert cycle_index(s, MON) == 0 and cycle_index(s, MON + timedelta(days=7)) == 1
    assert cycle_index(s, MON - timedelta(days=1)) == -1
    assert [d.weekday() for d in candidate_days(s, 0)] == [4, 5]
    assert candidate_days(sched(period_days=10, day_mode="random_last_k", last_k_days=2), 1) == \
        [MON + timedelta(days=18), MON + timedelta(days=19)]
    assert candidate_days(sched(period_days=3, day_mode="fixed", fixed_day_offset=4), 0) == [MON + timedelta(days=2)]


def test_random_time_in_window_reproducible_with_seed():
    s = sched(day_mode="weekdays", weekdays=[4, 5], time_from=time(14), time_to=time(16))
    picks = [pick_time(s, 0, random.Random(7), [], 3)[0] for _ in range(3)]
    assert picks[0] == picks[1] == picks[2]
    for seed in range(200):
        t, ok = pick_time(s, 0, random.Random(seed), [], 3)
        assert ok and t.weekday() in (4, 5) and time(14) <= t.time() <= time(16)


def test_not_before_cuts_the_past():
    s = sched(day_mode="weekdays", weekdays=[4, 5], time_from=time(14), time_to=time(16))
    nb = datetime(2026, 12, 12, 15, 30)  # Saturday 15:30
    ivs = window_intervals(s, 0, nb)
    assert ivs == [(nb, datetime(2026, 12, 12, 16, 0))]
    assert window_intervals(s, 0, datetime(2026, 12, 12, 16, 1)) == []


def test_fixed_day_and_time():
    s = sched(day_mode="fixed", fixed_day_offset=4, time_mode="fixed", time_fixed=time(10))
    t, ok = pick_time(s, 0, random.Random(1), [], 3)
    assert t == datetime(2026, 12, 11, 10, 0) and ok
    assert not s.can_reroll()
    assert sched().can_reroll()


def test_collision_rerolls_to_free_time():
    s = sched(day_mode="fixed", time_from=time(14), time_to=time(14, 30))
    busy = []
    rng = random.Random(3)
    for _ in range(6):
        t, ok = pick_time(s, 0, rng, busy, 5)
        assert ok
        busy.append(t)
    busy.sort()
    assert all((b - a) >= timedelta(minutes=5) for a, b in zip(busy, busy[1:]))


def test_window_too_narrow_reports_not_fitting():
    s = sched(day_mode="fixed", time_from=time(14), time_to=time(14, 10))
    busy = []
    rng = random.Random(3)
    results = []
    for _ in range(5):
        t, ok = pick_time(s, 0, rng, busy, 5)
        busy.append(t)
        results.append(ok)
    assert results[0] is True and results[-1] is False  # 11 minutes hold at most 3 posts with 5-min gap
    assert all(abs(a - b) >= timedelta(minutes=5) for i, a in enumerate(busy) for b in busy[i + 1:])


def test_group_same_for_all_sequential_with_gap():
    s = sched(day_mode="weekdays", weekdays=[4, 5], time_from=time(14), time_to=time(16))
    times, ok = plan_group(s, 0, random.Random(5), 6, 3, 7, [])
    assert ok and len(times) == 6
    assert len({t.date() for t in times}) == 1
    assert all(timedelta(minutes=3) <= b - a <= timedelta(minutes=7) for a, b in zip(times, times[1:]))
    assert times[0].time() >= time(14) and times[-1].time() <= time(16)


def test_group_too_many_for_window():
    s = sched(day_mode="weekdays", weekdays=[4, 5], time_from=time(14), time_to=time(15))
    times, ok = plan_group(s, 0, random.Random(5), 25, 3, 7, [])
    assert not ok and len(times) == 25
    assert not group_fits(s, 25, 3) and group_fits(s, 20, 3)


def test_active_hours():
    a, b = time(7), time(21)
    assert is_active(datetime(2026, 1, 1, 7, 0), a, b) and not is_active(datetime(2026, 1, 1, 22, 0), a, b)
    assert next_active(datetime(2026, 1, 1, 23, 0), a, b) == datetime(2026, 1, 2, 7, 0)
    assert next_active(datetime(2026, 1, 1, 3, 0), a, b) == datetime(2026, 1, 1, 7, 0)
    # overnight active range
    assert is_active(datetime(2026, 1, 1, 23, 0), time(22), time(2))
    assert outside_active(sched(time_from=time(6), time_to=time(9)), a, b)
    assert not outside_active(sched(time_from=time(14), time_to=time(16)), a, b)


def test_find_free_respects_everything():
    start = datetime(2026, 12, 7, 20, 58)
    busy = [datetime(2026, 12, 8, 7, 0)]
    same = [datetime(2026, 12, 8, 8, 0)]
    t = find_free(start, busy, 3, time(7), time(21), same, 2)
    # 20:58-21:00 is free of busy and >2h from same-channel run → first minute
    assert t == datetime(2026, 12, 7, 20, 58)
    t = find_free(datetime(2026, 12, 7, 21, 5), busy, 3, time(7), time(21), same, 2)
    assert t == datetime(2026, 12, 8, 10, 0)


def test_a_long_queue_steps_over_a_blocked_day_inside_the_cycle():
    """Tue and Sat posting, Thursday blocked: a queue of many chats that starts on Tuesday night ran on into
    Thursday, because everything before the cycle's end was left as it was."""
    from datetime import date, datetime, time, timedelta
    from rassylka.schedule import Schedule, keep_inside
    thu = date(2026, 12, 10)
    s = Schedule(cycle_start=date(2026, 12, 7), weekdays=[1, 5], skip_dates=frozenset({thu}))
    times = [datetime.combine(thu, time(0, 2)) - timedelta(minutes=10), datetime.combine(thu, time(0, 2))]
    out = keep_inside(s, times, [], 5, after=datetime(2026, 12, 12, 16, 0))
    assert out[0] == times[0] and out[1].date() == thu + timedelta(days=1)
