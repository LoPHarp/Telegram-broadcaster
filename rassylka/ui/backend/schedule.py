"""Schedules: the form, the small calendar, the big calendar, picking days."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from PySide6.QtCore import Property, Slot

from ...db import dt_parse, t_parse, t_str
from ...schedule import candidate_days, cycle_index, group_fits, outside_active
from .common import Signals, face


class SchedulePart(Signals):
    @Property("QVariantMap", notify=Signals.scheduleChanged)
    def schedule(self):
        return self._schedule

    @Property("QVariantMap", notify=Signals.calendarChanged)
    def calendar(self):
        return self._calendar

    # ------------------------------------------------------------------ schedule (п.6)
    def _sched_target(self):
        """(channel id or None, Schedule) being edited: the chat's own schedule, else the common one."""
        ch = self.repo.channel(self._selected) if self._selected else None
        if ch is None or not self.engine.has_own_schedule(ch):
            return None, self.engine.global_schedule()[1]
        return ch.id, self.engine.schedule_for(ch)

    def _day_rule(self, s) -> str:
        """The day rule of a repeating schedule in plain words."""
        wd = self.t("wd_abbr").split(",")
        if s.day_mode == "weekdays":
            days = ", ".join(wd[d] for d in sorted(s.weekdays))
            return self.t("rule_nearest_weekdays" if s.nearest else "rule_weekdays", s.period_days, days)
        if s.day_mode == "random_last_k":
            return self.t("rule_nearest_last_k" if s.nearest else "rule_last_k", s.period_days, s.last_k_days)
        if s.day_mode == "fixed":
            return self.t("rule_fixed", s.period_days, s.fixed_day_offset + 1)
        return ""

    def _picked_days(self, cid, s) -> list[date]:
        """Future days of this schedule in publication order: picked ones, or the planned ones when repeating."""
        today = date.today()
        if s.day_mode == "dates":
            return sorted(d for d in s.dates if d >= today)
        return sorted(self._target_days(cid))

    def refresh_schedule(self):
        cid, s = self._sched_target()
        a_from, a_to = self.engine.active_hours()
        lo, hi = self.engine.gap()
        warn_full = ""
        w = self.engine.plan_warning
        wd = self.t("wd_short").split(",")
        days_lbl = "–".join(dict.fromkeys(wd[d.weekday()].lower() for d in candidate_days(s, 0)))
        if len(days_lbl) > 20:
            days_lbl = ""
        tr_lbl = f"{t_str(s.time_from)}–{t_str(s.time_to)}" if s.time_mode == "random_range" else t_str(s.time_fixed)
        n_common = len([c for c in self.engine.common_channels() if c.enabled])
        if cid is None and not group_fits(s, n_common, lo):
            warn_full = self.t("warn_window_full", days_lbl, tr_lbl, n_common, lo, hi)
        elif w:
            warn_full = self.t("warn_window_full", days_lbl, tr_lbl, w["count"], lo, hi)
        planned, nxt = "", ""
        run = None
        if cid:
            runs = self.repo.regular_runs(cid)
        else:
            runs = self.repo.regular_runs()  # a one-off post says nothing about the schedule
        run = runs[0] if runs else None
        if run:
            t = dt_parse(run.planned_at)
            planned = self.t("planned_at", self._when_long(t))
            nxt = f"{self.t('wd_abbr').split(',')[t.weekday()]} {t:%d.%m} · {t:%H:%M}"
        title = self.t("schedule_for", self.selectedTitle) if cid else self.t("schedule")
        self._schedule = {
            "editingChannel": bool(cid), "title": title,
            "period": s.period_days, "dayMode": s.day_mode, "weekdays": list(s.weekdays),
            "lastK": s.last_k_days, "fixedDay": s.fixed_day_offset + 1, "timeMode": s.time_mode,
            "timeFixed": t_str(s.time_fixed), "timeFrom": t_str(s.time_from), "timeTo": t_str(s.time_to),
            "cycleStart": s.cycle_start.strftime("%d.%m.%Y"), "canReroll": s.can_reroll(),
            "planned": planned, "next": nxt, "warnOutside": "" if not self.repo.get_bool("active_on") or not outside_active(s, a_from, a_to)
            else self.t("warn_outside_random" if s.time_mode == "random_range" else "warn_outside_active",
                        t_str(a_from), t_str(a_to)), "warnFull": warn_full,
            "needSelect": False,
            "datesMode": s.day_mode == "dates",
            "datesCount": len([d for d in s.dates if d >= date.today()]),
            # own schedule of the open chat, the common one seen from a chat, or the general tab
            "scope": "own" if cid else ("common" if self._selected else "general"),
            "commonCount": len(self.engine.common_channels()),
            "perDayTime": s.per_day_time, "nearest": s.nearest,
            "dayRule": self._day_rule(s),
            "pickedDays": [{"date": d.isoformat(),
                            "label": f"{self.t('wd_abbr').split(',')[d.weekday()]} {d:%d.%m.%Y}",
                            "time": t_str(s.date_times[d]) if d in s.date_times else ""}
                           for d in self._picked_days(cid, s)],
        }
        self.scheduleChanged.emit()

    @Slot(str, "QVariant")
    def setSchedule(self, key, value):
        cid, s = self._sched_target()
        s = s.copy()
        try:
            if key == "period":
                s.period_days = max(1, min(365, int(value)))
                if s.period_days != 7 and s.day_mode == "weekdays":
                    s.day_mode = "random_last_k"
            elif key == "dayMode":
                if value == "dates" and s.day_mode != "dates":
                    # start from the days that are planned now, so switching changes nothing by itself
                    s.dates = frozenset(self._target_days(cid))
                elif value != "dates" and s.day_mode == "dates" and s.period_days == 7:
                    value = "weekdays"
                s.day_mode = str(value)
            elif key == "weekday":
                d = int(value)
                wds = set(s.weekdays)
                wds.symmetric_difference_update({d})
                if not wds:
                    return
                s.weekdays = sorted(wds)
                s.day_mode = "weekdays"
            elif key == "lastK":
                s.last_k_days = max(1, min(s.period_days, int(value)))
            elif key == "fixedDay":
                s.fixed_day_offset = max(0, min(s.period_days - 1, int(value) - 1))
            elif key == "timeMode":
                s.time_mode = str(value)
            elif key in ("timeFixed", "timeFrom", "timeTo"):
                setattr(s, {"timeFixed": "time_fixed", "timeFrom": "time_from", "timeTo": "time_to"}[key],
                        t_parse(str(value)))
            elif key == "cycleStart":
                s.cycle_start = datetime.strptime(str(value), "%d.%m.%Y").date()
            elif key == "perDayTime":
                s.per_day_time = bool(value)
            elif key == "nearest":
                s.nearest = bool(value)
        except (ValueError, IndexError):
            self.refresh_schedule()
            return
        self.engine.set_schedule(cid, s)
        self.refresh_all()

    @Slot(bool)
    def setSameForAll(self, on):
        """Every chat at once (kept for the screenshots tool and old callers)."""
        self.engine.set_same_for_all(on)
        self.refresh_all()

    @Slot(bool)
    def setOwnSchedule(self, on):
        """The open chat: its own schedule (a copy of the common one) or back to the common schedule."""
        if self._selected:
            self.engine.set_own_schedule(self._selected, on)
            self._pick_anchor = None
            self.refresh_all()
            self.stateChanged.emit()

    @Slot(str, str)
    def setDayTime(self, iso, value):
        """Exact time of one picked day; an empty value — the day uses the common time settings."""
        cid, s = self._sched_target()
        s = s.copy()
        d = date.fromisoformat(iso)
        if (value or "").strip(" :_"):
            try:
                s.date_times[d] = t_parse(value)
            except ValueError:
                self.refresh_schedule()
                return
        else:
            s.date_times.pop(d, None)
        self.engine.set_schedule(cid, s)
        self.refresh_all()

    @Slot(str)
    def unpickDay(self, iso):
        cid, s = self._sched_target()
        if s.day_mode != "dates":
            return
        s = s.copy()
        d = date.fromisoformat(iso)
        s.dates = frozenset(x for x in s.dates if x != d)
        s.date_times.pop(d, None)
        self.engine.set_schedule(cid, s)
        self.refresh_all()

    @Slot()
    def reroll(self):
        cid, _ = self._sched_target()
        self.engine.reroll(cid)
        self.refresh_all()

    @Slot(str)
    def rerollPart(self, part):
        """Dice: «time» — new time on the same day, «day» — another day at the same time."""
        cid, _ = self._sched_target()
        self.engine.reroll(cid, part if part in ("time", "day") else "all")
        self.refresh_all()

    @Slot()
    def randomRange(self):
        """Dice by the time range: a new range of the same length inside active hours."""
        cid, _ = self._sched_target()
        self.engine.random_range(cid)
        self.refresh_all()

    # ------------------------------------------------------------------ calendar (п.6.5)
    @Slot(int)
    def calendarShift(self, delta):
        m = self._cal_month.month - 1 + delta
        self._cal_month = date(self._cal_month.year + m // 12, m % 12 + 1, 1)
        self.refresh_calendar()

    @Slot(bool)
    def setCalendarAll(self, on):
        self._cal_all = on
        self.refresh_calendar()

    @Slot(int)
    def bigCalendarShift(self, delta):
        m = self._big_month.month - 1 + delta
        self._big_month = date(self._big_month.year + m // 12, m % 12 + 1, 1)
        self.refresh_big_calendar()

    @Slot(result="QVariantMap")
    def plannedPosts(self):
        """«Готово»: the posts the schedule on the screen has planned (of the open chat, or of all chats without a schedule
        of their own) and their days; the big calendar turns to the month of the first."""
        ids = {self._selected} if self._selected else self._target_ids(None)
        runs = sorted((r for r in self.repo.regular_runs() if r.channel_id in ids and dt_parse(r.planned_at) >= self.engine.now()),
                      key=lambda r: r.planned_at)
        if runs:
            self._big_month = dt_parse(runs[0].planned_at).date().replace(day=1)
            self.refresh_big_calendar()
        days = sorted({dt_parse(r.planned_at).date().isoformat() for r in runs})
        return {"days": days, "runs": [r.id for r in runs]}

    @Property("QVariantMap", notify=Signals.bigCalendarChanged)
    def bigCalendar(self):
        return self._big_calendar

    def refresh_big_calendar(self):
        self._big_calendar = self._build_calendar(self._big_month, None)
        self.bigCalendarChanged.emit()

    def refresh_calendar(self):
        single = None if (self._cal_all or not self._selected) else self._selected
        self._calendar = {**self._build_calendar(self._cal_month, single),
                          "showAllToggle": bool(self._selected), "all": self._cal_all}
        self.calendarChanged.emit()
        if "calendar" in self._tabs:
            self.refresh_big_calendar()

    def _build_calendar(self, first: date, single):
        start = first - timedelta(days=first.weekday())
        cells_dates = [start + timedelta(days=i) for i in range(42)]
        end = cells_dates[-1]
        chans = {c.id: c for c in self.repo.channels()}
        runs = [r for r in self.repo.q("SELECT * FROM run WHERE planned_at>=? AND planned_at<?",
                                       start.isoformat(), (end + timedelta(days=1)).isoformat())
                if (single is None or r.channel_id == single) and r.channel_id in chans]
        by_day: dict = {}
        for r in runs:
            t = dt_parse(r.sent_at if r.status == "sent" and r.sent_at else r.planned_at)
            by_day.setdefault(t.date(), []).append((t, r))
        # pale fill: windows of future cycles whose time is not picked yet
        window_days = set()
        today = date.today()
        scope = [c for c in chans.values() if c.enabled and (single is None or c.id == single)]
        common_ids = {c.id for c in self.engine.common_channels()}
        own_scope = [c for c in scope if c.id not in common_ids]
        common_scope = [c for c in scope if c.id in common_ids]
        active = self.repo.regular_runs()  # once (was read again for every chat: slow with hundreds of them)
        for ch in own_scope + common_scope[:1]:
            s = self.engine.schedule_for(ch)
            ids = {ch.id} if ch.id not in common_ids else common_ids
            planned_cycles = {cycle_index(s, dt_parse(r.original_planned_at or r.planned_at).date())
                              for r in active if r.channel_id in ids}
            n0 = max(0, cycle_index(s, today))
            n1 = cycle_index(s, end)
            for n in range(n0, n1 + 1):
                if n in planned_cycles:
                    continue
                for d in candidate_days(s, n):
                    if d >= today and (not planned_cycles or n > min(planned_cycles)):
                        window_days.add(d)
        prio = {"error": 5, "rescheduled": 4, "planned": 3, "sent": 2, "skipped": 1}
        blocked = self.engine.blackout_dates()
        cells = []
        for d in cells_dates:
            items = sorted(by_day.get(d, []), key=lambda x: x[0])
            border = ""
            rows = []
            for t, r in items:
                st = r.status
                if st == "sent" and r.original_planned_at:
                    label = self.t("st_sent_late")
                else:
                    label = self.t(f"st_{st}")
                if prio.get(st, 0) > prio.get(border, 0):
                    border = st
                name = chans[r.channel_id].title
                why = ""
                if st in ("error", "skipped"):
                    err, extra = self._done_texts(r, 1, views=False)
                    why = " · ".join(x for x in [err] + extra if x)
                rows.append({"runId": r.id, "time": t.strftime("%H:%M"), "channel": name, "status": st, "statusText": label, "why": why,
                             **face(chans[r.channel_id])})
            cells.append({"day": d.day, "date": d.isoformat(), "inMonth": d.month == first.month,
                          "dayText": f"{d.day} {self.t('months_gen').split(',')[d.month - 1]}",
                          "today": d == today, "border": border if border != "skipped" else "skipped",
                          "window": d in window_days and not items, "items": rows, "blocked": d in blocked})
        return {"title": f"{self.t('months').split(',')[first.month - 1]} {first.year}",
                "titleLower": f"{self.t('months_nom_lower').split(',')[first.month - 1]} {first.year}",
                "cells": cells, "key": first.isoformat()}

    # ------------------------------------------------------------------ step «Расписание»: big calendar to pick days
    BUSY_FROM = 3  # publications of other chats on one day from which the day counts as «занято»

    def _target_ids(self, cid) -> set:
        if cid:
            return {cid}
        return {c.id for c in self.engine.common_channels()}

    def _target_days(self, cid) -> set:
        ids = self._target_ids(cid)
        today = date.today()
        return {dt_parse(r.planned_at).date() for r in self.repo.regular_runs()
                if r.channel_id in ids and dt_parse(r.planned_at).date() >= today}

    @Property("QVariantMap", notify=Signals.planCalendarChanged)
    def planCalendar(self):
        return self._plan_calendar

    @Slot(int)
    def planCalendarShift(self, delta):
        m = self._plan_month.month - 1 + delta
        self._plan_month = date(self._plan_month.year + m // 12, m % 12 + 1, 1)
        self.refresh_plan_calendar()

    def refresh_plan_calendar(self):
        cid, s = self._sched_target()
        first = self._plan_month
        start = first - timedelta(days=first.weekday())
        days = [start + timedelta(days=i) for i in range(42)]
        today = date.today()
        mine_ids = self._target_ids(cid)
        chans = {c.id: c for c in self.repo.channels()}
        rows = self.repo.q("SELECT * FROM run WHERE planned_at>=? AND planned_at<? AND status!='skipped'",
                           start.isoformat(), (days[-1] + timedelta(days=1)).isoformat())
        others, mine = {}, {}
        for r in rows:
            if r.channel_id not in chans:
                continue
            d = dt_parse(r.sent_at if r.status == "sent" and r.sent_at else r.planned_at).date()
            (mine if r.channel_id in mine_ids else others).setdefault(d, []).append(r)
        window = set()
        if s.day_mode == "dates":
            picked = {d for d in s.dates}
        else:
            picked = {d for d, rs in mine.items() if d >= today and any(not r.extra for r in rs)}
        if s.day_mode != "dates":
            # days where later cycles may publish (the exact day is drawn when the cycle comes)
            planned_cycles = {cycle_index(s, d) for d in picked}
            for n in range(max(0, cycle_index(s, today)), cycle_index(s, days[-1]) + 1):
                if n not in planned_cycles:
                    window |= {d for d in candidate_days(s, n) if d >= today}
        blocked = self.engine.blackout_dates()

        def near(d):
            return any(abs((d - p).days) == 1 for p in picked)

        state = {}
        for d in days:
            n = len(others.get(d, []))
            if d < today:
                state[d] = "past"
            elif d in blocked:
                state[d] = "blocked"
            elif n >= self.BUSY_FROM:
                state[d] = "busy"
            else:
                state[d] = "free"
        # «советуем»: in a week with nothing picked yet, the free day with the fewest other publications
        for w in range(6):
            week = days[w * 7:w * 7 + 7]
            if any(d in picked for d in week):
                continue
            cand = [d for d in week if state[d] == "free" and not near(d)]
            if cand:
                best = min(cand, key=lambda d: (len(others.get(d, [])), abs(d.weekday() - 3)))
                state[best] = "advised"
        faces = {i: face(c) for i, c in chans.items()}
        cells = []
        draft = getattr(self, "_spread", None) or []
        draft_from = {rid for rid, _ in draft}
        draft_to = [(rid, self.repo.run(rid).channel_id, t) for rid, t in draft
                    if self.repo.run(rid) and self.repo.run(rid).channel_id in chans]
        for d in days:
            items = [{"id": r.id, "time": dt_parse(r.planned_at).strftime("%H:%M"), "channel": chans[r.channel_id].title,
                      "mine": r.channel_id in mine_ids, "status": r.status, "ghost": r.id in draft_from,
                      **faces[r.channel_id]}
                     for r in sorted(mine.get(d, []) + others.get(d, []), key=lambda r: r.planned_at)]
            cells.append({"draft": [{"time": t.strftime("%H:%M"), "channel": chans[cid].title, **faces[cid]}
                                    for rid, cid, t in draft_to if t.date() == d],
                          "day": d.day, "date": d.isoformat(), "inMonth": d.month == first.month, "today": d == today,
                          "state": state[d], "picked": d in picked, "window": d in window and d not in picked,
                          "time": t_str(s.date_times[d]) if s.day_mode == "dates" and s.per_day_time and d in s.date_times else "",
                          "others": len(others.get(d, [])),
                          "mine": len(mine.get(d, [])), "items": items})
        self._plan_calendar = {
            "title": f"{self.t('months').split(',')[first.month - 1]} {first.year}",
            "cells": cells, "picked": len([d for d in picked if d >= today]),
            "canPick": True, "datesMode": s.day_mode == "dates",
        }
        self.planCalendarChanged.emit()

    @Slot(str, str)
    def pickDay(self, iso, mod):
        """Click on a day: plain — only this day; ctrl — add/remove it; shift — every day from the last click."""
        cid, s = self._sched_target()
        d = date.fromisoformat(iso)
        today = date.today()
        blocked = self.engine.blackout_dates()
        if d < today or d in blocked:
            return
        s = s.copy()
        if s.day_mode != "dates":
            s.dates = frozenset(self._target_days(cid))
            s.day_mode = "dates"
        cur = set(s.dates)
        if mod == "shift" and self._pick_anchor:
            a, b = sorted((self._pick_anchor, d))
            cur |= {a + timedelta(days=i) for i in range((b - a).days + 1)
                    if a + timedelta(days=i) >= today and a + timedelta(days=i) not in blocked}
        elif mod == "ctrl":
            cur ^= {d}
        else:
            cur = {x for x in cur if x < today} | {d}
        self._pick_anchor = d
        s.dates = frozenset(cur)
        s.cycle_start = min(cur | {today})
        self.engine.set_schedule(cid, s)
        self.refresh_all()

    @Slot()
    def clearPickedDays(self):
        cid, s = self._sched_target()
        s = s.copy()
        s.dates = frozenset(d for d in s.dates if d < date.today())
        self.engine.set_schedule(cid, s)
        self.refresh_all()
