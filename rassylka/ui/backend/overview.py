"""The «Обзор» screen: what goes out next, the last 30 days, the queue and what needs attention."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Property

from ... import stats as stats_mod
from ...db import dt_parse
from ...strings import LANGS
from .common import Signals, color_for, file_url, initials


class OverviewPart(Signals):
    def _what(self, ch, var) -> str:
        own = self.content.has_own(ch.id)
        v = self.t("variant_n_lower", var + 1) if var is not None else ""
        return " · ".join(x for x in (self.t("label_own" if own else "label_shared"), v) if x)

    def _queue(self, limit: int = 8) -> tuple[list, dict | None]:
        chans = {c.id: c for c in self.repo.channels()}
        active = [r for r in self.repo.active_runs() if r.channel_id in chans]
        nxt: dict = {}
        for cid in {r.channel_id for r in active}:
            mine = sorted((r for r in active if r.channel_id == cid), key=lambda r: r.planned_at)
            seq = self.content.upcoming_variants(cid, len(mine))
            if seq:
                nxt.update({r.id: v for r, v in zip(mine, seq)})
        today = self.engine.now().date()
        groups: list[dict] = []
        first = None
        ordered = self._held(sorted(active, key=lambda r: r.planned_at), lambda r: r.id)
        for r in ordered[:limit]:
            ch, t = chans[r.channel_id], dt_parse(r.planned_at)
            item = {"runId": r.id, "cid": ch.id, "time": t.strftime("%H:%M"), "channel": ch.title,
                    "initials": initials(ch.title), "color": color_for(ch.tg_peer_id), "avatar": file_url(ch.avatar_path),
                    "what": self._what(ch, nxt.get(r.id)), "rel": self._countdown(t), "when": self._when_long(t),
                    "status": r.status, "canDice": self.engine.can_reroll_run(r)}
            label = self._when_long(t).split(" · ")[0]
            if t.date() - today > timedelta(days=1):
                label = self._when_long(t).split(" · ")[0]
            if not groups or groups[-1]["label"] != label:
                groups.append({"label": label, "items": []})
            groups[-1]["items"].append(item)
            if first is None:
                first = item
        return groups, first

    def _attention(self) -> list:
        out = []
        chans = self.repo.channels()
        if not self.repo.get_bool("bot_enabled"):
            out.append({"kind": "warn", "title": self.t("ov_att_off"), "text": self.t("ov_att_off_t"),
                        "acts": [{"label": self.t("ov_att_off_do"), "key": "bot-on"}]})
        n_err = self.repo.unseen_errors()
        if n_err:
            out.append({"kind": "error", "title": self.plural("ov_att_err", n_err), "text": self.t("ov_att_err_t"),
                        "acts": [{"label": self.t("ov_att_err_do"), "key": "journal-problems"}]})
        for ch in chans:
            if not ch.enabled and ch.disabled_reason:
                code = ch.disabled_reason
                why = self.t(f"why_{code}") if f"why_{code}" in LANGS["ru"] else self._err_text(code)
                out.append({"kind": "error", "title": self.t("ov_att_chat_off", ch.title), "text": why,
                            "acts": [{"label": self.t("ov_att_chat_do"), "key": f"chat:{ch.id}"}]})
        w = self.engine.plan_warning
        if w and w.get("code") == "window_full":
            out.append({"kind": "warn", "title": self.t("ov_att_window"), "text": self.t("ov_att_window_t", w.get("count", 0)),
                        "acts": [{"label": self.t("ov_att_window_do"), "key": "schedule"}]})
        if not any(c.enabled for c in chans):
            out.append({"kind": "info", "title": self.t("ov_att_nochats"), "text": self.t("ov_att_nochats_t"),
                        "acts": [{"label": self.t("add_channels"), "key": "add-chats"}]})
        return out[:4]

    @Property("QVariantMap", notify=Signals.overviewChanged)
    def overview(self):
        now = self.engine.now()
        st = stats_mod.compute(self.repo, now, "30", None)
        t = st["totals"]
        days = st["byDay"]
        # five columns of a week each, the last one ends today
        bars = []
        for i in range(5):
            chunk = days[len(days) - 7 * (5 - i): len(days) - 7 * (4 - i)] if len(days) >= 7 * (5 - i) else []
            sent, err = sum(d["sent"] for d in chunk), sum(d["errors"] for d in chunk)
            lab = date.fromisoformat(chunk[0]["date"]).strftime("%d.%m") if chunk else ""
            bars.append({"label": lab, "sent": sent, "errors": err})
        top = max([b["sent"] + b["errors"] for b in bars] + [1])
        for b in bars:
            b["frac"] = (b["sent"] + b["errors"]) / top
            b["errFrac"] = b["errors"] / top
        chans = sorted((c for c in st["byChat"] if c["avgViews"]), key=lambda c: -c["avgViews"])[:3]
        mx = max([c["avgViews"] for c in chans] + [1])
        groups, first = self._queue()
        # while times are being edited the card keeps the publication it shows
        r = self.engine.next_publication() if self.repo.get_bool("bot_enabled") and self._hold is None else None
        nxt = None
        if first and r is not None:
            nxt = next((i for g in groups for i in g["items"] if i["runId"] == r.id), first)
        elif first:
            nxt = first
        return {
            "next": nxt or {}, "hasNext": nxt is not None,
            "botOn": self.repo.get_bool("bot_enabled"),
            "sent": t["sent"], "errors": t["errors"], "skipped": t["skipped"], "views": t["views"],
            "okText": f'{t["rate"]} %' if t["rate"] is not None else "—",
            "sentText": self.plural("ov_posts", t["sent"]),
            "bars": bars,
            "topChats": [{"name": c["title"], "views": c["avgViews"], "frac": c["avgViews"] / mx} for c in chans],
            "queue": groups, "attention": self._attention(),
        }
