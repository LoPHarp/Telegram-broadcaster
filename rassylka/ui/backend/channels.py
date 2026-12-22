"""The chat list, the «Добавить чаты» dialog, «Проверить чаты», chats switched off automatically, avatars."""
from __future__ import annotations

import asyncio
import logging
import os
import time as _time
from datetime import datetime

from PySide6.QtCore import Property, Slot

from ... import chatcheck, errors
from ...db import dt_parse
from ...strings import LANGS
from .common import AVATAR_TTL, Signals, color_for, file_url, initials, round_avatar

log = logging.getLogger(__name__)


class ChannelsPart(Signals):
    # ------------------------------------------------------------------ avatars (п.3.2)
    def _avatar_path(self, peer):
        return os.path.join(self.avatars_dir, f"{abs(int(peer))}_sq.png")

    async def _refresh_avatars(self, peers=None):
        targets = peers or [ch.tg_peer_id for ch in self.repo.channels()]
        for peer in targets:
            path = self._avatar_path(peer)
            fresh = os.path.exists(path) and _time.time() - os.path.getmtime(path) < AVATAR_TTL
            if not fresh:
                raw = path[:-7] + ".jpg"
                try:
                    ok = await self.gw.download_avatar(peer, raw) and round_avatar(raw, path)
                except Exception:
                    ok = False
                if not ok:
                    continue
            ch = self.repo.channel_by_peer(peer)
            if ch:
                self.repo.update_channel(ch.id, avatar_path=path, avatar_updated_at=datetime.now().isoformat())
            self.refresh_channels()
            self.refresh_dialog_rows()

    def refresh_channels(self):
        rows = []
        q = self._search.strip().lower()
        detailed = self.repo.get("mode") == "detailed"
        nxt_all = self.engine.next_publication() if self.repo.get_bool("bot_enabled") else None
        all_chs = self.repo.channels()
        for ch in sorted(all_chs, key=lambda c: c.kind == "channel"):
            if q and q not in ch.title.lower():
                continue
            nxt = self.repo.active_runs(ch.id)
            own = bool(detailed and self.content.has_own(ch.id))
            if not ch.enabled:
                next_text = self.t("ch_off")
            elif nxt:
                next_text = self._when_short(dt_parse(nxt[0].planned_at))
            else:
                next_text = self.t("ch_no_plan")
            err = ch.last_status == "error"
            if not ch.enabled and ch.disabled_reason:
                sub, sub_kind = self.t("ch_auto_off", self.why_short(ch.disabled_reason)), "error"
            elif err:
                sub, sub_kind = self.t("ch_send_error"), "error"
            elif not ch.enabled:
                sub, sub_kind = self.t("ch_off"), "off"
            else:
                sub = (self.t("label_own_short" if own else "label_shared_short") + " · " if detailed else "") + next_text
                sub_kind = "next" if nxt_all and nxt and nxt_all.id == nxt[0].id else "normal"
            rows.append({
                "id": ch.id, "title": ch.title, "kind": ch.kind,
                "avatar": file_url(ch.avatar_path), "initials": initials(ch.title), "color": color_for(ch.tg_peer_id),
                "enabled": bool(ch.enabled), "own": own,
                "nextText": next_text, "error": err,
                "errorText": self._err_text(ch.last_error), "members": ch.members or 0,
                "deletePrevious": bool(ch.delete_previous), "sub": sub, "subKind": sub_kind,
                "group": self.t("filter_channels" if ch.kind == "channel" else "filter_groups"),
                "ownSched": self.engine.has_own_schedule(ch),
                "schedText": self.t("sched_own_short" if self.engine.has_own_schedule(ch) else "sched_common_short"),
            })
        self.channels.set_items(rows)
        sel = self.repo.channel(self._selected) if self._selected else None
        self._sel_info = {
            "has": sel is not None, "id": sel.id if sel else 0, "title": sel.title if sel else "",
            "enabled": bool(sel.enabled) if sel else False, "deletePrevious": bool(sel.delete_previous) if sel else False,
            "own": bool(sel and self.content.has_own(sel.id)),
            "avatar": file_url(sel.avatar_path) if sel else "", "initials": initials(sel.title) if sel else "?",
            "color": color_for(sel.tg_peer_id) if sel else "#4A5568",
            "sub": next((r["sub"] for r in rows if sel and r["id"] == sel.id), ""),
        }
        self._stats = {"active": len([c for c in all_chs if c.enabled]), "total": len(all_chs),
                       "errors": len([c for c in all_chs if c.last_status == "error"]),
                       "groups": len([c for c in all_chs if c.kind != "channel"]),
                       "channels": len([c for c in all_chs if c.kind == "channel"]),
                       "ownCount": len([c for c in all_chs if self.content.has_own(c.id)])}
        self.channelsChanged.emit()

    @Property("QVariantMap", notify=Signals.channelsChanged)
    def selectedInfo(self):
        return getattr(self, "_sel_info", {"has": False})

    @Property("QVariantMap", notify=Signals.channelsChanged)
    def channelStats(self):
        return getattr(self, "_stats", {"active": 0, "total": 0, "errors": 0, "groups": 0, "channels": 0, "ownCount": 0})

    # ------------------------------------------------------------------ channels
    @Slot(str)
    def setSearch(self, q):
        self._search = q
        self.refresh_channels()

    @Slot(int, bool)
    def setChannelEnabled(self, cid, on):
        self.engine.set_channel_enabled(cid, on)
        self.refresh_all()

    @Slot(int)
    def removeChannel(self, cid):
        self.content.remove_channel(cid)
        if f"ch:{cid}" in self._tabs:
            self._tabs.remove(f"ch:{cid}")
            if self._active == f"ch:{cid}":
                self._active = "general"
            self.tabsChanged.emit()
        if self._selected == cid:
            self._selected = 0
            self._tab = "general"
        # the other chats keep their times (a full replan used to draw new times for every chat,
        # including publications already moved after a missed start)
        self.engine.ensure_planned()
        self.refresh_all()
        self.editorReset.emit()

    # ------------------------------------------------------------------ add dialog
    @Slot()
    def openAddDialog(self):
        self._dlg_checked = set()
        self._dlg_search = ""
        self._dlg_filter = "all"
        self._dlg_loading = True
        self.dialogsChanged.emit()
        self.spawn(self._load_dialogs())

    async def _load_dialogs(self):
        try:
            ds = await self.gw.list_dialogs()
        except Exception as e:
            ds = []
            self.toast.emit(str(e), "error")
        uname = getattr(self.gw, "username", None)
        self._dlg_all = [{"id": d.peer_id, "title": d.title, "kind": d.kind, "members": d.members,
                          "username": uname(d.peer_id) if uname else None} for d in ds]
        self._dlg_loading = False
        self.refresh_dialog_rows()
        self.dialogsChanged.emit()
        self.spawn(self._refresh_avatars([d["id"] for d in self._dlg_all]))

    def refresh_dialog_rows(self):
        q = self._dlg_search.strip().lower()
        rows = []
        added = {c.tg_peer_id for c in self.repo.channels()}
        for d in sorted(self._dlg_all, key=lambda d: d["id"] in added):
            if self._dlg_filter != "all" and d["kind"] != self._dlg_filter:
                continue
            if q and q not in d["title"].lower():
                continue
            members = f"{d['members']:,}".replace(",", " ")
            kind_t = self.t("kind_channel" if d["kind"] == "channel" else "kind_group")
            mt = self.t("members_channel" if d["kind"] == "channel" else "members_group", members)
            rows.append({"id": d["id"], "title": d["title"], "kind": d["kind"], "members": d["members"],
                         "membersText": f"{kind_t} · {mt}", "avatar": file_url(self._avatar_path(d["id"])),
                         "initials": initials(d["title"]), "color": color_for(d["id"]),
                         "already": self.repo.channel_by_peer(d["id"]) is not None,
                         "checked": d["id"] in self._dlg_checked})
        self.dialogs.set_items(rows)
        self.dialogsChanged.emit()

    @Property(bool, notify=Signals.dialogsChanged)
    def dialogsLoading(self):
        return self._dlg_loading

    @Property(int, notify=Signals.dialogsChanged)
    def dialogsChecked(self):
        return len(self._dlg_checked)

    @Property(str, notify=Signals.dialogsChanged)
    def dialogFilter(self):
        return self._dlg_filter

    @Slot(str)
    def setDialogFilter(self, f):
        self._dlg_filter = f
        self.refresh_dialog_rows()

    @Slot(str)
    def setDialogSearch(self, q):
        self._dlg_search = q
        self.refresh_dialog_rows()

    @Slot("qlonglong")  # a Telegram chat id (-100…) does not fit a 32-bit int
    def toggleDialog(self, peer):
        if peer in self._dlg_checked:
            self._dlg_checked.discard(peer)
        else:
            self._dlg_checked.add(peer)
        self.refresh_dialog_rows()

    @Slot()
    def confirmAdd(self):
        added = []
        for d in self._dlg_all:
            if d["id"] in self._dlg_checked and not self.repo.channel_by_peer(d["id"]):
                cid = self.repo.add_channel(d["id"], d["title"], d["kind"], d["members"], d.get("username"))
                p = self._avatar_path(d["id"])
                if os.path.exists(p):
                    self.repo.update_channel(cid, avatar_path=p, avatar_updated_at=datetime.now().isoformat())
                added.append(cid)
        self.engine.give_own_schedules(added)  # a new chat starts with its own schedule
        self._dlg_checked = set()
        self.engine.ensure_planned(added)
        self.refresh_all()

    # ------------------------------------------------------------------ «Проверить чаты»
    @Property("QVariantMap", notify=Signals.chatCheckChanged)
    def chatCheck(self):
        return self._check

    @Slot()
    def checkChats(self):
        if not self._check.get("running"):
            self.spawn(self._check_chats())

    def _needs(self, cid) -> set:
        posts = []
        for v, t in enumerate(self.content.send_variants(cid)):
            p = self.content.effective_post(cid, v)
            p.text = t
            posts.append(p)
        return chatcheck.needs(posts)

    async def _check_chats(self, pace: float = 0.4):
        """Asks Telegram for the account's rights in every chat of the list (nothing is sent) and says, per chat,
        what would stop the announcement there. One request per chat, at a gentle pace."""
        chans = sorted(self.repo.channels(), key=lambda c: (not c.enabled, c.kind == "channel"))
        rows: list[dict] = []
        self._check = {"running": True, "done": 0, "total": len(chans), "rows": [], "error": "", "bad": 0, "warn": 0}
        self.chatCheckChanged.emit()
        for ch in chans:
            slow = False
            try:
                c = await self.gw.check_chat(ch.tg_peer_id)
                codes = chatcheck.problems(c, self._needs(ch.id))
                level = "bad" if codes[:1] == ["cant_post"] else "warn" if codes else "ok"
                text = " ".join(self.t(f"check_{k}") for k in codes) or self.t("check_ok")
                slow = c.slow_mode
            except errors.ChatNotFound:
                level, text = "bad", self.t("check_not_found")
            except errors.FloodWait as e:
                self._check["error"] = self.t("check_flood", max(1, round(e.seconds / 60)))
                break
            except errors.AccountError as e:
                self._check["error"] = self.t(f"err_{e.code}")
                break
            except errors.NetworkError:
                self._check["error"] = self.t("check_offline")
                break
            except errors.SendError as e:
                level, text = "bad", self._err_text(e.code, None, str(e))
            except Exception as e:  # noqa: BLE001 — one odd chat must not stop the whole check
                log.exception("check of chat %s failed", ch.id)
                level, text = "warn", self.t("check_unknown", str(e)[:120])
            rows.append({"id": ch.id, "title": ch.title, "kind": ch.kind, "enabled": bool(ch.enabled),
                         "avatar": file_url(ch.avatar_path), "initials": initials(ch.title),
                         "color": color_for(ch.tg_peer_id), "level": level, "text": text,
                         "slow": self.t("check_slow") if slow else ""})
            self._check.update(done=len(rows), rows=list(rows), bad=sum(r["level"] == "bad" for r in rows),
                               warn=sum(r["level"] == "warn" for r in rows))
            self.chatCheckChanged.emit()
            await asyncio.sleep(pace)
        self._check["running"] = False
        self.chatCheckChanged.emit()
        log.info("chat check: %s chats, %s with problems", len(rows), self._check["bad"] + self._check["warn"])

    # ------------------------------------------------------------------ chats switched off automatically
    @Property("QVariantList", notify=Signals.noticesChanged)
    def notices(self):
        seen = self.repo.get("notices_seen") or "0"
        out = []
        for ch in self.repo.channels():
            if ch.enabled or not ch.disabled_reason or (ch.disabled_at or "") <= seen:
                continue
            code = ch.disabled_reason
            last = self.repo.one("SELECT * FROM run WHERE channel_id=? AND status='error' ORDER BY id DESC LIMIT 1", ch.id)
            out.append({"id": ch.id, "title": ch.title, "code": code,
                        "intro": self.t("notice_intro", ch.title),
                        "why": self.t(f"why_{code}") if f"why_{code}" in LANGS["ru"] else self._err_text(code),
                        "what": self.t(f"what_{code}") if f"what_{code}" in LANGS["ru"] else "",
                        "tech": (last.error_detail if last and last.error_detail else code)})
        return out

    def _announce_disabled(self):
        self.noticesChanged.emit()
        for n in self.notices:
            self.trayMessage.emit(self.t("tray_auto_off", n["title"], self.why_short(n["code"])))

    @Slot()
    def ackNotices(self):
        last = max((c.disabled_at or "" for c in self.repo.channels() if c.disabled_reason), default="")
        if last:
            self.repo.set("notices_seen", last)
        self.noticesChanged.emit()
