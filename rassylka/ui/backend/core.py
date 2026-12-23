"""The QML bridge: one object (``backend`` in QML) made of parts, one per screen or job."""
from __future__ import annotations

import asyncio
import logging
import os
from datetime import date, datetime, timedelta

from PySide6.QtCore import Property, QObject, QTimer, Slot

from ... import summary
from ...content import Content
from ...db import Repo, dt_parse, t_str
from ...engine import Engine
from ...gateway.base import TelegramGateway
from ...power import KeepAwake
from ...strings import LANGS, tr
from ..models import ListModel
from .arrange import ArrangePart
from .channels import ChannelsPart
from .common import PALETTE, ZOOMS, Signals
from .editor import EditorPart
from .journal import JournalPart
from .login import LoginPart
from .overview import OverviewPart
from .schedule import SchedulePart
from .settings import SettingsPart
from .tabs import TabsPart

log = logging.getLogger(__name__)


class Backend(QObject, LoginPart, ChannelsPart, TabsPart, EditorPart, SchedulePart, JournalPart, ArrangePart,
              OverviewPart, SettingsPart):
    def __init__(self, repo: Repo, content: Content, engine: Engine, gw: TelegramGateway | None, data_dir: str,
                 demo: bool = False, api_ok: bool = True, store=None, parent=None):
        super().__init__(parent)
        self.repo, self.content, self.engine, self.gw = repo, content, engine, gw
        self.store = store  # SessionStore: plain or password-protected Telegram login
        self._unlock_future: asyncio.Future | None = None
        try:
            self._zoom = min(ZOOMS, key=lambda z: abs(z - float(repo.get("zoom") or 1)))
        except ValueError:
            self._zoom = 1.0
        self.data_dir = data_dir
        self.avatars_dir = os.path.join(data_dir, "avatars")
        os.makedirs(self.avatars_dir, exist_ok=True)
        self._demo = demo
        self._api_ok = api_ok
        self._screen = "login"
        self._login_state = "connecting"
        self._login_error = ""
        self._login_notice = ""  # why the login screen is back (the login was reset, the account was blocked)
        self._relogin_task = None
        self._retry_at = 0.0  # unix time of the next connection attempt (no network at startup)
        self._retry_now: asyncio.Event | None = None
        self._qr_url = ""
        self._qr_seq = 0
        self._password_future: asyncio.Future | None = None
        self._me = {"name": "", "avatar": "", "initials": "", "color": PALETTE[0], "premium": False}
        self._selected = 0  # channel id; 0 = none
        self._tab = "general"
        self._search = ""
        self._cal_month = date.today().replace(day=1)
        self._big_month = date.today().replace(day=1)
        self._plan_month = date.today().replace(day=1)
        self._plan_calendar: dict = {}
        self._copied: dict = {}  # («media» | «text», chat, variant) whose own copy was just made from another variant
        self._spread = None  # draft of «Раскидать автоматически»: [(run_id, new time)]
        self._pick_anchor: date | None = None
        repo.set("mode", "detailed")  # the simple mode is gone: one detailed interface
        self._cal_all = False
        self._tabs: list[str] = ["general"]
        self._active = "general"
        self._big_calendar: dict = {}
        self._bar: dict = {}
        self._j_channel = 0
        self._j_status = ""
        self._dlg_filter = "all"
        self._dlg_search = ""
        self._dlg_loading = False
        self._dlg_all: list[dict] = []
        self._dlg_checked: set = set()
        self._editor: dict = {}
        self._variant = 0  # text variant shown in the editor
        self._preview_seed = 1
        self._schedule: dict = {}
        self._calendar: dict = {}
        self._status = ""
        self._sending = ""
        self._known_errors: dict = {}
        self._engine_task = None
        self._tasks: set = set()
        self._check: dict = {}  # «Проверить чаты»: progress and rows
        self._stats: dict = {}
        self._report: dict = {}  # «Статистика» screen
        self._templates: list = []
        self._stats_period = "30"
        self._stats_channel = 0
        self.keep_awake = KeepAwake()
        self.channels = ListModel(["id", "title", "kind", "avatar", "initials", "color", "enabled", "own", "nextText",
                                   "error", "errorText", "members", "deletePrevious", "sub", "subKind", "group", "ownSched", "schedText"],
                                  parent=self)
        self.upcoming = ListModel(["id", "channel", "avatar", "initials", "color", "when", "date", "countdown", "status",
                                   "statusText", "note", "details", "cid", "iso", "time", "dayIso", "dayText", "rule", "canDice", "oneOff"], parent=self)
        self.queue = ListModel(["id", "runId", "label", "time", "channel", "avatar", "initials", "color", "what", "rel",
                                "canDice"], parent=self)
        self._hold: list | None = None  # ids in their on-screen order while the user is editing times
        hist_roles = ["id", "cid", "iso", "channel", "avatar", "initials", "color", "when", "date", "status", "statusText",
                      "errorText", "link", "details"]
        self.history = ListModel(hist_roles, parent=self)
        self.problems = ListModel(hist_roles, parent=self)
        self.dialogs = ListModel(["id", "title", "kind", "members", "membersText", "avatar", "initials", "color",
                                  "already", "checked"], parent=self)
        engine.listeners.append(self._on_engine)
        self._refresh_pending = False
        self._minute = QTimer(self)
        self._minute.timeout.connect(self._on_minute)
        self._minute.start(30_000)

    # ------------------------------------------------------------------ generic
    def spawn(self, coro):
        t = asyncio.ensure_future(coro)
        self._tasks.add(t)
        t.add_done_callback(self._task_done)
        return t

    def _task_done(self, t):
        self._tasks.discard(t)
        if not t.cancelled() and t.exception():
            log.error("task failed", exc_info=t.exception())

    def t(self, key, *args):
        return tr(self.lang, key, *args)

    def plural(self, base, n):
        m10, m100 = n % 10, n % 100
        k = "_1" if m10 == 1 and m100 != 11 else "_2" if 2 <= m10 <= 4 and not 12 <= m100 <= 14 else "_5"
        return self.t(base + k, f"{n:,}".replace(",", " "))

    def why_short(self, code):
        return self.t(f"why_{code}_short") if code in summary.WHY else self.t("why_other_short")

    def _on_engine(self, kind):
        if kind == "sent":
            self.postSent.emit()
            return
        if kind == "auto_disabled":
            QTimer.singleShot(0, self._announce_disabled)
        elif kind == "account":
            QTimer.singleShot(0, self._on_account_problem)
        if not self._refresh_pending:
            self._refresh_pending = True
            QTimer.singleShot(0, self.refresh_all)

    def _on_minute(self):
        self.refresh_journal()
        self.refresh_status()
        self.refresh_channels()
        self.daily_backup()

    # ------------------------------------------------------------------ language & strings
    @Property(str, notify=Signals.langChanged)
    def lang(self):
        # read for every string on the screen: kept in memory, read again after a change or a restored copy
        if getattr(self, "_lang", None) is None:
            self._lang = self.repo.get("language") or "ru"
        return self._lang

    @Property("QVariantMap", notify=Signals.langChanged)
    def s(self):
        return LANGS.get(self.lang, LANGS["ru"])

    @Slot(str)
    def setLang(self, lang):
        if lang in LANGS and lang != self.lang:
            self.repo.set("language", lang)
            self._lang = None
            self.langChanged.emit()
            self.tabsChanged.emit()
            self.refresh_all()

    # ------------------------------------------------------------------ simple props
    @Property(bool, constant=True)
    def demo(self):
        return self._demo

    @Property(str, notify=Signals.screenChanged)
    def screen(self):
        return self._screen

    def set_screen(self, s):
        if s != self._screen:
            self._screen = s
            self.screenChanged.emit()

    @Slot(str)
    def go(self, screen):
        if screen == "settings":
            self.activateTab("settings")
        elif screen == "main":
            self.set_screen("main")

    @Property(bool, notify=Signals.stateChanged)
    def botEnabled(self):
        return self.repo.get_bool("bot_enabled")

    @Property(str, notify=Signals.stateChanged)
    def mode(self):
        return "detailed"

    @Property(bool, notify=Signals.stateChanged)
    def sameForAll(self):
        """The open chat (or, with no chat open, the general tab) follows the common schedule."""
        ch = self.repo.channel(self._selected) if self._selected else None
        return ch is None or not self.engine.has_own_schedule(ch)

    @Property(str, notify=Signals.stateChanged)
    def statusText(self):
        return self._status

    @Property(int, notify=Signals.stateChanged)
    def unseenErrors(self):
        return self.repo.unseen_errors()

    @Property(int, notify=Signals.stateChanged)
    def selectedChannel(self):
        return self._selected

    @Property(str, notify=Signals.stateChanged)
    def selectedTitle(self):
        ch = self.repo.channel(self._selected) if self._selected else None
        return ch.title if ch else ""

    @Property(str, notify=Signals.stateChanged)
    def editorTab(self):
        return self._tab

    @Property(QObject, constant=True)
    def channelModel(self):
        return self.channels

    @Property(QObject, constant=True)
    def upcomingModel(self):
        return self.upcoming

    @Property(QObject, constant=True)
    def queueModel(self):
        return self.queue

    # ------------------------------------------------------------------ rows stay put while being edited
    @Slot(bool)
    def holdOrder(self, on):
        """While the pointer is over the rows being edited they keep their places; re-sorted afterwards."""
        if on == (self._hold is not None):
            return
        if on:
            shown = [x["id"] for x in self.upcoming.items()]
            if not shown:
                shown = [x["id"] for x in self.queue.items()]
            self._hold = shown
            self.holdChanged.emit()
        else:
            self._hold = None
            self.holdChanged.emit()
            self.refresh_journal()

    @Property(bool, notify=Signals.holdChanged)
    def holdingOrder(self):
        return self._hold is not None

    def _held(self, rows: list, key) -> list:
        """rows (already sorted by time) in the held order; new ones keep their place at the end."""
        if self._hold is None:
            return rows
        pos = {rid: i for i, rid in enumerate(self._hold)}
        return sorted(rows, key=lambda r: pos.get(key(r), len(pos)))

    @Property(QObject, constant=True)
    def historyModel(self):
        return self.history

    @Property(QObject, constant=True)
    def dialogModel(self):
        return self.dialogs

    @Property(QObject, constant=True)
    def problemModel(self):
        return self.problems

    # ------------------------------------------------------------------ refresh
    @Slot()
    def refresh_all(self):
        self._refresh_pending = False
        self._check_new_errors()
        self.refresh_channels()
        self.refresh_editor()
        self.refresh_schedule()
        self.refresh_calendar()
        self.refresh_plan_calendar()
        self.refresh_journal()
        self.refresh_status()
        if "stats" in self._tabs:
            self.refresh_stats()
        self.refresh_templates()
        self.settingsChanged.emit()
        self.tabsChanged.emit()
        self.noticesChanged.emit()

    def _check_new_errors(self):
        for ch in self.repo.channels():
            prev = self._known_errors.get(ch.id)
            cur = ch.last_status == "error"
            if cur and prev is False:
                self.channelGlitch.emit(ch.id)
            self._known_errors[ch.id] = cur

    def _when_short(self, t: datetime) -> str:
        wd = self.t("wd_abbr").split(",")[t.weekday()]
        today = datetime.now().date()
        if t.date() == today:
            return f"{self.t('today')} {t:%H:%M}"
        if t.date() - today > timedelta(days=6):
            return f"{t.day} {self.t('months_gen').split(',')[t.month - 1]} {t:%H:%M}"
        return f"{wd} {t:%H:%M}"

    def _when_long(self, t: datetime) -> str:
        today = datetime.now().date()
        if t.date() == today:
            d = self.t("today")
        elif t.date() == today - timedelta(days=1):
            d = self.t("yesterday")
        elif t.date() == today + timedelta(days=1):
            d = self.t("tomorrow")
        else:
            wd = self.t("wd_abbr").split(",")[t.weekday()]
            d = f"{wd}, {t.day} {self.t('months_gen').split(',')[t.month - 1]}"
        return f"{d} · {t:%H:%M}"

    def _countdown(self, t: datetime) -> str:
        sec = (t - datetime.now()).total_seconds()
        if sec < 60:
            return self.t("now")
        mins = int(sec // 60)
        if mins < 60:
            return self.t("in_min", mins)
        if mins < 24 * 60:
            return self.t("in_h_min", mins // 60, f"{mins % 60:02d}")
        return self.t("in_days", round(mins / 1440))

    def _err_text(self, code, arg=None, note=None) -> str:
        if not code:
            return ""
        if code == "unknown":
            return self.t("err_unknown", note or "")
        return self.t(f"err_{code}", arg if arg is not None else "")

    def refresh_status(self):
        bar = {"stopped": False, "nextWhen": "", "nextChannel": "", "nothing": False}
        if not self.repo.get_bool("bot_enabled"):
            st = self.t("status_stopped")
            bar["stopped"] = True
        else:
            r = self.engine.next_publication()
            if r:
                ch = self.repo.channel(r.channel_id)
                st = self.t("status_next", self._when_short(dt_parse(r.planned_at)), ch.title if ch else "")
                bar["nextWhen"], bar["nextChannel"] = self._when_short(dt_parse(r.planned_at)), ch.title if ch else ""
            else:
                st = self.t("status_nothing")
                bar["nothing"] = True
        lo, hi = self.engine.gap()
        a_from, a_to = self.engine.active_hours()
        bar.update({
            "connected": bool(self.gw and self.gw.is_connected())
                         and not any(r.note == "network_retry" for r in self.repo.active_runs()),
            "gap": self.t("bar_gap", lo, hi), "active": self.t("bar_active", t_str(a_from), t_str(a_to)) if self.repo.get_bool("active_on")
            else self.t("bar_active_off"),
            "awake": self.keep_awake.active,
            "limit": self.t("bar_limit", self.engine.sent_on(self.engine.now().date()), lim) if (lim := self.engine.daily_limit())
            else "",
        })
        self._status = st
        self._bar = bar
        self.stateChanged.emit()

    @Property("QVariantMap", notify=Signals.stateChanged)
    def bar(self):
        return self._bar

    # ------------------------------------------------------------------ header actions
    @Slot()
    def toggleBot(self):
        self.engine.set_bot_enabled(not self.botEnabled)
        self.update_power()
        self.refresh_all()

    @Slot(str)
    def setMode(self, m):
        """Kept for old callers: there is only the detailed interface now."""

    @Slot(result=int)
    def ownTextCount(self):
        return len(self.content.channels_with_own())

    @Slot(str)
    def copyText(self, text):
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.clipboard().setText(text)
