"""Moving planned publications by hand and «Раскидать автоматически».

A publication can get another time (typed or ± minutes), another day of its schedule, or trade places with another
one. «Раскидать автоматически» only *proposes* a layout (a draft: nothing changes), «Применить» writes it and keeps
the old times so that «Вернуть» can put everything back. The mixin works on the Engine's repo, schedules and clock.
"""
from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta

from .db import dt_parse, dt_str
from .schedule import Busy, candidate_days, cycle_index, plan_group, window_intervals

SPREAD_DAYS = 4  # a draft lays the nearest publications over this many days of the schedule
MIN_AHEAD = timedelta(minutes=1)  # a publication cannot be moved into the past
LAST_MOVES = "last_moves"  # setting: [[run_id, old planned_at], ...] of the last applied layout


class Rearrange:
    # ------------------------------------------------------------------ one publication
    def run_editable(self, r) -> bool:
        """Waiting for its time, and not being sent right now."""
        return r is not None and r.status in ("planned", "rescheduled") and r.attempt_at is None and r.partial is None

    def move_run(self, run_id, when: datetime) -> str:
        """Another moment for a waiting publication. "" = done, otherwise why not: gone | past."""
        r = self.repo.run(run_id)
        if not self.run_editable(r):
            return "gone"
        when = when.replace(second=0, microsecond=0)
        if when < self.now() + MIN_AHEAD:
            return "past"
        # a time chosen by hand is no longer «the retry after a FloodWait»
        note = None if r.note in ("send_now", "flood_wait", "slow_mode", "network_retry") else r.note
        self.repo.update_run(run_id, planned_at=when, note=note, by_hand=None)
        self.notify("runs")
        return ""

    def shift_run(self, run_id, minutes: int) -> str:
        """«−5 мин» / «+5 мин»."""
        r = self.repo.run(run_id)
        if not self.run_editable(r):
            return "gone"
        return self.move_run(run_id, dt_parse(r.planned_at) + timedelta(minutes=minutes))

    def set_run_time(self, run_id, t: time) -> str:
        """The same day, an exact time typed by hand."""
        r = self.repo.run(run_id)
        if not self.run_editable(r):
            return "gone"
        return self.move_run(run_id, datetime.combine(dt_parse(r.planned_at).date(), t))

    def _dice_range(self, r):
        """(first, last) minute the dice may pick for this publication on its own day, or None."""
        ch = self.repo.channel(r.channel_id) if r else None
        if not ch or not self.run_editable(r):
            return None
        s = self.schedule_for(ch)
        day = dt_parse(r.planned_at).date()
        if s.time_mode != "random_range" or day in s.date_times:
            return None
        lo, hi = datetime.combine(day, s.time_from), datetime.combine(day, s.time_to)
        if self.repo.get_bool("active_on"):
            a, z = self.active_hours()
            if a < z:
                lo, hi = max(lo, datetime.combine(day, a)), min(hi, datetime.combine(day, z))
        soon = self.now().replace(second=0, microsecond=0) + timedelta(minutes=2)
        lo = max(lo, soon)
        return (lo, hi) if lo <= hi else None

    def can_reroll_run(self, r) -> bool:
        return self._dice_range(r) is not None

    def reroll_run(self, run_id) -> str:
        """A new random time the same day, keeping the pause to the other chats.
        "" = done, otherwise: gone | fixed (the schedule has an exact time) | full (no other free minute)."""
        r = self.repo.run(run_id)
        if not self.run_editable(r):
            return "gone"
        rng_ = self._dice_range(r)
        if not rng_:
            return "fixed"
        lo, hi = rng_
        gap = timedelta(minutes=self.gap()[0])
        others = [dt_parse(x.planned_at) for x in self.repo.active_runs() if x.id != r.id]
        cur = dt_parse(r.planned_at)
        free = []
        t = lo
        while t <= hi:
            if t != cur and all(abs(t - o) >= gap for o in others):
                free.append(t)
            t += timedelta(minutes=1)
        if not free:
            return "full"
        return self.move_run(run_id, self.rng.choice(free))

    def schedule_day_ok(self, ch, d: date) -> bool:
        s = self.schedule_for(ch)
        return d in candidate_days(s, max(0, cycle_index(s, d))) if d >= s.cycle_start else False

    def schedule_days(self, ch, since: date, count: int, step: int = 1) -> list[date]:
        """The next `count` days (step=1) or previous days (step=-1) of the chat's schedule from `since`
        (not including it), never earlier than today."""
        out, today = [], self.now().date()
        d = since
        for _ in range(400):
            d += timedelta(days=step)
            if d < today:
                break
            if self.schedule_day_ok(ch, d):
                out.append(d)
                if len(out) >= count:
                    break
        return out

    def step_run_day(self, run_id, direction: int) -> str:
        """‹ / ›: the same time of day on the previous / next day of the schedule.
        "" = done, otherwise: gone | none (no such day) ."""
        r = self.repo.run(run_id)
        if not self.run_editable(r):
            return "gone"
        ch = self.repo.channel(r.channel_id)
        cur = dt_parse(r.planned_at)
        step = 1 if direction >= 0 else -1
        d = cur.date()
        for _ in range(60):
            days = self.schedule_days(ch, d, 1, step)
            if not days:
                return "none"
            d = days[0]
            if self.move_run(run_id, datetime.combine(d, cur.time())) == "":
                return ""
        return "none"

    def swap_runs(self, a, b) -> str:
        """Two waiting publications trade their moments."""
        ra, rb = self.repo.run(a), self.repo.run(b)
        if a == b or not (self.run_editable(ra) and self.run_editable(rb)):
            return "gone"
        self.repo.update_run(a, planned_at=dt_parse(rb.planned_at))
        self.repo.update_run(b, planned_at=dt_parse(ra.planned_at))
        self.notify("runs")
        return ""

    def skip_run(self, run_id) -> str:
        """«Пропустить»: this time nothing goes to the chat (the journal keeps a «пропущено» line)."""
        r = self.repo.run(run_id)
        if not self.run_editable(r):
            return "gone"
        self._skip(r, "manual", dt_parse(r.original_planned_at or r.planned_at))
        self.notify("runs")
        return ""

    # ------------------------------------------------------------------ «Раскидать автоматически»
    def plan_spread(self, days: int = SPREAD_DAYS) -> tuple[list[tuple[int, datetime]], str]:
        """A draft (nothing is written): the nearest waiting publications laid evenly over the next days of their
        schedule, inside its time window, with the pause between chats. Returns (moves, error) — moves only holds
        publications that change; error: "" | nothing | no_days."""
        runs = [r for r in self.repo.active_runs() if self.run_editable(r) and self.repo.channel(r.channel_id)
                and self.repo.channel(r.channel_id).enabled]
        if not runs:
            return [], "nothing"
        lo, hi = self.gap()
        now = self.now()
        not_before = now + timedelta(minutes=2)
        moving = {r.id for r in runs}
        taken = Busy([dt_parse(r.planned_at) for r in self.repo.active_runs() if r.id not in moving])
        since = dt_str(now - timedelta(days=1))
        for r in self.repo.q("SELECT sent_at FROM run WHERE status='sent' AND sent_at>=?", since):
            taken.add(dt_parse(r.sent_at))
        groups: dict = {}
        for r in runs:
            ch = self.repo.channel(r.channel_id)
            groups.setdefault(None if not self.has_own_schedule(ch) else ch.id, []).append(r)
        moves: list[tuple[int, datetime]] = []
        any_days = False
        for key, items in sorted(groups.items(), key=lambda kv: -1 if kv[0] is None else kv[0]):
            ch0 = self.repo.channel(items[0].channel_id)
            s = self.schedule_for(ch0)
            slots = []
            d = now.date()
            for _ in range(120):
                if len(slots) >= days:
                    break
                n = max(0, cycle_index(s, d))
                if d in candidate_days(s, n) and any(a.date() == d for a, _ in window_intervals(s, n, not_before)):
                    slots.append(d)
                d += timedelta(days=1)
            if not slots:
                continue
            any_days = True
            items.sort(key=lambda r: dt_parse(r.planned_at))
            per = [[] for _ in slots]
            for i, r in enumerate(items):
                per[i % len(slots)].append(r)
            for day, lst in zip(slots, per):
                if not lst:
                    continue
                one = s.copy()
                one.day_mode, one.dates, one.nearest = "dates", frozenset({day}), False
                n = max(0, cycle_index(one, day))
                times, _ = plan_group(one, n, self.rng, len(lst), lo, hi, taken, not_before)
                for r, t in zip(lst, times or []):
                    taken.add(t)
                    if t != dt_parse(r.planned_at):
                        moves.append((r.id, t))
        return moves, ("" if any_days else "no_days")

    def apply_moves(self, moves) -> int:
        """«Применить»: writes the layout and remembers the old times for «Вернуть»."""
        old, n = [], 0
        for rid, when in moves:
            r = self.repo.run(rid)
            if not self.run_editable(r):
                continue
            old.append([rid, r.planned_at])
            self.repo.update_run(rid, planned_at=when)
            n += 1
        if old:
            self.repo.set(LAST_MOVES, json.dumps(old))
            self.notify("runs")
        return n

    def can_revert_moves(self) -> bool:
        try:
            old = json.loads(self.repo.get(LAST_MOVES) or "[]")
        except ValueError:
            return False
        return any(self.run_editable(self.repo.run(rid)) for rid, _ in old)

    def revert_moves(self) -> int:
        """«Вернуть»: the times as they were before the last «Применить» (publications that have gone or were
        changed since stay as they are)."""
        try:
            old = json.loads(self.repo.get(LAST_MOVES) or "[]")
        except ValueError:
            old = []
        n = 0
        for rid, was in old:
            r = self.repo.run(rid)
            if self.run_editable(r):
                self.repo.update_run(rid, planned_at=dt_parse(was))
                n += 1
        self.repo.set(LAST_MOVES, "[]")
        if n:
            self.notify("runs")
        return n
