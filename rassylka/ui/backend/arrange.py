"""Journal, calendar and the week grid editing the queue: a time by hand, another day, trading places, skipping and
«Раскидать автоматически» as a draft (the draft is only shown until «Применить»)."""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta

from PySide6.QtCore import Property, QUrl, Slot

from ... import posting, spin
from ...db import dt_parse, t_parse
from ...gateway.base import MediaFile
from ...textfmt import to_plain
from .common import Signals, face, file_url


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
        today = self.engine.now().date()
        days = {cur.date()} | (set(today + timedelta(days=i) for i in range(6)) if r.extra
                               else set(self.engine.schedule_days(ch, today - timedelta(days=1), 6)))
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

    # ------------------------------------------------------------------ one-off posts («Добавить пост»)
    @Slot(int, result="QVariantList")
    def postChoices(self, cid):
        """What a one-off post to this chat can say: the next variant in turn (-1), one of them, a new text (-2)."""
        texts = self.content.send_variants(cid) if cid else []
        names = self.content.variant_names(cid if cid and self.repo.channel(cid).text_override is not None else None)
        out = [{"key": -1, "label": self.t("post_in_turn"), "text": ""}] if len(texts) > 1 else []
        for i, t in enumerate(texts):
            name = names[i] if i < len(names) and names[i] else self.t("variant_n", i + 1)
            files = self.content.attachments_for(cid, i)[0]
            out.append({"key": i, "label": name, "text": to_plain(t).strip()[:400],
                        "files": self.plural("tpl_files", len(files)) if files else ""})
        return out + [{"key": -2, "label": self.t("post_new_text"), "text": ""}]

    @Slot(int, int, result="QVariantMap")
    def postDraft(self, cid, run_id):
        """What the dialog starts from: a new post (in an hour) or the one being changed."""
        chats = [{"id": c.id, "title": c.title, **face(c)} for c in self.repo.channels() if c.enabled]
        r = self.repo.run(run_id) if run_id else None
        now = self.engine.now()
        t = dt_parse(r.planned_at) if r else (now + timedelta(minutes=60)).replace(second=0, microsecond=0)
        if not r:
            t += timedelta(minutes=-t.minute % 5)
        if r:
            cid = r.channel_id
        elif cid not in [c["id"] for c in chats]:
            cid = chats[0]["id"] if chats else 0
        kind = -1 if r is None or (r.own_text is None and r.want_variant is None) else (
            -2 if r.own_text is not None else r.want_variant)
        files = [self._post_file(a.file_path, a.name) for a in self.repo.attachments("run", r.id)] if r else []
        return {"runId": r.id if r else 0, "chats": chats, "cid": cid, "date": t.date().isoformat(),
                "time": t.strftime("%H:%M"), "choice": kind, "text": (r.own_text or "") if r else "", "files": files}

    @staticmethod
    def _post_file(path, name=""):
        return {"path": path, "url": file_url(path), "name": name or os.path.basename(path), "kind": posting.classify(path)}

    @Slot("QVariantList", result="QVariantList")
    def pickedFiles(self, urls):
        """Files chosen in a dialog or dropped: what the tiles show."""
        paths = [u.toLocalFile() if isinstance(u, QUrl) else QUrl(u).toLocalFile() if str(u).startswith("file:")
                 else str(u) for u in urls]
        return [self._post_file(p) for p in paths if p and os.path.isfile(p)]

    @Slot(int, int, str, str, int, str, "QVariantList", result=str)
    def savePost(self, run_id, cid, day_iso, hhmm, choice, text, files):
        """Adds a one-off post (run_id 0) or changes one. Returns what is wrong, "" when it is saved."""
        try:
            when = datetime.combine(date.fromisoformat(day_iso), t_parse(hhmm))
        except (ValueError, AttributeError):
            return self.t("arr_bad_time")
        own = text if choice == -2 else None
        paths = [str(p) for p in files] if choice == -2 else []
        if own is not None:
            rows = [MediaFile(p, posting.classify(p), os.path.basename(p), 0) for p in paths]
            post = posting.Post(spin.longest(own), rows, self.content.effective_post(cid).caption_mode)
            n, lim, ok = posting.check(post, self.engine.premium)
            if not ok:
                return self.t("post_empty") if n <= lim else self.t("post_too_long", n, lim)
        variant = choice if choice >= 0 else None
        if run_id:
            code = self.engine.edit_post(run_id, when, variant, own)
        else:
            run_id, code = self.engine.add_post(cid, when, variant, own)
        if code:
            return self.t({"past": "arr_past", "off": "post_chat_off"}.get(code, "arr_gone"))
        self.content.set_run_files(run_id, paths)
        self.toast.emit(self.t("post_saved", self._run_name(run_id), self._when_long(when)), "info")
        self.refresh_all()
        return ""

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
                items.append({"runId": rid, "cid": ch.id, "channel": ch.title, **face(ch),
                              "fromDate": was.date().isoformat(), "fromTime": was.strftime("%H:%M"),
                              "fromIso": was.isoformat(timespec="minutes"), "toIso": when.isoformat(timespec="minutes"),
                              "toDate": when.date().isoformat(), "toTime": when.strftime("%H:%M"),
                              "fromText": self._when_long(was), "toText": self._when_long(when)})
        return {"active": bool(d), "count": len(items), "items": items,
                "title": self.plural("spread_title", len(items)) if items else "",
                "canRevert": self.engine.can_revert_moves()}

    @Property("QVariantMap", notify=Signals.spreadChanged)
    def spread(self):
        return self._spread_state()

    def _show_month_of(self, items):
        """The month where the posts go, when none of the new days is on the page of the calendar."""
        days = sorted(i["toDate"] for i in items)
        shown = {c["date"] for c in self._plan_calendar.get("cells", [])}
        if days and not shown.intersection(days):
            self._plan_month = date.fromisoformat(days[0]).replace(day=1)

    def _spread_emit(self):
        self.spreadChanged.emit()
        self.refresh_plan_calendar()

    @Slot()
    def startSpread(self):
        moves, err = self.engine.plan_spread()
        if err or not moves:
            self._spread = None
            self.toast.emit(self.t({"nothing": "spread_nothing", "single": "spread_single", "no_days": "spread_no_days"}
                                   .get(err, "spread_same")), "info")
            self._spread_emit()
            return
        self._spread = moves
        items = self._spread_state()["items"]
        self._show_month_of(items)
        self._spread_emit()
        self.runsMoved.emit(items)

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
        before = {r.id: r.planned_at for r in self.repo.active_runs()}
        n = self.engine.revert_moves()
        self.toast.emit(self.t("spread_reverted", n) if n else self.t("spread_nothing_to_revert"), "info")
        self.refresh_all()
        self._spread_emit()
        # back they fly
        items = []
        for r in self.repo.active_runs():
            if before.get(r.id) not in (None, r.planned_at) and (ch := self.repo.channel(r.channel_id)):
                a, b = dt_parse(before[r.id]), dt_parse(r.planned_at)
                items.append({"runId": r.id, "cid": ch.id, "channel": ch.title, **face(ch),
                              "fromDate": a.date().isoformat(), "fromTime": a.strftime("%H:%M"),
                              "toDate": b.date().isoformat(), "toTime": b.strftime("%H:%M")})
        if items:
            self.runsMoved.emit(items)
