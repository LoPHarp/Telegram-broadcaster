"""IDE-like tabs in the centre: the general text, chats, settings, calendar, statistics."""
from __future__ import annotations

from PySide6.QtCore import Property, Slot

from .common import TOOL_TABS, Signals, face


class TabsPart(Signals):
    @Slot(str)
    def setTab(self, tab):
        self.activateTab("general" if tab == "general" else f"ch:{self._selected}" if self._selected else "general")

    # ------------------------------------------------------------------ IDE-like tabs in the centre
    @Property("QVariant", notify=Signals.channelsChanged)
    def scheduleTargets(self):
        """«Для: …» в шаге «Расписание»: общий вариант и ВСЕ чаты (не только открытые вкладки)."""
        out = [{"key": "general", "title": self.t("tab_general")}]
        for ch in sorted(self.repo.channels(), key=lambda c: c.title.lower()):
            title = ch.title if ch.enabled else f"{ch.title} ({self.t('target_off')})"
            out.append({"key": f"ch:{ch.id}", "title": title, "id": ch.id, **face(ch)})
        return out

    @Property("QVariant", notify=Signals.tabsChanged)
    def tabs(self):
        out = []
        detailed = self.mode == "detailed"
        for k in self._tabs:
            if k == "general":
                out.append({"key": k, "title": self.t("tab_general") if detailed else self.t("editor_text"),
                            "closable": False, "kind": "editor"})
            elif k.startswith("ch:"):
                ch = self.repo.channel(int(k[3:]))
                if ch:
                    out.append({"key": k, "title": ch.title, "closable": True, "kind": "editor", "id": ch.id})
            else:
                out.append({"key": k, "title": self.t({"settings": "settings", "account": "account",
                                                         "calendar": "big_calendar", "stats": "stats_title"}[k]),
                            "closable": True, "kind": k})
        return out

    @Property(str, notify=Signals.tabsChanged)
    def activeTab(self):
        return self._active

    def _apply_active(self):
        self._variant = 0
        k = self._active
        if k == "general":
            self._tab = "general"
            if self.mode == "detailed":
                self._selected = 0
        elif k.startswith("ch:"):
            self._tab, self._selected = "channel", int(k[3:])
        if self._selected:
            self._cal_all = False
        self._pick_anchor = None
        self.tabsChanged.emit()
        self.stateChanged.emit()
        self.refresh_channels()
        self.refresh_editor()
        self.editorReset.emit()
        self.refresh_schedule()
        self.refresh_calendar()

    @Slot(str)
    def activateTab(self, key):
        if key not in self._tabs:
            if key.startswith("ch:") and self.mode == "detailed" and self.repo.channel(int(key[3:])):
                self._tabs.append(key)
            elif key in TOOL_TABS:
                self._tabs.append(key)
                if key == "calendar":
                    self.refresh_big_calendar()
                if key == "stats":
                    self.refresh_stats()
            elif key != "general":
                return
        self._active = key
        self._apply_active()
        self.tabActivated.emit(key)

    @Slot(str)
    def closeTab(self, key):
        if key == "general" or key not in self._tabs:
            return
        i = self._tabs.index(key)
        self._tabs.remove(key)
        if self._active == key:
            self._active = self._tabs[max(0, i - 1)]
            self._apply_active()
            self.tabActivated.emit(self._active)
        else:
            self.tabsChanged.emit()

    @Slot(int)
    def showChannel(self, cid):
        """Jump to a chat from another screen (statistics): its tab, or — in simple mode — the main screen with it selected."""
        if not self.repo.channel(cid):
            return
        if self.mode == "detailed":
            self.activateTab(f"ch:{cid}")
        else:
            self._selected = cid
            self._active = "general"
            self._apply_active()

    @Slot(int)
    def openChannel(self, cid):
        """Click on a channel: detailed — open/activate its tab; simple — select it for «Свойства»."""
        if self.mode == "detailed":
            self.activateTab(f"ch:{cid}")
        else:
            self._selected = 0 if self._selected == cid else cid
            self._active = "general"
            self._apply_active()

    @Slot(int)
    def selectChannel(self, cid):
        if self.mode == "detailed":
            self.activateTab(f"ch:{cid}" if cid else "general")
        else:
            self._selected = cid
            self._apply_active()
