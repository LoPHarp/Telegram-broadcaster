"""The journal (planned and finished), CSV export, «Опубликовать сейчас», statistics."""
from __future__ import annotations

import os
from datetime import date, timedelta

from PySide6.QtCore import Property, QUrl, Slot
from PySide6.QtGui import QDesktopServices

from ... import stats as stats_mod
from ...db import dt_parse
from ...textfmt import to_plain
from .common import Signals, color_for, face, file_url, initials


class JournalPart(Signals):
    # ------------------------------------------------------------------ journal (п.3.3)
    @Slot(int)
    def setJournalChannel(self, cid):
        self._j_channel = cid
        self.refresh_journal()

    @Slot(str)
    def setJournalStatus(self, st):
        self._j_status = st
        self.refresh_journal()

    # "QVariant", not "QVariantList": QML then keeps a copy; a typed list is read again from here for every element
    # looked at, which froze the window for a second with hundreds of chats
    @Property("QVariant", notify=Signals.journalChanged)
    def journalChannels(self):
        return [{"id": 0, "title": self.t("all_channels")}] + [{"id": c.id, "title": c.title, **face(c)}
                                                               for c in self.repo.channels()]

    @Property("QVariant", notify=Signals.journalChanged)
    def journalStatuses(self):
        return [{"id": k, "title": self.t(t)} for k, t in (("", "all_statuses"), ("planned", "st_planned"),
                ("rescheduled", "st_rescheduled"), ("sent", "st_sent"), ("sent_late", "st_sent_late"),
                ("error", "st_error"), ("skipped", "st_skipped"))]

    # which filter is in force: every journal (dock, page, window) shows it, whichever of them it was picked in
    @Property(int, notify=Signals.journalChanged)
    def journalChannelIndex(self):
        ids = [x["id"] for x in self.journalChannels]
        return ids.index(self._j_channel) if self._j_channel in ids else 0

    @Property(int, notify=Signals.journalChanged)
    def journalStatusIndex(self):
        ids = [x["id"] for x in self.journalStatuses]
        return ids.index(self._j_status) if self._j_status in ids else 0

    @Property("QVariant", notify=Signals.journalChanged)
    def recentHistory(self):
        return self.history.items()[:3]

    @Slot()
    def markErrorsSeen(self):
        self.repo.mark_errors_seen()
        self.stateChanged.emit()

    def _row_base(self, r, ch):
        return {"id": r.id, "cid": ch.id, "channel": ch.title, "avatar": file_url(ch.avatar_path),
                "initials": initials(ch.title), "color": color_for(ch.tg_peer_id)}

    @staticmethod
    def _done_status(r) -> str:
        return "sent_late" if r.status == "sent" and r.original_planned_at and r.note != "send_now" else r.status

    def _done_texts(self, r, n_variants: int = 1, views: bool = True) -> tuple[str, list[str]]:
        """What went wrong (or why skipped) and the small extras of a finished publication."""
        err = self._err_text(r.error, r.error_arg, r.note) if r.status == "error" else ""
        if r.status == "sent" and r.note == "delete_failed":
            err = self.t("err_delete_failed")
        if r.status == "skipped":
            err = self.t({"missed_too_close": "note_missed_too_close", "limit_skip": "note_limit_skip", "chat_off": "note_chat_off",
                          "blocked_skip": "note_blocked_skip",
                          "manual": "note_manual_skip"}.get(r.note or "", "note_missed_skip"))
        extra = [self.t("one_off_own" if r.own_text is not None else "one_off")] if r.extra else []
        if r.status == "sent" and r.views is not None and views:
            extra.append(self.plural("views", r.views))
        if r.status == "sent" and r.variant is not None and n_variants > 1:
            extra.append(self.t("variant_short", r.variant + 1))
        if r.status == "sent" and r.note == "send_now":
            extra.append(self.t("note_sent_now"))
        if r.status == "error" and r.note == "partial":
            extra.append(self.t("note_partial"))
        if r.status == "error" and r.error_detail and r.error != "unknown":
            extra.append(r.error_detail)
        return err, extra

    def journal_table(self) -> list[list]:
        """The whole journal (planned and finished, newest first) as rows for a spreadsheet."""
        chans = {c.id: c for c in self.repo.channels()}
        head = [self.t(k) for k in ("csv_planned", "csv_sent", "csv_chat", "csv_kind", "csv_status", "csv_variant",
                                     "csv_views", "csv_link", "csv_details")]
        rows = []
        for r in self.repo.q("SELECT * FROM run ORDER BY COALESCE(sent_at, planned_at) DESC"):
            ch = chans.get(r.channel_id)
            if not ch:
                continue
            active = r.status in ("planned", "rescheduled")
            st = r.status if active else self._done_status(r)
            err, extra = ("", []) if active else self._done_texts(r, 1, views=False)  # own columns for those
            rows.append([
                dt_parse(r.original_planned_at or r.planned_at).strftime("%d.%m.%Y %H:%M"),
                dt_parse(r.sent_at).strftime("%d.%m.%Y %H:%M") if r.sent_at else "",
                ch.title, self.t("kind_channel" if ch.kind == "channel" else "kind_group"), self.t(f"st_{st}"),
                r.variant + 1 if r.variant is not None and r.status == "sent" else "",
                r.views if r.views is not None else "", r.link or "", " · ".join(x for x in [err] + extra if x),
            ])
        return [head] + rows

    @Slot("QVariant")
    def exportJournal(self, url):
        """Файл → Выгрузить журнал в CSV: «;» and UTF-8 with BOM, so Excel opens it with Cyrillic and columns."""
        import csv
        path = self._local(url)
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f, delimiter=";").writerows(self.journal_table())
            self.toast.emit(self.t("csv_done", os.path.basename(path)), "info")
        except OSError as e:
            self.toast.emit(str(e), "error")

    def _days_rule(self, ch) -> str:
        """Which days the chat's schedule allows, in short: the answer to «why did the day jump a week?»."""
        s = self.engine.schedule_for(ch)
        if s.day_mode == "weekdays":
            wd = self.t("wd_abbr").split(",")
            return self.t("jr_rule_weekdays", ", ".join(wd[d] for d in sorted(s.weekdays)))
        if s.day_mode == "dates":
            return self.t("jr_rule_dates")
        if s.day_mode == "random_last_k":
            return self.t("jr_rule_last_k", s.period_days, s.last_k_days)
        return self.t("jr_rule_fixed", s.period_days)

    def refresh_journal(self):
        chans = {c.id: c for c in self.repo.channels()}
        if self._j_channel not in chans:
            self._j_channel = 0  # the chat of the filter was removed
        detailed = self.mode == "detailed"
        up, hist, probs = [], [], []
        active = list(self.repo.active_runs())
        # which variant each upcoming post gets (in-turn order): the chat's posts in time order
        nxt: dict[int, int] = {}
        for cid in {r.channel_id for r in active if r.channel_id in chans}:
            nxt.update(self.content.variant_plan(cid, [r for r in active if r.channel_id == cid]))
        for r in active:
            ch = chans.get(r.channel_id)
            if not ch or (self._j_channel and r.channel_id != self._j_channel):
                continue
            if self._j_status and self._j_status != r.status:
                continue
            t = dt_parse(r.planned_at)
            note = ""
            if r.note == "flood_wait":
                note = self.t("err_flood_wait", r.error_arg)
            elif r.note == "slow_mode":
                note = self.t("err_slow_mode", r.error_arg)
            elif r.note == "network_retry":
                note = self.t("err_network_retry")
            elif r.note == "missed":
                note = self.t("note_missed")
            elif r.note == "daily_limit":
                note = self.t("note_daily_limit")
            elif r.note == "blocked_day":
                note = self.t("note_blocked_day")
            elif r.note == "send_now":
                note = self.t("note_send_now")
            own = detailed and self.content.has_own(ch.id)
            var = self.t("variant_n_lower", nxt[r.id] + 1) if r.id in nxt else ""
            what = (self.t("one_off_own"),) if r.own_text is not None else (
                self.t("one_off") if r.extra else "", self.t("label_own" if own else "label_shared"), var)
            details = " · ".join(x for x in (self._countdown(t), *what, note) if x)
            up.append({**self._row_base(r, ch), "when": self._when_long(t), "date": t.strftime("%d.%m %H:%M"),
                       "countdown": self._countdown(t), "status": r.status, "statusText": self.t(f"st_{r.status}"),
                       "note": note, "details": details, "iso": t.isoformat(timespec="minutes"),
                       "time": t.strftime("%H:%M"), "dayIso": t.date().isoformat(),
                       "dayText": self._when_long(t).split(" · ")[0], "rule": "" if r.extra else self._days_rule(ch),
                       "canDice": self.engine.can_reroll_run(r), "oneOff": bool(r.extra)})
        done = self.repo.q("SELECT * FROM run WHERE status IN ('sent','error','skipped')"
                           " ORDER BY COALESCE(sent_at, planned_at) DESC LIMIT 300")
        nvar = {c.id: len(self.content.send_variants(c.id)) for c in chans.values()}
        for r in done:
            ch = chans.get(r.channel_id)
            if not ch or (self._j_channel and r.channel_id != self._j_channel):
                continue
            st = self._done_status(r)
            if self._j_status and self._j_status != st and not (self._j_status == "sent" and st == "sent_late"):
                continue
            t = dt_parse(r.sent_at or r.planned_at)
            err, extra = self._done_texts(r, nvar.get(r.channel_id, 1))
            row = {**self._row_base(r, ch), "iso": t.isoformat(timespec="minutes"),
                   "when": self._when_long(t), "date": t.strftime("%d.%m %H:%M"),
                   "status": st, "statusText": self.t(f"st_{st}"), "errorText": err, "link": r.link or "",
                   "details": " · ".join(x for x in [err] + extra if x)}
            hist.append(row)
            if st == "error":
                probs.append(row)
        if self._j_status and self._j_status != "error":
            probs = []
        self.upcoming.set_items(self._held(up, lambda x: x["id"]))
        groups = self._queue()[0]
        self.queue.set_items([{**i, "id": i["runId"], "label": g["label"]} for g in groups for i in g["items"]])
        self.history.set_items(hist)
        self.problems.set_items(probs)
        self.journalChanged.emit()
        self.overviewChanged.emit()

    def _chat_fields(self, cid):
        ch = self.repo.channel(cid)
        if not ch:
            return {"channel": "", "avatar": "", "initials": "?", "color": "#4A5568"}
        return {"channel": ch.title, "avatar": file_url(ch.avatar_path), "initials": initials(ch.title),
                "color": color_for(ch.tg_peer_id)}

    def _done_item(self, r, cid, nvar):
        t = dt_parse(r.sent_at or r.planned_at)
        st = self._done_status(r)
        err, extra = self._done_texts(r, nvar, views=False)
        return {"id": r.id, "cid": cid, "future": False, "iso": t.isoformat(timespec="minutes"),
                "dayIso": t.date().isoformat(), "time": t.strftime("%H:%M"), "when": self._when_long(t),
                "status": st, "statusText": self.t(f"st_{st}"), "errorText": err, "link": r.link or "",
                "views": r.views if r.views is not None else -1,
                "viewsText": self.plural("views", r.views) if r.views is not None else "",
                "variant": (r.variant if r.variant is not None else 0), "extra": " · ".join(extra),
                "oneOff": bool(r.extra), "ownText": r.own_text is not None,
                "details": " · ".join(x for x in [err] + extra if x), **self._chat_fields(cid)}

    def _future_item(self, r, cid, variant):
        t = dt_parse(r.planned_at)
        return {"id": r.id, "cid": cid, "future": True, "iso": t.isoformat(timespec="minutes"),
                "dayIso": t.date().isoformat(), "time": t.strftime("%H:%M"), "when": self._when_long(t),
                "status": r.status, "statusText": self.t(f"st_{r.status}"), "errorText": "", "link": "",
                "views": -1, "viewsText": "", "variant": variant if variant is not None else 0, "extra": "",
                "oneOff": bool(r.extra), "ownText": r.own_text is not None,
                "countdown": self._countdown(t), "details": self._countdown(t), "canDice": self.engine.can_reroll_run(r),
                **self._chat_fields(cid)}

    @Slot(int, int, result="QVariantList")
    def chatRuns(self, cid, limit):
        """The latest publications of one chat, oldest first: the finished ones and then the planned ones (the
        chat's page of a layout: history and queue)."""
        ch = self.repo.channel(cid)
        if not ch:
            return []
        nvar = len(self.content.send_variants(cid))
        done = list(self.repo.q("SELECT * FROM run WHERE channel_id=? AND status IN ('sent','error','skipped')"
                                " ORDER BY COALESCE(sent_at, planned_at) DESC LIMIT ?", cid, max(1, limit)))[::-1]
        active = sorted(self.repo.active_runs(cid), key=lambda r: r.planned_at)
        seq = self.content.variant_plan(cid, active)
        texts = self.content.send_variants(cid)
        out = [self._done_item(r, cid, nvar) for r in done]
        for r in active:
            out.append(self._future_item(r, cid, seq.get(r.id)))
        kept = {r.id: r.sent_text if r.sent_text is not None else r.own_text for r in done}
        kept.update({r.id: r.own_text for r in active})
        for o in out:      # the bubble: the text that went out, or the variant as it is now for what is still to go
            v = o["variant"]
            went = kept.get(o["id"])
            text = went if went is not None else texts[v] if 0 <= v < len(texts) else ""
            o["text"] = to_plain(text).strip()[:600]
        return out

    @Slot(int, result="QVariantList")
    def variantTexts(self, cid):
        """The texts of the variants a chat (0 = the general text) posts, as plain text: the bubbles of the Messenger layout."""
        texts = self.content.send_variants(cid) if cid else self.content.variants(None)[0]
        return [{"index": i, "text": to_plain(t).strip()[:600]} for i, t in enumerate(texts)]

    @Slot(str, int, result="QVariantList")
    def periodRuns(self, start_iso, days):
        """Every publication of every chat in [start, start + days): finished and planned (the week grid of the Planner)."""
        try:
            d0 = date.fromisoformat(start_iso)
        except ValueError:
            return []
        lo, hi = d0.isoformat(), (d0 + timedelta(days=max(1, days))).isoformat()
        out = []
        for ch in self.repo.channels():
            nvar = len(self.content.send_variants(ch.id))
            for r in self.repo.q("SELECT * FROM run WHERE channel_id=? AND status IN ('sent','error','skipped')"
                                 " AND COALESCE(sent_at, planned_at) >= ? AND COALESCE(sent_at, planned_at) < ?"
                                 " ORDER BY COALESCE(sent_at, planned_at)", ch.id, lo, hi):
                out.append(self._done_item(r, ch.id, nvar))
            active = sorted(self.repo.active_runs(ch.id), key=lambda r: r.planned_at)
            seq = self.content.variant_plan(ch.id, active)
            for r in active:
                if lo <= r.planned_at < hi:
                    out.append(self._future_item(r, ch.id, seq.get(r.id)))
        return out

    @Slot(str)
    def openLink(self, url):
        if url:
            QDesktopServices.openUrl(QUrl(url))

    # ------------------------------------------------------------------ «Опубликовать сейчас»
    @Slot(int)
    def sendNow(self, run_id):
        lim = self.engine.daily_limit()
        if lim and self.engine.sent_on(self.engine.now().date()) >= lim:
            # the engine would move it to another day: say so instead, and leave the post where it was
            self.toast.emit(self.t("send_now_limit", lim), "error")
        elif self.engine.send_now(run_id):
            self.toast.emit(self.t("send_now_queued" if self.engine.enabled else "send_now_off"), "info")
        self.refresh_all()

    # ------------------------------------------------------------------ статистика
    @Property("QVariantMap", notify=Signals.statsChanged)
    def stats(self):
        return self._report

    @Slot(str)
    def setStatsPeriod(self, period):
        if period in stats_mod.PERIODS:
            self._stats_period = period
            self.refresh_stats()

    @Slot(int)
    def setStatsChannel(self, cid):
        self._stats_channel = cid if cid and self.repo.channel(cid) else 0
        self.refresh_stats()

    def refresh_stats(self):
        now = self.engine.now()
        s = stats_mod.compute(self.repo, now, self._stats_period, self._stats_channel or None)
        t, p = s["totals"], s["prev"]
        n_days = s["days"]

        def day_label(iso, short=False):
            d = date.fromisoformat(iso)
            return d.strftime("%d.%m") if short else self.t("stats_week_of", d.strftime("%d.%m")) if s["weekly"] \
                else f'{self.t("wd_short").split(",")[d.weekday()]} {d.strftime("%d.%m.%Y")}'

        if p is not None and (t["sent"] or p["sent"]):
            dlt = t["sent"] - p["sent"]
            delta = self.t("stats_same", n_days) if dlt == 0 else self.t("stats_delta", f"{dlt:+d}".replace("-", "−"), n_days)
        else:
            delta = ""
        by_day = [dict(b, label=day_label(b["date"]), short=day_label(b["date"], True)) for b in s["byDay"]]
        problems = [dict(x, reason=self._err_text(x["lastError"], x["lastErrorArg"], x["lastNote"]),
                         when=dt_parse(x["lastAt"]).strftime("%d.%m %H:%M")) for x in s["problems"]]
        top = max(s["hours"])
        tops = [h for h in range(24) if top and s["hours"][h] == top]
        best = tops[0] if len(tops) == 1 and top > 1 else -1  # a tie or single posts say nothing about «when»
        chans = [{"id": 0, "label": self.t("stats_all_chats")}] + [
            {"id": c.id, "label": c.title} for c in self.repo.channels()]
        faces = {c.id: face(c) for c in self.repo.channels()}
        self._report = {
            **s, "byDay": by_day, "byChat": [{**x, **faces[x["id"]]} for x in s["byChat"]], "problems": problems,
            "deltaText": delta, "deltaUp": (t["sent"] - p["sent"]) if p else 0,
            "rateText": f'{t["rate"]} %' if t["rate"] is not None else "—",
            "bestText": self.t("stats_best", f"{best:02d}:00", f"{(best + 1) % 24:02d}:00") if best >= 0 else "",
            "periodText": self.t("stats_range", date.fromisoformat(s["start"]).strftime("%d.%m.%Y"),
                                 date.fromisoformat(s["end"]).strftime("%d.%m.%Y")),
            "channels": chans, "channel": self._stats_channel,
            "channelIndex": next((i for i, c in enumerate(chans) if c["id"] == self._stats_channel), 0),
            "empty": t["sent"] + t["errors"] + t["skipped"] == 0,
        }
        self.statsChanged.emit()
