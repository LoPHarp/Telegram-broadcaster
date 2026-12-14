"""Journal, calendar and the week grid editing the queue: a time by hand, another day, trading places, skipping and
«Раскидать автоматически» as a draft (the draft is only shown until «Применить»)."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from PySide6.QtCore import Property, Slot

from ...db import dt_parse, t_parse
from .common import Signals, initials


class ArrangePart(Signals):
    def _run_name(self, run_id) -> str:
        r = self.repo.run(run_id)
        ch = self.repo.channel(r.channel_id) if r else None
        return ch.title if ch else ""

    def _arrange_done(self, code, ok_text=""):
        """Toast for the outcome of an edit; code is what Engine.* returned."""
        if code:
            self.toast.emit(self.t({"gone": "arr_gone", "past": "arr_past", "none": "arr_none_day"}.get(code, "arr_gone")),
                            "error")
        elif ok_text:
            self.toast.emit(ok_text, "info")
        self.refresh_all()
        return not code

    @Slot(int, str, result=bool)
    def moveRun(self, run_id, iso):
        """iso: «YYYY-MM-DDTHH:MM»."""
        try:
            when = datetime.fromisoformat(iso)
        except ValueError:
            return False
        name = self._run_name(run_id)
        code = self.engine.move_run(run_id, when)
        return self._arrange_done(code, self.t("arr_moved", name, self._when_long(when)) if not code else "")

    @Slot(int, int, result=bool)
    def shiftRun(self, run_id, minutes):
        return self._arrange_done(self.engine.shift_run(run_id, int(minutes)))

    @Slot(int, str, result=bool)
    def setRunTime(self, run_id, text):
        try:
            t = t_parse(text.strip().replace(".", ":").replace(",", ":"))
        except (ValueError, AttributeError):
            self.toast.emit(self.t("arr_bad_time"), "error")
            self.refresh_all()
            return False
        return self._arrange_done(self.engine.set_run_time(run_id, t))

    @Slot(int, result=bool)
    def rerollRun(self, run_id):
        """The dice of one publication: another random time on the same day, the others stay."""
        code = self.engine.reroll_run(run_id)
        if code in ("fixed", "full"):
            self.toast.emit(self.t("arr_dice_fixed" if code == "fixed" else "arr_dice_full"), "info")
            return False
        r = self.repo.run(run_id)
        ok = "" if code else self.t("arr_moved", self._run_name(run_id), self._when_long(dt_parse(r.planned_at)))
        return self._arrange_done(code, ok)

    @Slot(int, int, result=bool)
    def stepRunDay(self, run_id, direction):
        before = self.repo.run(run_id)
        code = self.engine.step_run_day(run_id, direction)
        if code == "none" and direction < 0:
            self.toast.emit(self.t("arr_none_day_back"), "error")
            self.refresh_all()
            return False
        note = ""
        if not code and before:
            now = dt_parse(self.repo.run(run_id).planned_at)
            if abs((now.date() - dt_parse(before.planned_at).date()).days) > 1:
                # a jump over several days needs a reason, or it looks like a fault
                ch = self.repo.channel(before.channel_id)
                note = self.t("arr_jump", self._when_long(now).split(" · ")[0], self._days_rule(ch))
        return self._arrange_done(code, note)

    @Slot(int, int, result=bool)
    def swapRuns(self, a, b):
        na, nb = self._run_name(a), self._run_name(b)
        code = self.engine.swap_runs(a, b)
        return self._arrange_done(code, self.t("arr_swapped", na, nb) if not code else "")

    @Slot(int, result=bool)
    def skipRun(self, run_id):
        name = self._run_name(run_id)
        code = self.engine.skip_run(run_id)
        return self._arrange_done(code, self.t("arr_skipped", name) if not code else "")

    @Slot(int, result="QVariantList")
    def runDays(self, run_id):
        """The nearest days of the schedule for a publication (chips «куда перенести»), including its own day."""
        r = self.repo.run(run_id)
        ch = self.repo.channel(r.channel_id) if r else None
        if not r or not ch:
            return []
        cur = dt_parse(r.planned_at)
        days = {cur.date()} | set(self.engine.schedule_days(ch, self.engine.now().date() - timedelta(days=1), 6))
        wd = self.t("wd_short").split(",")
        return [{"iso": d.isoformat(), "wd": wd[d.weekday()], "num": d.day, "cur": d == cur.date(),
                 "title": self._when_long(datetime.combine(d, cur.time()))}
                for d in sorted(days)[:7]]

    @Slot(int, str, result=bool)
    def moveRunToDay(self, run_id, day_iso):
        r = self.repo.run(run_id)
        if not r:
            return False
        cur = dt_parse(r.planned_at)
        d = date.fromisoformat(day_iso)
        return self.moveRun(run_id, datetime.combine(d, cur.time()).isoformat(timespec="minutes"))

    # ------------------------------------------------------------------ «Раскидать автоматически»
    def _spread_state(self) -> dict:
        d = getattr(self, "_spread", None)
        items = []
        if d:
            for rid, when in d:
                r = self.repo.run(rid)
                ch = self.repo.channel(r.channel_id) if r else None
                if not ch:
                    continue
                was = dt_parse(r.planned_at)
                items.append({"runId": rid, "cid": ch.id, "channel": ch.title, "initials": initials(ch.title),
                              "fromIso": was.isoformat(timespec="minutes"), "toIso": when.isoformat(timespec="minutes"),
                              "toDate": when.date().isoformat(), "toTime": when.strftime("%H:%M"),
                              "fromText": self._when_long(was), "toText": self._when_long(when)})
        return {"active": bool(d), "count": len(items), "items": items,
                "title": self.plural("spread_title", len(items)) if items else "",
                "canRevert": self.engine.can_revert_moves()}

    @Property("QVariantMap", notify=Signals.spreadChanged)
    def spread(self):
        return self._spread_state()

    def _spread_emit(self):
        self.spreadChanged.emit()
        self.refresh_plan_calendar()

    @Slot()
    def startSpread(self):
        moves, err = self.engine.plan_spread()
        if err or not moves:
            self._spread = None
            self.toast.emit(self.t("spread_nothing" if err == "nothing" else "spread_no_days" if err else "spread_same"),
                            "info")
        else:
            self._spread = moves
            self.toast.emit(self.t("spread_proposed"), "info")
        self._spread_emit()

    @Slot()
    def cancelSpread(self):
        if getattr(self, "_spread", None):
            self.toast.emit(self.t("spread_cancelled"), "info")
        self._spread = None
        self._spread_emit()

    @Slot()
    def applySpread(self):
        n = self.engine.apply_moves(getattr(self, "_spread", None) or [])
        self._spread = None
        if n:
            self.toast.emit(self.plural("spread_applied", n), "info")
        self.refresh_all()
        self._spread_emit()

    @Slot()
    def revertSpread(self):
        n = self.engine.revert_moves()
        self.toast.emit(self.t("spread_reverted", n) if n else self.t("spread_nothing_to_revert"), "info")
        self.refresh_all()
        self._spread_emit()
