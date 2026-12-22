"""Schedule maths (п.6, 6.3, 6.4, 10). Pure functions, minute resolution, naive local time."""
from __future__ import annotations

import random
from bisect import bisect_left, insort
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

MIN = timedelta(minutes=1)


@dataclass
class Schedule:
    period_days: int = 7
    cycle_start: date = field(default_factory=date.today)
    day_mode: str = "weekdays"  # fixed | random_last_k | weekdays | dates (days picked in the calendar)
    fixed_day_offset: int = 0
    last_k_days: int = 2
    weekdays: list = field(default_factory=lambda: [4, 5])  # 0 = Monday
    time_mode: str = "random_range"  # fixed | random_range
    time_fixed: time = time(10, 0)
    time_from: time = time(14, 0)
    time_to: time = time(16, 0)
    dates: frozenset = frozenset()  # day_mode «dates»: the picked days; every cycle is one day then
    per_day_time: bool = False  # «dates»: a picked day may have its own exact time (date_times)
    date_times: dict = field(default_factory=dict)  # date → time, used when per_day_time is on
    nearest: bool = False  # the earliest fitting day of the period instead of a random one
    skip_dates: frozenset = frozenset()  # «запретные дни»: no publications on these dates (not stored with the schedule)
    active: tuple | None = None  # (from, to) active hours: a random time is drawn only inside them (not stored)

    def copy(self) -> "Schedule":
        return Schedule(**{**self.__dict__, "weekdays": list(self.weekdays), "dates": frozenset(self.dates),
                           "date_times": dict(self.date_times)})

    @property
    def random_time(self) -> bool:
        return self.time_mode == "random_range" and self.time_from != self.time_to

    def can_reroll(self) -> bool:
        return self.random_time or (not self.nearest and len(candidate_days(self, 0)) > 1)


def default_schedule(today: date) -> Schedule:
    return Schedule(cycle_start=today - timedelta(days=today.weekday()))


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def ceil_minute(t: datetime) -> datetime:
    t2 = t.replace(second=0, microsecond=0)
    return t2 if t2 == t else t2 + MIN


def _period(s: Schedule) -> int:
    return 1 if s.day_mode == "dates" else max(1, s.period_days)


def cycle_index(s: Schedule, d: date) -> int:
    return (d - s.cycle_start).days // _period(s)


def cycle_first_day(s: Schedule, n: int) -> date:
    return s.cycle_start + timedelta(days=n * _period(s))


def candidate_days(s: Schedule, n: int) -> list[date]:
    p = _period(s)
    start = cycle_first_day(s, n)
    days = [start + timedelta(days=i) for i in range(p)]
    if s.day_mode == "dates":
        out = [start] if start in s.dates else []
    elif s.day_mode == "fixed":
        out = [days[min(max(0, s.fixed_day_offset), p - 1)]]
    elif s.day_mode == "random_last_k":
        k = min(max(1, s.last_k_days), p)
        out = days[p - k:]
    elif s.day_mode == "weekdays":
        out = [d for d in days if d.weekday() in set(s.weekdays)] or days
    else:
        out = days
    # blocked days drop out; if every day of the window is blocked, this cycle has no publication
    return [d for d in out if d not in s.skip_dates] if s.skip_dates else out


def time_range(s: Schedule) -> tuple[int, int]:
    if s.time_mode == "fixed":
        m = _minutes(s.time_fixed)
        return m, m
    a, b = _minutes(s.time_from), _minutes(s.time_to)
    return (a, b) if a <= b else (b, a)


def day_time(s: Schedule, d: date) -> time | None:
    """Own exact time of a picked day, if the schedule sets time day by day."""
    if s.day_mode == "dates" and s.per_day_time:
        return s.date_times.get(d)
    return None


def window_intervals(s: Schedule, n: int, not_before: datetime | None = None) -> list[tuple[datetime, datetime]]:
    """Inclusive [start, end] minute intervals where cycle n may publish."""
    out = []
    nb = ceil_minute(not_before) if not_before else None
    for d in candidate_days(s, n):
        own = day_time(s, d)
        a, b = (_minutes(own), _minutes(own)) if own else time_range(s)
        if not own and s.time_mode == "random_range" and s.active:
            # the app draws the time itself → only inside active hours; an exact time typed by hand is kept
            f, to = _minutes(s.active[0]), _minutes(s.active[1])
            if f < to and max(a, f) <= min(b, to):
                a, b = max(a, f), min(b, to)
        base = datetime.combine(d, time())
        st, en = base + timedelta(minutes=a), base + timedelta(minutes=b)
        if nb and st < nb:
            st = nb
        if st <= en:
            out.append((st, en))
    return out


def window_start(s: Schedule, n: int) -> datetime | None:
    iv = window_intervals(s, n)
    return iv[0][0] if iv else None


def window_end(s: Schedule, n: int) -> datetime | None:
    iv = window_intervals(s, n)
    return iv[-1][1] if iv else None


class Busy:
    """Taken moments, kept sorted: «is anything closer than the pause to t» is a binary search instead of a pass
    over every publication (with hundreds of chats the plan used to take seconds, the missed posts after a sleep
    half a minute)."""
    __slots__ = ("ts",)

    def __init__(self, times=()):
        self.ts = sorted(times)

    def add(self, t: datetime) -> "Busy":
        insort(self.ts, t)
        return self

    def __iter__(self):
        return iter(self.ts)

    def __len__(self):
        return len(self.ts)

    def blocker(self, t: datetime, g: timedelta) -> datetime | None:
        """The latest taken moment closer than g to t (None: t is free)."""
        j = bisect_left(self.ts, t + g) - 1
        return self.ts[j] if j >= 0 and self.ts[j] > t - g else None


def _busy(busy) -> Busy:
    return busy if isinstance(busy, Busy) else Busy(busy)


def is_free(t: datetime, busy, gap_min: float) -> bool:
    g = timedelta(minutes=gap_min)
    if isinstance(busy, Busy):
        return busy.blocker(t, g) is None
    return all(abs(t - b) >= g for b in busy)


def _random_in(rng: random.Random, iv: tuple[datetime, datetime]) -> datetime:
    span = int((iv[1] - iv[0]).total_seconds() // 60)
    return iv[0] + timedelta(minutes=rng.randint(0, span))


def _all_minutes(intervals):
    for st, en in intervals:
        t = st
        while t <= en:
            yield t
            t += MIN


def pick_time(s: Schedule, n: int, rng: random.Random, busy: list[datetime], gap_min: float,
              not_before: datetime | None = None, tries: int = 50) -> tuple[datetime | None, bool]:
    """One channel, one cycle. Returns (time, fits). time is None if cycle n has no slots after not_before."""
    ivs = window_intervals(s, n, not_before)
    if not ivs:
        return None, True
    if s.nearest:
        ivs = ivs[:1]
    busy = _busy(busy)
    draw = None
    for _ in range(tries):
        draw = _random_in(rng, rng.choice(ivs))
        if is_free(draw, busy, gap_min):
            return draw, True
    # nearest free minute inside the window
    best = None
    for t in _all_minutes(ivs):
        if is_free(t, busy, gap_min) and (best is None or abs(t - draw) < abs(best - draw)):
            best = t
    if best is not None:
        return best, True
    # window is full: the first free minute after it — inside active hours and not on a blocked day (not at night,
    # with hundreds of chats on one window); the user gets a warning
    a = s.active
    t = find_free(ivs[-1][1] + MIN, busy, gap_min, a[0] if a else None, a[1] if a else None,
                  skip_dates=s.skip_dates)
    return (t or ivs[-1][1]), False


def keep_inside(s: Schedule, times: list[datetime], busy: list[datetime], gap_min: float,
                after: datetime | None = None) -> list[datetime]:
    """A queue that runs out of its window (more chats than fit) goes on at the next allowed moment: inside
    active hours and not on a blocked day, keeping the pause. Times up to `after` (the window's end) stay as they
    are — an exact time typed by hand is kept even outside active hours."""
    a = s.active
    taken = Busy(busy)
    out: list[datetime] = []
    for t in times:
        if after is not None and t <= after and t.date() not in s.skip_dates:
            out.append(t)
            taken.add(t)
            continue
        if out and t < out[-1] + timedelta(minutes=gap_min):
            t = out[-1] + timedelta(minutes=gap_min)
        if t.date() in s.skip_dates or (a is not None and not is_active(t, a[0], a[1])):
            t = find_free(t, taken, gap_min, a[0] if a else None, a[1] if a else None,
                          skip_dates=s.skip_dates) or t
        out.append(t)
        taken.add(t)
    return out


def plan_group(s: Schedule, n: int, rng: random.Random, count: int, gap_min: int, gap_max: int,
               busy: list[datetime], not_before: datetime | None = None,
               tries: int = 50) -> tuple[list[datetime] | None, bool]:
    """«Одинаково для всех»: one base time, then each next = previous + random pause."""
    ivs = window_intervals(s, n, not_before)
    if not ivs or count <= 0:
        return (None if not ivs else []), True
    if s.nearest:
        ivs = ivs[:1]
    times: list[datetime] = []
    fits = True
    busy = _busy(busy)
    for _ in range(tries):
        pauses = [rng.randint(gap_min, gap_max) for _ in range(count - 1)]
        total = timedelta(minutes=sum(pauses))
        st, en = rng.choice(ivs)
        latest = en - total
        if latest >= st:
            base = _random_in(rng, (st, latest))
            fits = True
        else:
            base = st
            fits = not s.random_time or st == en  # exact time: a queue after it is expected
        times = [base]
        for p in pauses:
            times.append(times[-1] + timedelta(minutes=p))
        times = keep_inside(s, times, busy, gap_min, after=en)
        if all(is_free(t, busy, gap_min) for t in times):
            return times, fits
    return times, fits


def group_fits(s: Schedule, count: int, gap_min: int) -> bool:
    if not s.random_time or count <= 1:
        return True
    a, b = time_range(s)
    return (count - 1) * gap_min <= b - a


# ---- active hours (п.6.4)
def is_active(t: datetime, a_from: time, a_to: time) -> bool:
    m, f, to = _minutes(t.time()), _minutes(a_from), _minutes(a_to)
    if f == to:
        return True
    if f < to:
        return f <= m <= to
    return m >= f or m <= to


def next_active(t: datetime, a_from: time, a_to: time) -> datetime:
    t = ceil_minute(t)
    if is_active(t, a_from, a_to):
        return t
    cand = datetime.combine(t.date(), a_from)
    return cand if cand >= t else cand + timedelta(days=1)


def outside_active(s: Schedule, a_from: time, a_to: time) -> bool:
    a, b = time_range(s)
    f, to = _minutes(a_from), _minutes(a_to)
    if f == to:
        return False
    if f < to:
        return a < f or b > to
    return not (a >= f or b <= to)


def find_free(start: datetime, busy: list[datetime], gap_min: float, a_from: time | None = None,
              a_to: time | None = None, same_channel: list[datetime] | None = None, min_dist_h: float = 0,
              horizon_days: int = 14, skip_dates=frozenset()) -> datetime | None:
    """Nearest moment ≥ start within active hours, gap_min from any run and min_dist_h from same-channel runs."""
    t = ceil_minute(start)
    end = t + timedelta(days=horizon_days)
    g = timedelta(minutes=gap_min)
    dist = timedelta(hours=min_dist_h)
    taken = _busy(busy)
    same = Busy(same_channel or [])
    while t <= end:
        if t.date() in skip_dates:
            t = datetime.combine(t.date() + timedelta(days=1), time())
            continue
        if a_from is not None and not is_active(t, a_from, a_to):
            t = next_active(t, a_from, a_to)
            continue
        # every minute before «that publication + the pause» is taken too: jump over them at once
        b = taken.blocker(t, g)
        if b is None and dist:
            b2 = same.blocker(t, dist)
            if b2 is not None:
                t = max(t + MIN, ceil_minute(b2 + dist))
                continue
        if b is None:
            return t
        t = max(t + MIN, ceil_minute(b + g))
    return None
