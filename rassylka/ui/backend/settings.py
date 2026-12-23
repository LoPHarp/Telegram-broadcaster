"""Settings, days off, backups, interface scale, window layout, keeping the PC awake."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from datetime import date, datetime, timedelta

from PySide6.QtCore import Property, QUrl, Slot
from PySide6.QtGui import QDesktopServices

from ... import autostart
from ...db import t_parse, t_str
from .common import ACCENTS, ADVISED_GAP, LAYOUT_DEFAULTS, TOOL_TABS, UI_VARIANTS, ZOOMS, Signals, _dmy

log = logging.getLogger(__name__)


class SettingsPart(Signals):
    # ------------------------------------------------------------------ settings (п.3.4)
    @Property("QVariantMap", notify=Signals.settingsChanged)
    def settings(self):
        r = self.repo
        return {"gapMin": r.get_int("gap_min"), "gapMax": r.get_int("gap_max"), "gapAdvised": ADVISED_GAP,
                "activeOn": r.get_bool("active_on"), "summaryTime": r.get("summary_time") or "00:00",
                "blackoutDays": sorted(d.isoformat() for d in self.engine.blackout_dates()),
                "activeFrom": r.get("active_from"),
                "activeTo": r.get("active_to"), "missedPolicy": r.get("missed_policy"),
                "missedDist": int(float(r.get("missed_min_distance_h") or 2)), "autostart": r.get_bool("autostart"),
                "animations": r.get("animations"), "keepAwake": r.get_bool("keep_awake"),
                "theme": r.get("theme") or "dark", "fontSize": r.get("font_size") or "normal",
                "density": r.get("density") or "normal",
                "uiVariant": r.get("ui_variant") if r.get("ui_variant") in UI_VARIANTS else UI_VARIANTS[0],
                "uiVariants": list(UI_VARIANTS),
                "premium": self.engine.premium, "accent": r.get("accent") or ACCENTS[0], "accents": list(ACCENTS),
                "variantOrder": r.get("variant_order"), "autoDisable": r.get_bool("auto_disable"),
                "summaryDaily": r.get_bool("summary_daily"),
                "dailyLimitOn": r.get_bool("daily_limit_on"), "dailyLimit": max(1, r.get_int("daily_limit")),
                "sentToday": self.engine.sent_on(self.engine.now().date()),
                "blackout": [{"from": _dmy(b["from"]), "to": _dmy(b.get("to") or b["from"])}
                             for b in self.engine.blackout()],
                "dataDir": os.path.abspath(self.data_dir)}

    @Slot(str, "QVariant")
    def setSetting(self, key, value):
        try:
            self._set_setting(key, value)
        except (TypeError, ValueError):  # an empty or odd value from a field: keep what was there
            log.info("setting %s: value %r ignored", key, value)
            self.settingsChanged.emit()

    def _set_setting(self, key, value):
        r = self.repo
        if key == "gapMin":
            lo = max(1, int(value))
            r.set("gap_min", lo)
            if r.get_int("gap_max") < lo:
                r.set("gap_max", lo)
            self.engine.replan()
        elif key == "gapMax":
            r.set("gap_max", max(r.get_int("gap_min"), int(value)))
            self.engine.replan()
        elif key in ("activeFrom", "activeTo"):
            try:
                t_parse(str(value))
            except ValueError:
                self.settingsChanged.emit()
                return
            r.set("active_from" if key == "activeFrom" else "active_to", t_str(t_parse(str(value))))
        elif key == "missedPolicy" and value in ("asap", "skip", "nearest"):
            r.set("missed_policy", value)
        elif key == "missedDist":
            r.set("missed_min_distance_h", max(0, min(72, int(value))))
        elif key == "autostart":
            on = bool(value)
            if autostart.set_enabled(on):
                r.set("autostart", on)
        elif key == "animations" and value in ("full", "simple", "off"):
            r.set("animations", value)
        elif key == "theme" and value in ("dark", "light", "system"):
            r.set("theme", value)
        elif key == "fontSize" and value in ("small", "normal", "large", "xl"):
            r.set("font_size", value)
        elif key == "density" and value in ("normal", "compact"):
            r.set("density", value)
        elif key == "uiVariant" and value in UI_VARIANTS:
            r.set("ui_variant", value)
            self.setSearch("")  # the new layout starts with an empty search field
        elif key == "keepAwake":
            r.set("keep_awake", bool(value))
            self.update_power()
        elif key == "accent" and re.fullmatch(r"#[0-9A-Fa-f]{6}", str(value)):
            r.set("accent", str(value).upper())  # one of the ready colours or any colour from the palette
        elif key == "activeOn":
            r.set("active_on", bool(value))
            self.engine.notify("settings")
        elif key == "summaryTime":
            try:
                r.set("summary_time", t_str(t_parse(str(value))))
            except ValueError:
                pass
        elif key == "variantOrder" and value in ("round", "random"):
            r.set("variant_order", value)
        elif key == "autoDisable":
            r.set("auto_disable", bool(value))
        elif key == "summaryDaily":
            r.set("summary_daily", bool(value))
        elif key == "dailyLimitOn":
            r.set("daily_limit_on", bool(value))
            self.engine.notify("settings")
        elif key == "dailyLimit":
            r.set("daily_limit", max(1, min(1000, int(value))))
            self.engine.notify("settings")
        self.refresh_all()

    # ---- «запретные дни»
    @Slot(str, str, result=bool)
    def addBlackout(self, a, b):
        try:
            d1 = datetime.strptime(a.strip(), "%d.%m.%Y").date()
            d2 = datetime.strptime((b or a).strip(), "%d.%m.%Y").date() if (b or "").strip(" .") else d1
        except ValueError:
            return False
        if d2 < d1:
            d1, d2 = d2, d1
        items = self.engine.blackout() + [{"from": d1.isoformat(), "to": d2.isoformat()}]
        self.engine.set_blackout(sorted(items, key=lambda x: x["from"]))
        self.refresh_all()
        self.refresh_big_calendar()
        return True

    @Slot("QVariant")
    def setBlackoutDays(self, days):
        """Days off picked in the calendar: neighbouring days are stored as one period."""
        if hasattr(days, "toVariant"):  # a JS array arrives as QJSValue
            days = days.toVariant()
        try:
            ds = sorted({date.fromisoformat(str(x)) for x in (days or [])})
        except ValueError:
            return
        items, start, prev = [], None, None
        for d in ds:
            if prev and d == prev + timedelta(days=1):
                prev = d
                continue
            if start:
                items.append({"from": start.isoformat(), "to": prev.isoformat()})
            start = prev = d
        if start:
            items.append({"from": start.isoformat(), "to": prev.isoformat()})
        self.engine.set_blackout(items)
        self.refresh_all()
        self.refresh_big_calendar()

    @Slot(int)
    def removeBlackout(self, i):
        items = self.engine.blackout()
        if 0 <= i < len(items):
            items.pop(i)
            self.engine.set_blackout(items)
            self.refresh_all()
            self.refresh_big_calendar()

    # ---- one-file backup
    @staticmethod
    def _local(u) -> str:
        if isinstance(u, QUrl):
            return u.toLocalFile()
        u = str(u)
        return QUrl(u).toLocalFile() if u.startswith("file:") else u

    @Slot("QVariant")
    def exportSettings(self, url):
        from ... import backup
        try:
            path = backup.export(self.repo, self._local(url))
            self.toast.emit(self.t("export_done", os.path.basename(path)), "info")
        except OSError as e:
            self.toast.emit(str(e), "error")

    @Slot("QVariant")
    def importSettings(self, url):
        path = self._local(url)
        if self.engine._busy:  # a publication is on its way: restore right after it (it uses the chat list)
            self.spawn(self._import_when_idle(path))
        else:
            self._import(path)

    async def _import_when_idle(self, path):
        while self.engine._busy:
            await asyncio.sleep(0.2)
        self._import(path)

    def _import(self, path):
        from ... import backup
        try:
            backup.restore(self.repo, self.content.files_dir, path)
        except backup.BadBackup:
            self.toast.emit(self.t("import_bad"), "error")
            return
        except OSError as e:
            self.toast.emit(str(e), "error")
            return
        self._lang = None  # the copy may bring another language
        self._tabs = ["general"] + [k for k in self._tabs if k in TOOL_TABS]
        self._active, self._selected, self._variant = "general", 0, 0
        self.engine.replan()
        self.langChanged.emit()
        self.layoutChanged.emit()
        self.refresh_all()
        self.editorReset.emit()
        self.spawn(self._refresh_avatars())
        self.toast.emit(self.t("import_done"), "info")

    @Slot(str)
    def openFolder(self, path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    log_path = ""  # set by the app: <data folder>/logs/rassylka.log

    @Slot()
    def openLogs(self):
        """Справка → Открыть папку с логом (for support: the .exe has no console)."""
        if self.log_path:
            log.info("log folder opened by the user")
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(self.log_path)))

    # ------------------------------------------------------------------ window layout (panel sizes, visibility)
    @Property("QVariantMap", notify=Signals.layoutChanged)
    def layout(self):
        try:
            saved = json.loads(self.repo.get("ui_layout") or "{}")
        except ValueError:
            saved = {}
        return {**LAYOUT_DEFAULTS, **{k: v for k, v in saved.items() if k in LAYOUT_DEFAULTS}}

    @Slot(str, "QVariant")
    def setLayout(self, key, value):
        if key not in LAYOUT_DEFAULTS:
            return
        cur = self.layout
        cur[key] = bool(value) if isinstance(LAYOUT_DEFAULTS[key], bool) else int(value)
        self.repo.set("ui_layout", json.dumps(cur))
        self.layoutChanged.emit()

    def update_power(self, force_off=False):
        on = (not force_off and self.repo.get_bool("keep_awake") and self.repo.get_bool("bot_enabled")
              and self._screen == "main")
        self.keep_awake.set(on)

    @Slot()
    def quit(self):
        from PySide6.QtWidgets import QApplication
        self.keep_awake.release()
        QApplication.instance().quit()

    # ---- interface scale
    @Property(float, notify=Signals.zoomChanged)
    def zoom(self):
        return self._zoom

    def _set_zoom(self, z: float):
        if z == self._zoom:
            return
        self._zoom = z
        self.repo.set("zoom", z)
        self.zoomChanged.emit()
        self.toast.emit(self.t("zoom_toast", round(z * 100)), "info")

    @Slot(int)
    def zoomStep(self, d):
        i = ZOOMS.index(self._zoom) + (1 if d > 0 else -1)
        self._set_zoom(ZOOMS[max(0, min(len(ZOOMS) - 1, i))])

    @Slot()
    def zoomReset(self):
        self._set_zoom(1.0)

    @property
    def backups_dir(self) -> str:
        return os.path.join(self.data_dir, "backups")

    def daily_backup(self):
        """A copy of the set-up (chats, texts, pictures, schedules) once a day, the last 7 kept. Written in a
        background thread: with videos attached the copy takes seconds, and the window must not freeze."""
        from ... import backup
        if getattr(self, "_backup_job", None) is not None and not self._backup_job.done():
            return
        day = self.engine.now().date()
        if os.path.exists(os.path.join(self.backups_dir, f"rassylka-{day.isoformat()}.rassylka")):
            return

        def job():
            try:
                path = backup.auto_backup(self.repo, self.backups_dir, day)
                if path:
                    log.info("daily backup: %s", path)
            except Exception:  # noqa: BLE001 — a full disk must not break the app
                log.exception("daily backup failed")
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            job()  # no event loop (tests, tools): at once
            return
        self._backup_job = loop.run_in_executor(None, job)

    @Slot()
    def openBackups(self):
        os.makedirs(self.backups_dir, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.backups_dir))
