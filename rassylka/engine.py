"""Background scheduler (п.6, 8, 9, 10). UI-agnostic; listeners are notified about changes."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import random
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from . import errors, summary
from .content import Content
from .db import Repo, dt_parse, dt_str, ids_parse, schedule_from_row, t_parse
from .gateway.base import SAVED, TelegramGateway
from .posting import check, send_post
from .rearrange import Rearrange
from .schedule import (Busy, Schedule, candidate_days, cycle_index, default_schedule, find_free, group_fits, is_active,
                       is_free, keep_inside, next_active, pick_time, plan_group, window_end, window_intervals, window_start)

log = logging.getLogger(__name__)

TICK_SECONDS = 30
NETWORK_RETRY = timedelta(minutes=5)
MISSED_GRACE = timedelta(minutes=2)
SLEEP_DETECT = timedelta(minutes=3)
MIN_GAP = 1  # below 3 minutes is not advised (the settings warn), but it is the user's choice
TOO_CLOSE = timedelta(hours=24)
RETRY_NOTES = ("flood_wait", "slow_mode", "network_retry")
VIEWS_EVERY = timedelta(minutes=30)
VIEWS_DAYS = 14
CLOCK_JUMP = timedelta(days=3)  # a pause longer than any FloodWait Telegram gives: the clock was wrong


class Engine(Rearrange):
    def __init__(self, repo: Repo, content: Content, gw: TelegramGateway, now=datetime.now,
                 rng: random.Random | None = None):
        self.repo = repo
        self.content = content
        self.gw = gw
        self.now = now
        self.rng = rng or random.Random()
        self.premium = False
        self.listeners: list = []
        self.plan_warning: dict | None = None
        self._wake = asyncio.Event()
        self._last_tick: datetime | None = None
        self._busy = False
        self._views_at: datetime | None = None
        self._summary_retry_at: datetime | None = None
        # an account problem that stops sending until the user logs in again (auth_lost / account_banned)
        self.halted: str | None = None
        self.hold = False  # a short pause while the connection is swapped (password protection on/off)

    # ---------- helpers
    def notify(self, kind: str = "runs"):
        for cb in list(self.listeners):
            try:
                cb(kind)
            except Exception:  # a broken listener must not stop the scheduler
                log.exception("listener failed")
        self._wake.set()

    @property
    def enabled(self) -> bool:
        return self.repo.get_bool("bot_enabled")

    def gap(self) -> tuple[int, int]:
        lo = max(MIN_GAP, self.repo.get_int("gap_min"))
        hi = max(lo, self.repo.get_int("gap_max"))
        return lo, hi

    def active_hours(self):
        """Active hours for times the app picks itself; «all day» (00:00–00:00) when switched off."""
        if not self.repo.get_bool("active_on"):
            return t_parse("00:00"), t_parse("00:00")
        return t_parse(self.repo.get("active_from")), t_parse(self.repo.get("active_to"))

    # ---------- «запретные дни»
    def blackout(self) -> list[dict]:
        try:
            items = json.loads(self.repo.get("blackout") or "[]")
        except ValueError:
            return []
        return [b for b in items if isinstance(b, dict) and b.get("from")]

    def blackout_dates(self) -> frozenset:
        out = set()
        for b in self.blackout():
            try:
                a = date.fromisoformat(b["from"])
                z = date.fromisoformat(b.get("to") or b["from"])
            except ValueError:
                continue
            if z < a:
                a, z = z, a
            while a <= z and len(out) < 3700:
                out.add(a)
                a += timedelta(days=1)
        return frozenset(out)

    def set_blackout(self, items: list[dict]):
        self.repo.set("blackout", json.dumps(items, ensure_ascii=False))
        self.replan()

    def global_schedule(self) -> tuple[int, Schedule]:
        sid = self.repo.get("global_schedule_id")
        row = self.repo.schedule_row(int(sid)) if sid else None
        if not row:
            s = default_schedule(self.now().date())
            sid = self.repo.save_schedule(None, s)
            self.repo.set("global_schedule_id", sid)
        else:
            sid, s = row.id, schedule_from_row(row)
        s.skip_dates = self.blackout_dates()
        s.active = self._active_for_schedule()
        return sid, s

    def _active_for_schedule(self):
        return self.active_hours() if self.repo.get_bool("active_on") else None

    # ---------- own or common schedule, chat by chat
    def has_own_schedule(self, ch) -> bool:
        return bool(ch.schedule_id) and self.repo.schedule_row(ch.schedule_id) is not None

    def common_channels(self) -> list:
        """Chats that follow the common schedule."""
        return [c for c in self.repo.channels() if not self.has_own_schedule(c)]

    def schedule_for(self, ch) -> Schedule:
        if not self.has_own_schedule(ch):
            return self.global_schedule()[1]
        s = schedule_from_row(self.repo.schedule_row(ch.schedule_id))
        s.skip_dates = self.blackout_dates()
        s.active = self._active_for_schedule()
        return s

    def set_own_schedule(self, cid, on: bool):
        """on: the chat gets its own copy of the common schedule; off: it follows the common one again."""
        ch = self.repo.channel(cid)
        if not ch or on == self.has_own_schedule(ch):
            return
        if on:
            _, g = self.global_schedule()
            self.repo.update_channel(cid, schedule_id=self.repo.save_schedule(None, g.copy()))
            self.replan([cid])
        else:
            old = ch.schedule_id
            self.repo.update_channel(cid, schedule_id=None)
            if old:
                self.repo.ex("DELETE FROM schedule WHERE id=?", old)
            self.replan([cid])

    def give_own_schedules(self, ids):
        """New chats start with their own schedule (a copy of the common one) — set up chat by chat."""
        _, g = self.global_schedule()
        for cid in ids:
            ch = self.repo.channel(cid)
            if ch and not self.has_own_schedule(ch):
                self.repo.update_channel(cid, schedule_id=self.repo.save_schedule(None, g.copy()))

    def ensure_own_schedules(self):
        self.give_own_schedules([c.id for c in self.repo.channels()])

    def busy_times(self, exclude_channel=None, exclude_run=None) -> list[datetime]:
        out = []
        for r in self.repo.active_runs():
            if r.channel_id != exclude_channel and r.id != exclude_run:
                out.append(dt_parse(r.planned_at))
        since = dt_str(self.now() - timedelta(days=1))
        for r in self.repo.q("SELECT sent_at FROM run WHERE status='sent' AND sent_at>=?", since):
            out.append(dt_parse(r.sent_at))
        return out

    def _ref_time(self, r) -> datetime:
        return dt_parse(r.original_planned_at or r.planned_at)

    def next_cycle(self, ch, s: Schedule, not_before: datetime) -> int | None:
        n = max(0, cycle_index(s, not_before.date()))
        last = self.repo.last_done(ch.id)
        if last:
            n = max(n, cycle_index(s, self._ref_time(last).date()) + 1)
        for _ in range(400):
            if window_intervals(s, n, not_before):
                return n
            n += 1
        return None

    # ---------- planning
    def ensure_planned(self, channel_ids=None):
        now = self.now()
        not_before = now + timedelta(minutes=2)
        lo, hi = self.gap()
        todo = [ch for ch in self.repo.channels()
                if ch.enabled and not self.repo.regular_runs(ch.id)
                and (channel_ids is None or ch.id in channel_ids)]
        if not todo:
            return
        warning = None
        common = [ch for ch in todo if not self.has_own_schedule(ch)]
        own = [ch for ch in todo if self.has_own_schedule(ch)]
        common_ids = {c.id for c in self.common_channels()}
        if common:
            # the common schedule: one base time per cycle, then the chats one after another with a pause
            _, s = self.global_schedule()
            groups = defaultdict(list)
            for ch in common:
                n = self.next_cycle(ch, s, not_before)
                if n is not None:
                    groups[n].append(ch)
            for n, chs in sorted(groups.items()):
                self.rng.shuffle(chs)
                existing = [dt_parse(r.planned_at) for r in self.repo.regular_runs()
                            if r.channel_id in common_ids and cycle_index(s, self._ref_time(r).date()) == n]
                # the queue goes on after posts that stand in their place: one moved by hand to an earlier day or
                # outside the active hours would drag the new chats there with it (it still counts as busy time)
                opens = window_intervals(s, n)
                existing = [t for t in existing if opens and t >= opens[0][0]
                            and (s.active is None or not s.random_time or is_active(t, *s.active))]
                busy = self.busy_times()
                if existing:
                    times, t = [], max(existing)
                    taken = Busy(busy)
                    for _ in chs:
                        t = t + timedelta(minutes=self.rng.randint(lo, hi))
                        while not is_free(t, taken, lo):
                            t += timedelta(minutes=1)
                        times.append(t)
                        taken.add(t)
                    end = window_end(s, n)
                    fits = not s.random_time or (end is not None and times[-1] <= end)
                    # past the window the queue stands in (not the cycle's last one) it keeps to the active hours
                    here = next((b for a, b in opens if a <= max(existing) <= b), None)
                    times = keep_inside(s, times, busy, lo, after=here)
                else:
                    times, fits = plan_group(s, n, self.rng, len(chs), lo, hi, busy, not_before)
                for ch, t in zip(chs, times or []):
                    self.repo.add_run(ch.id, t)
                total = len(chs) + len(existing)
                if not fits or not group_fits(s, total, lo):
                    warning = {"code": "window_full", "count": total, "schedule": s}
        if own:
            taken = Busy(self.busy_times())  # once, then each new time is added (was: read again per chat)
            for ch in sorted(own, key=lambda c: c.id):
                s = self.schedule_for(ch)
                n = self.next_cycle(ch, s, not_before)
                if n is None:
                    continue
                t, fits = pick_time(s, n, self.rng, taken, lo, not_before)
                if t is None:
                    continue
                self.repo.add_run(ch.id, t)
                taken.add(t)
                if not fits:
                    count = len([c for c in self.repo.channels() if c.enabled])
                    warning = {"code": "window_full", "count": count, "schedule": s}
        if warning or self.plan_warning:
            self.plan_warning = warning
        self.notify("runs")

    def replan(self, channel_ids=None):
        for ch in self.repo.channels():
            if channel_ids is None or ch.id in channel_ids:
                self.repo.delete_active_runs(ch.id)
        self.plan_warning = None
        self.ensure_planned(channel_ids)

    def set_schedule(self, cid, s: Schedule):
        """cid=None or a chat on the common schedule → the common schedule (every chat that follows it)."""
        ch = self.repo.channel(cid) if cid else None
        if ch is None or not self.has_own_schedule(ch):
            sid, _ = self.global_schedule()
            self.repo.save_schedule(sid, s)
            self.replan([c.id for c in self.common_channels()])
        else:
            self.repo.save_schedule(ch.schedule_id, s)
            self.replan([cid])

    def set_same_for_all(self, on: bool):
        """Every chat at once: on — all follow the common schedule, off — each gets its own copy."""
        if on:
            for ch in self.repo.channels():
                if self.has_own_schedule(ch):
                    self.set_own_schedule(ch.id, False)
        else:
            self.ensure_own_schedules()
        self.replan()

    def _reroll_schedule(self, s: Schedule, n: int, runs, part: str) -> Schedule | None:
        """The schedule to draw from: «time» — same day, new time; «day» — same time, another day; None → nothing to change."""
        if part == "all" or not runs:
            return s
        first = min(self._ref_time(r) for r in runs)
        days = candidate_days(s, n)
        s2 = s.copy()
        s2.per_day_time = False
        if part == "time":
            if not s.random_time:
                return None
            s2.skip_dates = frozenset(s.skip_dates) | {d for d in days if d != first.date()}
            return s2
        others = [d for d in days if d != first.date()]
        if not others:
            return None
        s2.time_mode, s2.time_fixed = "fixed", first.time().replace(second=0, microsecond=0)
        s2.skip_dates = frozenset(s.skip_dates) | {first.date()}
        s2.nearest = False
        return s2

    def reroll(self, cid=None, part: str = "all"):
        """«Перебросить»: a new random day/time inside the window of the current cycle.
        part: «all», «time» (same day) or «day» (same time of day).
        cid=None or a chat on the common schedule → every chat of the common schedule."""
        ch0 = self.repo.channel(cid) if cid else None
        same = ch0 is None or not self.has_own_schedule(ch0)
        flying = self._in_flight_channels()
        targets = [c for c in self.repo.channels() if c.enabled and c.id not in flying
                   and ((same and not self.has_own_schedule(c)) or (not same and c.id == cid))]
        now = self.now()
        not_before = now + timedelta(minutes=2)
        lo, hi = self.gap()
        for ch in targets:
            s = self.schedule_for(ch)
            if part == "all" and not s.can_reroll():
                return
        if same:
            _, s = self.global_schedule()
            by_cycle = defaultdict(list)
            old = defaultdict(list)
            for ch in targets:
                runs = self.repo.regular_runs(ch.id)
                n = cycle_index(s, self._ref_time(runs[0]).date()) if runs else self.next_cycle(ch, s, not_before)
                if n is not None:
                    by_cycle[n].append(ch)
                    old[n] += runs
            for n0, chs in by_cycle.items():
                n, s2 = n0, self._reroll_schedule(s, n0, old[n0], part)
                if s2 is None or not window_intervals(s2, n, not_before):
                    if part != "all":
                        continue
                    n, s2 = self.next_cycle(chs[0], s, not_before), s
                    if n is None:  # no window left at all (only past days picked): the old plan stays
                        continue
                for r in old[n0]:
                    self.repo.ex("DELETE FROM run WHERE id=?", r.id)
                self.rng.shuffle(chs)
                times, _ = plan_group(s2, n, self.rng, len(chs), lo, hi, self.busy_times(), not_before)
                for ch, t in zip(chs, times or []):
                    self.repo.add_run(ch.id, t)
        else:
            for ch in targets:
                s = self.schedule_for(ch)
                runs = self.repo.regular_runs(ch.id)
                n = cycle_index(s, self._ref_time(runs[0]).date()) if runs else None
                if n is None or not window_intervals(s, n, not_before):
                    if part != "all" and runs:
                        continue
                    n = self.next_cycle(ch, s, not_before)
                    if n is None:
                        continue
                s2 = self._reroll_schedule(s, n, runs, part)
                if s2 is None or not window_intervals(s2, n, not_before):
                    continue
                for r in runs:
                    self.repo.ex("DELETE FROM run WHERE id=?", r.id)
                t, _ = pick_time(s2, n, self.rng, self.busy_times(exclude_channel=ch.id), lo, not_before)
                if t:
                    self.repo.add_run(ch.id, t)
        self.notify("runs")

    def random_range(self, cid=None):
        """Dice by the time range: a new range of the same length somewhere inside active hours."""
        ch = self.repo.channel(cid) if cid else None
        own = ch is not None and self.has_own_schedule(ch)
        s = self.schedule_for(ch) if own else self.global_schedule()[1]
        if s.time_mode != "random_range":
            return
        a_from, a_to = self.active_hours()
        lo_m = a_from.hour * 60 + a_from.minute if a_from < a_to else 8 * 60
        hi_m = a_to.hour * 60 + a_to.minute if a_from < a_to else 21 * 60
        width = max(30, abs((s.time_to.hour * 60 + s.time_to.minute) - (s.time_from.hour * 60 + s.time_from.minute)))
        width = min(width, hi_m - lo_m)
        start = lo_m + self.rng.randint(0, max(0, (hi_m - lo_m - width) // 15)) * 15
        s = s.copy()
        s.time_from = time(start // 60, start % 60)
        end = start + width
        s.time_to = time(min(23, end // 60), end % 60 if end // 60 <= 23 else 59)
        self.set_schedule(cid if own else None, s)

    def _in_flight_channels(self) -> set:
        """Chats whose publication is being sent right now or is half in the chat already (it must not be moved or
        deleted: the rest of it is still to go)."""
        return {r.channel_id for r in self.repo.q("SELECT channel_id FROM run WHERE (attempt_at IS NOT NULL OR"
                                                   " partial IS NOT NULL) AND status IN ('planned','rescheduled')")}

    def close_unfinished(self, cid, why: str = "unfinished"):
        """A post that is half in the chat will not be finished (the chat was switched off, the publication skipped):
        it becomes an error with the part that went out, so the journal links to it and nothing is lost."""
        ch = self.repo.channel(cid)
        for r in self.repo.q("SELECT * FROM run WHERE channel_id=? AND partial IS NOT NULL AND attempt_at IS NULL"
                             " AND status IN ('planned','rescheduled')", cid):
            orig = self._ref_time(r)
            if ch is not None:
                self._mark_error(r, ch, why)
            else:
                self.repo.update_run(r.id, status="error", error=why, note="partial",
                                     tg_message_ids=self._partial_ids(r.id))
            self.repo.update_run(r.id, original_planned_at=orig)
            log.info("run %s: unfinished post closed (%s)", r.id, why)

    def set_channel_enabled(self, cid, on: bool):
        self.repo.update_channel(cid, enabled=int(on))
        if on:
            # switched on by hand: forget the automatic switch-off and the error streak
            self.repo.update_channel(cid, disabled_reason=None, disabled_at=None, fail_streak=0)
            self.ensure_planned([cid])
        else:
            self.repo.delete_active_runs(cid)
            self.close_unfinished(cid)
            self.drop_posts(cid)
        self.notify("channels")

    def set_bot_enabled(self, on: bool):
        was = self.enabled
        self.repo.set("bot_enabled", on)
        if on and not was:
            self.handle_missed()
            self.ensure_planned()
        self.notify("settings")

    # ---------- a send that never finished (the app was closed or crashed in the middle)
    def handle_interrupted(self) -> int:
        """Telegram may already have the post: sending it again could make a duplicate. Mark it «check the chat»
        (with a link to the part we know went out) and plan the next cycle instead."""
        n = 0
        for r in self.repo.q("SELECT * FROM run WHERE attempt_at IS NOT NULL AND status IN ('planned','rescheduled')"):
            ch = self.repo.channel(r.channel_id)
            if ch is None:
                continue
            self._mark_error(r, ch, "interrupted", detail=f"attempt at {r.attempt_at}")
            self.repo.update_run(r.id, attempt_at=None)
            self.repo.update_channel(ch.id, last_status="error", last_error="interrupted")
            log.warning("publication %s to %s was interrupted in the middle of sending", r.id, ch.id)
            n += 1
        if n:
            self.ensure_planned()
            self.notify("runs")
        return n

    # ---------- missed publications (п.10)
    def handle_missed(self, now: datetime | None = None):
        now = now or self.now()
        missed = [r for r in self.repo.active_runs() if dt_parse(r.planned_at) < now - MISSED_GRACE
                  and not r.attempt_at]  # one being sent right now is not missed
        if not missed:
            return
        policy = self.repo.get("missed_policy")
        skip = self.blackout_dates()
        a_from, a_to = self.active_hours()
        lo, hi = self.gap()
        missed_ids = {r.id for r in missed}
        busy = [dt_parse(r.planned_at) for r in self.repo.active_runs() if r.id not in missed_ids]
        cursor = now
        for r in sorted(missed, key=lambda r: r.planned_at):
            ch = self.repo.channel(r.channel_id)
            s = self.schedule_for(ch)
            orig = self._ref_time(r)
            if policy == "skip":
                self._skip(r, "missed", orig)
                continue
            if policy == "asap":
                t = find_free(next_active(cursor, a_from, a_to), busy, lo, a_from, a_to, skip_dates=skip)
                if t:
                    cursor = t + timedelta(minutes=self.rng.randint(lo, hi))
            else:
                same = [dt_parse(x.sent_at) for x in self.repo.runs(ch.id, ("sent",)) if x.sent_at]
                same += [dt_parse(x.planned_at) for x in self.repo.active_runs(ch.id) if x.id != r.id]
                t = find_free(now + timedelta(minutes=1), busy, lo, a_from, a_to, same,
                              float(self.repo.get("missed_min_distance_h") or 2), skip_dates=skip)
            n0 = cycle_index(s, orig.date())
            nxt = next((w for w in (window_start(s, n0 + k) for k in range(1, 400)) if w is not None), None)
            # (a one-off post has no «next cycle» of its own: it goes, late)
            if t is None or (not r.extra and nxt is not None and nxt - t < TOO_CLOSE):
                self._skip(r, "missed_too_close", orig)
                continue
            busy.append(t)
            self.repo.update_run(r.id, planned_at=t, status="rescheduled", original_planned_at=orig, note="missed")
        self.ensure_planned()
        self.notify("runs")

    def _skip(self, r, note, orig):
        """The publication will not go out. If a part of it is in the chat already, it is kept as an unfinished
        post (with a link to that part) rather than a quiet «skipped»."""
        if r.partial and self._partial_ids(r.id):
            ch = self.repo.channel(r.channel_id)
            if ch is not None:
                self._mark_error(r, ch, "unfinished")
                self.repo.update_run(r.id, original_planned_at=orig)
                return
        self.repo.update_run(r.id, status="skipped", note=note, original_planned_at=orig)

    # ---------- sending (п.8, 9)
    def _next_allowed(self) -> datetime | None:
        try:
            t = dt_parse(self.repo.get("next_send_allowed") or None)
        except ValueError:
            t = None
        if t is not None and t - self.now() > CLOCK_JUMP:
            # set while the computer's clock was wrong (years ahead): the pause would stop posting until then
            log.warning("pause until %s ignored: the clock must have been wrong", t)
            self.repo.set("next_send_allowed", "")
            return None
        return t

    def _pause_after_send(self, now):
        lo, hi = self.gap()
        self.repo.set("next_send_allowed", dt_str(now + timedelta(seconds=self.rng.uniform(lo * 60, hi * 60))))

    def due_runs(self, now=None):
        now = now or self.now()
        return [r for r in self.repo.active_runs() if dt_parse(r.planned_at) <= now]

    # ---------- «Опубликовать сейчас»
    def send_now(self, run_id) -> bool:
        """The chat's planned publication goes at once (the pause between chats still applies). It counts for
        its own cycle: the next one is planned as usual, so the chat does not get two posts in one cycle."""
        r = self.repo.run(run_id)
        if r is None or r.status not in ("planned", "rescheduled") or r.attempt_at:
            return False
        self.repo.update_run(r.id, planned_at=self.now(), original_planned_at=r.original_planned_at or r.planned_at,
                             note="send_now", by_hand=1)
        log.info("run %s: «publish now» pressed", r.id)
        self.notify("runs")
        return True

    # ---------- optional daily limit (off by default: how much to post is the user's decision)
    def daily_limit(self) -> int:
        return max(1, self.repo.get_int("daily_limit")) if self.repo.get_bool("daily_limit_on") else 0

    def sent_on(self, day: date) -> int:
        start = datetime.combine(day, time())
        row = self.repo.one("SELECT COUNT(*) AS n FROM run WHERE status='sent' AND sent_at>=? AND sent_at<?",
                            dt_str(start), dt_str(start + timedelta(days=1)))
        return row.n if row else 0

    def _hold_for_limit(self, due, now) -> bool:
        """Today's limit is used up: the due posts move to the next day that still has room."""
        lim = self.daily_limit()
        if not lim or self.sent_on(now.date()) < lim:
            return False
        log.info("daily limit %s reached", lim)
        self._move_later(due, due, datetime.combine(now.date() + timedelta(days=1), time()), lim, "daily_limit", "limit_skip")
        return True

    def _hold_for_blocked_day(self, due, now) -> bool:
        """A queue that ran late (long uploads, FloodWait, the pause between many chats) must not carry on into a
        «запретный день»: those posts go on the next allowed day. «Publish now» and a time the user chose there by
        hand still go. Past the active hours a late queue just goes on: they only shape the times the app picks."""
        blocked = self.blackout_dates()
        if now.date() not in blocked:
            return False
        late = [r for r in due if not r.by_hand and not r.partial and self._meant_for(r).date() not in blocked]
        if not late:
            return False
        self._move_later(late, due, now, 0, "blocked_day", "blocked_skip")
        return True

    def _meant_for(self, r) -> datetime:
        """When the post was meant to go: a retry's own time is only when to try again."""
        return self._ref_time(r) if r.note in RETRY_NOTES else dt_parse(r.planned_at)

    def _move_later(self, posts, due, start, lim, note, skip_note):
        """Each of these due posts goes to the first free moment from `start` that is not on a blocked day (and has
        room under the limit), inside active hours and with the pause. One that would come too close to the chat's next post is skipped, as with
        missed posts."""
        skip = self.blackout_dates()
        a_from, a_to = self.active_hours()
        lo, _ = self.gap()
        ids = {r.id for r in due}
        busy = [dt_parse(r.planned_at) for r in self.repo.active_runs() if r.id not in ids]
        for r in sorted(posts, key=lambda r: r.planned_at):
            ch = self.repo.channel(r.channel_id)
            if ch is None:
                continue
            orig = self._ref_time(r)
            day, t = start.date(), None
            for _ in range(30):  # the first day with room: planned posts of that day count against its limit
                if day not in skip and (not lim or sum(1 for b in busy if b.date() == day) < lim):
                    t = find_free(max(start, datetime.combine(day, time())), busy, lo, a_from, a_to, skip_dates=skip)
                    break
                day += timedelta(days=1)
            s = self.schedule_for(ch)
            n0 = cycle_index(s, orig.date())
            nxt = next((w for w in (window_start(s, n0 + k) for k in range(1, 400)) if w is not None), None)
            # (a one-off post has no «next cycle» of its own: it goes, late)
            if t is None or (not r.extra and nxt is not None and nxt - t < TOO_CLOSE):
                self._skip(r, skip_note, orig)
                log.info("run %s: %s, skipped (the chat's next post is close)", r.id, note)
                continue
            busy.append(t)
            self.repo.update_run(r.id, planned_at=t, status="rescheduled", original_planned_at=orig, note=note)
            log.info("run %s: %s, moved to %s", r.id, note, t)
        self.ensure_planned()
        self.notify("runs")

    async def tick(self) -> int | None:
        """Sends at most one due publication. Returns run id or None."""
        if not self.enabled or self._busy or self.halted or self.hold:
            return None
        now = self.now()
        due = self.due_runs(now)
        for r in list(due):
            ch = self.repo.channel(r.channel_id)
            if ch is None or not ch.enabled:  # left over from a change made in the middle of something else
                log.warning("run %s: chat %s is %s, the publication is dropped", r.id, r.channel_id,
                            "gone" if ch is None else "switched off")
                if r.partial:
                    self.close_unfinished(r.channel_id)
                else:
                    self.repo.ex("DELETE FROM run WHERE id=?", r.id)
                due.remove(r)
        if not due:
            return None
        nxt = self._next_allowed()
        if nxt and now < nxt:
            return None
        # a post half in the chat (the album went, the text did not) is finished before the next chat's post
        due.sort(key=lambda r: (not r.partial, r.planned_at))
        if self._hold_for_blocked_day(due, now):
            return None
        if not due[0].partial and self._hold_for_limit(due, now):
            return None
        run = due[0]
        await self.send_run(run)
        return run.id

    async def send_run(self, run):
        self._busy = True
        ch = self.repo.channel(run.channel_id)
        now = self.now()
        orig = run.original_planned_at
        cancelled = False
        steps_before = 0
        self.repo.update_run(run.id, attempt_at=now)
        try:
            try:
                partial = json.loads(run.partial) if run.partial else None
            except ValueError:
                partial = None
            if partial:
                # an earlier attempt sent only a part (e.g. the album, then FloodWait): finish the same post,
                # with the same wording, instead of sending everything again
                post, variant = self.content.post_for_run(run, self.rng, partial)
                done = partial.get("steps") or []
            else:
                post, variant = self.content.post_for_run(run, self.rng)
                done = []
            steps_before = len(done)
            n, lim, ok = check(post, self.premium)
            if not ok:
                raise errors.TooLong(f"{n}/{lim}")
            missing = [a for a in post.attachments if not os.path.isfile(a.path)]
            if missing:  # say which file, instead of a half-sent post or Telethon's «no such file»
                raise errors.FileMissing(", ".join(a.name or os.path.basename(a.path) for a in missing))
            prev = self.repo.last_sent(ch.id) if self.content.detailed and ch.delete_previous else None

            def save_progress(steps):
                self.repo.update_run(run.id, partial=json.dumps({"steps": steps, "text": post.text,
                                                                 "variant": variant,
                                                                 "files": [a.path for a in post.attachments]},
                                                                ensure_ascii=False))

            ids = await send_post(self.gw, ch.tg_peer_id, post, self.premium, done, save_progress)
            # the old announcement goes only after the new one is out: a failed send never leaves the chat empty
            note = "send_now" if run.by_hand else None  # retry notes go, «published now» stays
            if prev:
                try:
                    await self.gw.delete_messages(ch.tg_peer_id, ids_parse(prev.tg_message_ids))
                except Exception:
                    log.info("previous announcement in %s not deleted", ch.id, exc_info=True)
                    note = "delete_failed"
            link = self.gw.message_link(ch.tg_peer_id, ids[0], ch.username) if ids else None
            self.repo.update_run(run.id, status="sent", sent_at=self.now(), tg_message_ids=ids, note=note,
                                 error=None, link=link, variant=variant, partial=None, sent_text=post.text)
            # a one-off post with a variant (or a text) of its own does not take a turn from the others
            turn = {} if run.own_text is not None or run.want_variant is not None else {"last_variant": variant}
            self.repo.update_channel(ch.id, last_status="ok", last_error=None, fail_streak=0, **turn)
            log.info("run %s: sent to chat %s (%d messages, variant %s%s)", run.id, ch.id, len(ids),
                     "own" if variant is None else variant + 1,
                     ", resumed" if done else "")
            self._pause_after_send(self.now())
            self.ensure_planned([ch.id])
            self.notify("sent")
        except errors.FloodWait as e:
            log.warning("run %s: FloodWait %s s — the whole queue waits", run.id, e.seconds)
            # counted from the answer, not from the start: uploading a video may take minutes
            t = self.now() + timedelta(seconds=max(1, e.seconds))
            self.repo.set("next_send_allowed", dt_str(t))
            self.repo.update_run(run.id, planned_at=t, status="rescheduled", original_planned_at=orig or run.planned_at,
                                 note="flood_wait", error_arg=max(1, round(e.seconds / 60)))
            self._pause_if_part_went(e, steps_before)
        except errors.SlowMode as e:
            log.info("run %s: slow mode in chat %s, %s s", run.id, ch.id, e.seconds)
            lo, _ = self.gap()
            now = self.now()
            t = find_free(now + timedelta(seconds=max(1, e.seconds) + 30),
                          self.busy_times(exclude_run=run.id), lo) or now + timedelta(seconds=e.seconds + 60)
            self.repo.update_run(run.id, planned_at=t, status="rescheduled", original_planned_at=orig or run.planned_at,
                                 note="slow_mode", error_arg=max(1, round(e.seconds / 60)))
            self._pause_if_part_went(e, steps_before)
        except errors.NetworkError as e:
            log.warning("run %s: no connection (%s)", run.id, e)
            self._pause_if_part_went(e, steps_before)
            now = self.now()
            s = self.schedule_for(ch)
            ref = self._ref_time(run)
            a_from, a_to = self.active_hours()
            day_end = datetime.combine(ref.date(), a_to) if a_to > a_from else ref.replace(hour=23, minute=59)
            # a time set for the night by hand is past the end of the day: it gets its retries too
            deadline = max(window_end(s, cycle_index(s, ref.date())) or ref, day_end, ref + timedelta(hours=1))
            if now + NETWORK_RETRY <= deadline:
                self.repo.update_run(run.id, planned_at=now + NETWORK_RETRY, status="rescheduled",
                                     original_planned_at=orig or run.planned_at, note="network_retry")
            else:
                self._fail(run, ch, "network")
        except errors.AccountError as e:
            self._account_problem(run, ch, e)
        except errors.SendError as e:
            self._fail(run, ch, e.code, detail=str(e)[:300])
            self._pause_after_send(self.now())
        except Exception as e:  # unknown failure of one chat must not stop the others
            log.exception("send failed")
            self._fail(run, ch, "unknown", str(e)[:300], detail=f"{type(e).__name__}: {e}"[:300])
            self._pause_after_send(self.now())
        except asyncio.CancelledError:  # the app is quitting in the middle: the outcome is unknown
            cancelled = True
            raise
        finally:
            if not cancelled:
                self.repo.update_run(run.id, attempt_at=None)
                if run.extra:
                    self.content.tidy_run_files()
            self._busy = False
            self.notify("runs")
            self.notify("channels")

    def _pause_if_part_went(self, e, steps_before: int):
        """A part of the post went out before the failure (an album, then the text hit slow mode): that counts as
        a publication for the pause between chats — the next chat does not get its post a second later."""
        if len(getattr(e, "done", None) or []) <= steps_before:
            return
        lo, hi = self.gap()
        t = self.now() + timedelta(seconds=self.rng.uniform(lo * 60, hi * 60))
        cur = self._next_allowed()
        if cur is None or t > cur:
            self.repo.set("next_send_allowed", dt_str(t))

    def _fail(self, run, ch, code, note=None, detail=None):
        log.warning("run %s: chat %s refused: %s %s", run.id, ch.id, code, detail or "")
        self._mark_error(run, ch, code, note, detail)
        streak = (ch.fail_streak or 0) + 1 if code in summary.BLOCKING else 0
        self.repo.update_channel(ch.id, last_status="error", last_error=code, fail_streak=streak)
        if streak >= summary.AUTO_DISABLE_AFTER and self.repo.get_bool("auto_disable"):
            self.auto_disable(ch.id, code)
        else:
            self.ensure_planned([ch.id])

    def _mark_error(self, run, ch, code, note=None, detail=None):
        part = self._partial_ids(run.id)
        if part:  # a part of the post did go out and stays in the chat: keep its ids and a link to it
            self.repo.update_run(run.id, status="error", error=code, note=note or "partial", sent_at=None,
                                 error_detail=detail, tg_message_ids=part,
                                 link=self.gw.message_link(ch.tg_peer_id, part[0], ch.username))
        else:
            self.repo.update_run(run.id, status="error", error=code, note=note, sent_at=None, error_detail=detail)

    def _partial_ids(self, run_id) -> list[int]:
        r = self.repo.run(run_id)
        try:
            steps = (json.loads(r.partial) or {}).get("steps") or [] if r and r.partial else []
        except (ValueError, AttributeError):
            return []
        return [i for x in steps for i in x]

    def _account_problem(self, run, ch, e: errors.AccountError):
        """The account itself cannot post (spam limit, login reset, blocked): the other chats would refuse the same
        way, and for a spam limit every new attempt makes it worse. Stop everything and tell the user."""
        detail = str(e)[:300]
        if isinstance(e, errors.SpamLimited):
            self._mark_error(run, ch, e.code, detail=detail)
            self.repo.update_channel(ch.id, last_status="error", last_error=e.code)
            self.repo.set("bot_enabled", False)  # the user switches it on again when the account is fine
            self.ensure_planned([ch.id])
        else:
            self.halted = e.code  # the publication stays planned and goes out after a new login
        self.repo.set("account_alert", json.dumps({"code": e.code, "at": dt_str(self.now()), "detail": detail,
                                                   "chat": ch.title}, ensure_ascii=False))
        log.warning("account problem %s while posting to %s: %s", e.code, ch.id, detail)
        self.notify("account")

    def account_alert(self) -> dict | None:
        try:
            a = json.loads(self.repo.get("account_alert") or "null")
        except ValueError:
            return None
        return a if isinstance(a, dict) and a.get("code") else None

    def auto_disable(self, cid, code):
        """The chat keeps refusing the same way: stop wasting attempts on it until the user switches it on again."""
        self.repo.update_channel(cid, enabled=0, disabled_reason=code, disabled_at=dt_str(self.now()))
        self.repo.delete_active_runs(cid)
        self.close_unfinished(cid)
        self.drop_posts(cid)
        log.info("channel %s switched off automatically: %s", cid, code)
        self.notify("auto_disabled")

    async def send_test(self, cid, variant: int | None = None):
        post, _ = self.content.post_for_send(cid, self.rng, variant)
        return await send_post(self.gw, SAVED, post, self.premium)

    # ---------- daily summary to «Избранное»
    async def maybe_send_summary(self):
        now = self.now()
        if not summary.due(self.repo, now) or (self._summary_retry_at and now < self._summary_retry_at):
            return False
        prev = self.repo.get("summary_last")
        last = dt_parse(prev or None)
        since = max(last, summary.window_start(now)) if last else summary.window_start(now)
        text = summary.build(self.repo, since, now)
        self.repo.set("summary_last", dt_str(now))  # set first: a failure must not repeat it every 30 seconds
        if not text:
            return False
        parts = summary.split(text)
        sent = 0
        try:
            for part in parts:
                await self.gw.send_text(SAVED, part)
                sent += 1
        except errors.NetworkError:
            if not sent:  # no internet: the same summary is tried again a little later
                self.repo.set("summary_last", prev)
                self._summary_retry_at = now + NETWORK_RETRY
            log.warning("summary not sent: no connection (%d of %d messages went out)", sent, len(parts))
            return False
        except Exception:
            log.exception("summary not sent (%d of %d messages went out)", sent, len(parts))
            return False
        self._summary_retry_at = None
        return True

    # ---------- views of recent posts (channels only: Telegram does not count views in groups)
    async def refresh_views(self, force=False):
        now = self.now()
        if not force and self._views_at and now - self._views_at < VIEWS_EVERY:
            return 0
        self._views_at = now
        since = dt_str(now - timedelta(days=VIEWS_DAYS))
        n = 0
        chans = {c.id: c for c in self.repo.channels()}
        # one request per channel for all its recent posts (was: one request per post, every 30 minutes)
        by_chan: dict = defaultdict(list)
        for r in self.repo.q("SELECT * FROM run WHERE status='sent' AND tg_message_ids IS NOT NULL AND sent_at>=?",
                             since):
            ch = chans.get(r.channel_id)
            ids = ids_parse(r.tg_message_ids)
            if ch and ch.kind == "channel" and ids:
                by_chan[ch.id].append((r, ids[0]))
        for cid, items in by_chan.items():
            ch = chans[cid]
            try:
                got = await self.gw.get_views(ch.tg_peer_id, [mid for _, mid in items][:100])
            except Exception:
                log.info("views for %s not loaded", ch.id)
                continue
            for r, mid in items:
                v = got.get(mid)
                if v is not None:
                    self.repo.update_run(r.id, views=v, views_at=now)
                    n += 1
        if n:
            self.notify("views")
        return n

    async def wait_idle(self, limit: float | None = None) -> bool:
        """Waits until no publication is on its way (at most `limit` seconds). True when idle."""
        loop = asyncio.get_running_loop()
        t0 = loop.time()
        while self._busy:
            if limit is not None and loop.time() - t0 >= limit:
                return False
            await asyncio.sleep(0.1)
        return True

    # ---------- loop
    def next_publication(self):
        runs = self.repo.active_runs()
        return runs[0] if runs else None

    async def step(self) -> int | None:
        """One pass of the loop: notices a sleep, keeps the plan, sends at most one due publication, then the
        summary and views. Returns the id of the publication sent."""
        now = self.now()
        if self._last_tick and now - self._last_tick > SLEEP_DETECT and self.enabled:
            self.handle_missed(now)  # the computer was asleep (or the app was frozen)
        self._last_tick = now
        try:
            if self.enabled:
                self.ensure_planned()
            sent = await self.tick()
            if not sent:
                await self.maybe_send_summary()
                await self.refresh_views()
        except Exception:
            log.exception("tick failed")
            sent = None
        # the time spent sending (a video may upload for minutes) is not a pause of the computer
        self._last_tick = self.now()
        return sent

    async def run_forever(self):
        self.halted = None  # started after a (new) login
        self.content.tidy_run_files()
        self.handle_interrupted()
        if self.enabled:
            self.handle_missed()
        self.ensure_planned()
        self._last_tick = None
        while True:
            if await self.step():
                continue
            self._wake.clear()
            try:
                await asyncio.wait_for(self._wake.wait(), TICK_SECONDS)
            except asyncio.TimeoutError:
                pass
