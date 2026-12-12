from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import re
import time as _time
from datetime import date, datetime, timedelta

from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from .. import autostart, chatcheck, errors, posting, spin, summary
from .. import stats as stats_mod
from ..content import Content
from ..db import Repo, dt_parse, t_parse, t_str
from ..engine import Engine
from ..gateway.base import TelegramGateway
from ..power import KeepAwake
from ..schedule import Schedule, candidate_days, cycle_index, group_fits, outside_active
from ..strings import LANGS, tr
from .models import ListModel

log = logging.getLogger(__name__)

PALETTE = ["#6A5ACD", "#2F7F7A", "#96703F", "#3C7FA0", "#8E4F6E", "#5B7A3A", "#4A5568"]
ACCENTS = ("#5A6B7D", "#4B7FB8", "#7A2E3B", "#2F7A5B")
ADVISED_GAP = 3  # below this pause between chats the settings warn (the user may still choose it)
AVATAR_TTL = 24 * 3600
LAYOUT_DEFAULTS = {"channelsW": 250, "propsW": 280, "journalH": 200, "previewW": 330,
                   "channelsOn": True, "propsOn": True, "journalOn": True}
TOOL_TABS = ("settings", "account", "calendar", "stats")
# seconds between connection attempts while Telegram is unreachable at startup (Windows autostart often runs
# before the network is up): quick at first, then once a minute
RETRY_STEPS = (10, 20, 30, 60)


def initials(title: str) -> str:
    words = [w for w in "".join(c if c.isalnum() or c.isspace() else " " for c in title).split() if w]
    if not words:
        return "?"
    return (words[0][0] + (words[1][0] if len(words) > 1 else "")).upper()


def color_for(peer) -> str:
    try:
        return PALETTE[abs(int(peer)) % len(PALETTE)]
    except (TypeError, ValueError):
        return PALETTE[0]


def file_url(path: str | None) -> str:
    return QUrl.fromLocalFile(path).toString() if path and os.path.exists(path) else ""


def round_avatar(src: str, dst: str, size: int = 96) -> bool:
    """Square PNG with slightly rounded corners (alpha), so QML needs no shader mask."""
    try:
        from PIL import Image, ImageDraw
        im = Image.open(src).convert("RGB")
        w, h = im.size
        k = min(w, h)
        im = im.crop(((w - k) // 2, (h - k) // 2, (w - k) // 2 + k, (h - k) // 2 + k)).resize((size, size), Image.LANCZOS)
        big = Image.new("L", (size * 4, size * 4), 0)
        ImageDraw.Draw(big).rounded_rectangle([0, 0, size * 4 - 1, size * 4 - 1], radius=size * 4 // 8, fill=255)
        im.putalpha(big.resize((size, size), Image.LANCZOS))
        im.save(dst, "PNG")
        return True
    except Exception:
        return False


def _dmy(iso: str) -> str:
    try:
        return date.fromisoformat(iso).strftime("%d.%m.%Y")
    except ValueError:
        return iso


def fmt_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return str(n)


ZOOMS = (0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.75, 2.0)

class Backend(QObject):
    langChanged = Signal()
    screenChanged = Signal()
    loginChanged = Signal()
    meChanged = Signal()
    stateChanged = Signal()
    editorChanged = Signal()
    editorReset = Signal()
    scheduleChanged = Signal()
    calendarChanged = Signal()
    journalChanged = Signal()
    settingsChanged = Signal()
    dialogsChanged = Signal()
    tabsChanged = Signal()
    channelsChanged = Signal()
    layoutChanged = Signal()
    bigCalendarChanged = Signal()
    planCalendarChanged = Signal()
    loginDone = Signal(bool)
    toast = Signal(str, str)  # text, kind (info|error)
    sessionChanged = Signal()
    zoomChanged = Signal()
    noticesChanged = Signal()
    channelGlitch = Signal(int)
    trayMessage = Signal(str)
    accountAlertChanged = Signal()
    chatCheckChanged = Signal()
    statsChanged = Signal()
    templatesChanged = Signal()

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
                                   "error", "errorText", "members", "deletePrevious", "sub", "subKind", "group"],
                                  parent=self)
        self.upcoming = ListModel(["id", "channel", "avatar", "initials", "color", "when", "date", "countdown", "status",
                                   "statusText", "note", "details"], parent=self)
        hist_roles = ["id", "channel", "avatar", "initials", "color", "when", "date", "status", "statusText",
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

    @property
    def backups_dir(self) -> str:
        return os.path.join(self.data_dir, "backups")

    def daily_backup(self):
        """A copy of the set-up (chats, texts, pictures, schedules) once a day, the last 7 kept."""
        from .. import backup
        try:
            path = backup.auto_backup(self.repo, self.backups_dir, self.engine.now().date())
            if path:
                log.info("daily backup: %s", path)
        except Exception:  # noqa: BLE001 — a full disk must not break the app
            log.exception("daily backup failed")

    @Slot()
    def openBackups(self):
        os.makedirs(self.backups_dir, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.backups_dir))

    # ------------------------------------------------------------------ language & strings
    @Property(str, notify=langChanged)
    def lang(self):
        return self.repo.get("language") or "ru"

    @Property("QVariantMap", notify=langChanged)
    def s(self):
        return LANGS.get(self.lang, LANGS["ru"])

    @Slot(str)
    def setLang(self, lang):
        if lang in LANGS and lang != self.lang:
            self.repo.set("language", lang)
            self.langChanged.emit()
            self.tabsChanged.emit()
            self.refresh_all()

    # ------------------------------------------------------------------ simple props
    @Property(bool, constant=True)
    def demo(self):
        return self._demo

    @Property(str, notify=screenChanged)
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

    @Property(str, notify=loginChanged)
    def loginState(self):
        return self._login_state

    @Property(str, notify=loginChanged)
    def loginError(self):
        return self._login_error

    @Property(str, notify=loginChanged)
    def loginNotice(self):
        return self._login_notice

    @Property(str, notify=loginChanged)
    def qrSource(self):
        return f"image://qr/{self._qr_seq}" if self._qr_url else ""

    def qr_url(self):
        return self._qr_url

    @Property("QVariantMap", notify=meChanged)
    def me(self):
        return self._me

    @Property(bool, notify=stateChanged)
    def botEnabled(self):
        return self.repo.get_bool("bot_enabled")

    @Property(str, notify=stateChanged)
    def mode(self):
        return "detailed"

    @Property(bool, notify=stateChanged)
    def sameForAll(self):
        """The open chat (or, with no chat open, the general tab) follows the common schedule."""
        ch = self.repo.channel(self._selected) if self._selected else None
        return ch is None or not self.engine.has_own_schedule(ch)

    @Property(str, notify=stateChanged)
    def statusText(self):
        return self._status

    @Property(int, notify=stateChanged)
    def unseenErrors(self):
        return self.repo.unseen_errors()

    @Property(int, notify=stateChanged)
    def selectedChannel(self):
        return self._selected

    @Property(str, notify=stateChanged)
    def selectedTitle(self):
        ch = self.repo.channel(self._selected) if self._selected else None
        return ch.title if ch else ""

    @Property(str, notify=stateChanged)
    def editorTab(self):
        return self._tab

    @Property(QObject, constant=True)
    def channelModel(self):
        return self.channels

    @Property(QObject, constant=True)
    def upcomingModel(self):
        return self.upcoming

    @Property(QObject, constant=True)
    def historyModel(self):
        return self.history

    @Property(QObject, constant=True)
    def dialogModel(self):
        return self.dialogs

    @Property(QObject, constant=True)
    def problemModel(self):
        return self.problems

    @Property("QVariantMap", notify=editorChanged)
    def editor(self):
        return self._editor

    @Property("QVariantMap", notify=scheduleChanged)
    def schedule(self):
        return self._schedule

    @Property("QVariantMap", notify=calendarChanged)
    def calendar(self):
        return self._calendar

    # ------------------------------------------------------------------ login flow
    def set_gateway(self, gw):
        self.gw = gw
        self.engine.gw = gw

    async def start(self):
        if not self._api_ok:
            self._set_login("noapi")
            return
        if self.gw is None and self.store and self.store.protected():
            if not await self._unlock():
                return
        authorized = await self._connect_with_retry()
        if authorized:
            await self._logged_in(animated=False)
            return
        self.set_screen("login")
        await self._qr_loop()

    async def _connect_with_retry(self) -> bool:
        """Connects to Telegram; without a network it keeps trying (10 s, 20 s, 30 s, then every minute) instead of
        stopping on an error screen until someone restarts the app. Returns «already logged in»."""
        attempt = 0
        while True:
            try:
                await self.gw.connect()
                ok = await self.gw.is_authorized()
                self._retry_at = 0.0
                return ok
            except Exception as e:
                wait = RETRY_STEPS[min(attempt, len(RETRY_STEPS) - 1)]
                attempt += 1
                log.warning("no connection to Telegram (attempt %d, next in %d s): %s", attempt, wait, e)
                self._retry_at = _time.time() + wait
                self._set_login("offline", str(e) or type(e).__name__)
                self._retry_now = asyncio.Event()
                try:
                    await asyncio.wait_for(self._retry_now.wait(), wait)
                except asyncio.TimeoutError:
                    pass
                self._set_login("connecting")

    make_telegram = None  # set by the app: (api_id, api_hash) → (gateway, session store)

    @Slot(str, str, result=str)
    def saveApiKeys(self, api_id, api_hash):
        """Keys typed on the login screen: checked, saved into the data folder's .env, then the app connects.
        Returns an error text, or "" when saved."""
        api_id, api_hash = (api_id or "").strip(), (api_hash or "").strip().lower()
        if not re.fullmatch(r"\d{3,12}", api_id) or not re.fullmatch(r"[0-9a-f]{32}", api_hash):
            return self.t("api_bad")
        if self.make_telegram is None:
            return self.t("api_bad")
        from ..app import save_api_keys
        try:
            save_api_keys(self.data_dir, api_id, api_hash)
        except OSError as e:
            return str(e)
        os.environ["TG_API_ID"], os.environ["TG_API_HASH"] = api_id, api_hash
        gw, self.store = self.make_telegram(int(api_id), api_hash)
        self.set_gateway(gw)
        self._api_ok = True
        self.sessionChanged.emit()
        self._set_login("connecting")
        self.spawn(self.start())
        return ""

    @Slot()
    def retryConnect(self):
        """«Повторить сейчас» on the «no connection» screen."""
        if self._retry_now is not None:
            self._retry_now.set()

    @Property(float, notify=loginChanged)
    def loginRetryAt(self):
        """Unix time (ms) of the next connection attempt; 0 — none planned."""
        return self._retry_at * 1000.0

    def _set_login(self, state, err=""):
        self._login_state, self._login_error = state, err
        self.loginChanged.emit()

    async def _qr_loop(self):
        while True:
            try:
                tok = await self.gw.qr_start()
                self._qr_url = tok.url
                self._qr_seq += 1
                self._set_login("qr")
                res = await self.gw.qr_wait(tok.expires_in)
            except Exception as e:
                self._set_login("error", str(e))
                await asyncio.sleep(5)
                continue
            if res == "expired":
                continue
            if res == "password":
                self._set_login("password")
                while True:
                    self._password_future = asyncio.get_event_loop().create_future()
                    pw = await self._password_future
                    try:
                        await self.gw.submit_password(pw)
                        break
                    except errors.WrongPassword:
                        self._set_login("password", self.t("login_wrong_password"))
                    except Exception as e:
                        self._set_login("password", str(e))
            await self._logged_in(animated=True)
            return

    async def _unlock(self) -> bool:
        """Asks for the app password until it fits. False when the user chose to log in again instead."""
        from .. import vault
        self.set_screen("login")
        self._set_login("locked")
        while True:
            self._unlock_future = asyncio.get_event_loop().create_future()
            pw = await self._unlock_future
            if pw is None:  # «Забыли пароль?» → new QR login
                self.set_gateway(self.store.forget())
                self.sessionChanged.emit()
                self.set_screen("login")
                self._set_login("connecting")
                self.spawn(self._qr_loop())
                return False
            try:
                self.set_gateway(self.store.open(pw))
                return True
            except vault.WrongPassword:
                self._set_login("locked", self.t("sess_wrong"))

    @Slot(str, int, result="QVariantMap")
    def spinGroupAt(self, text, pos):
        return spin.group_at(text, pos) or {}

    # ---- interface scale
    @Property(float, notify=zoomChanged)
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

    @Slot(str)
    def unlockSession(self, pw):
        if self._unlock_future and not self._unlock_future.done():
            self._unlock_future.set_result(pw)

    @Slot()
    def forgetSession(self):
        if self._unlock_future and not self._unlock_future.done():
            self._unlock_future.set_result(None)

    @Property(bool, notify=sessionChanged)
    def sessionProtected(self):
        return bool(self.store and self.store.protected())

    @Property(bool, notify=sessionChanged)
    def sessionCanProtect(self):
        return self.store is not None

    @Slot(str)
    def protectSession(self, pw):
        self.spawn(self._switch_protection(True, pw))

    @Slot(str)
    def unprotectSession(self, pw):
        self.spawn(self._switch_protection(False, pw))

    async def _switch_protection(self, on: bool, pw: str):
        from .. import vault
        if not self.store or not self.gw:
            return
        while self.engine._busy:  # never swap the connection in the middle of a publication
            await asyncio.sleep(0.2)
        try:
            gw = await (self.store.protect(self.gw, pw) if on else self.store.unprotect(self.gw, pw))
        except vault.WrongPassword:
            self.toast.emit(self.t("sess_wrong"), "error")
            return
        except Exception as e:
            log.exception("session protection")
            self.toast.emit(str(e), "error")
            return
        self.set_gateway(gw)
        try:
            await gw.connect()
        except Exception:
            log.exception("reconnect after protection change")
        self.sessionChanged.emit()
        self.toast.emit(self.t("sess_done_on" if on else "sess_done_off"), "info")

    @Slot(str)
    def submitPassword(self, pw):
        if self._password_future and not self._password_future.done():
            self._password_future.set_result(pw)

    async def _logged_in(self, animated: bool):
        me = await self.gw.get_me()
        prev = self.repo.account()
        if prev and prev.tg_user_id and prev.tg_user_id != me.id and self.repo.channels():
            QTimer.singleShot(1500, lambda: self.toast.emit(self.t("account_changed"), "error"))
        self.repo.save_account(me.id, me.name, me.premium, "")
        self._login_notice = ""
        self.engine.premium = me.premium
        av = os.path.join(self.avatars_dir, "me.jpg")
        av_png = os.path.join(self.avatars_dir, "me_sq.png")
        self._me = {"name": me.name, "avatar": "", "initials": initials(me.name), "color": color_for(me.id),
                    "premium": me.premium}
        self.meChanged.emit()
        self.refresh_all()
        self.set_screen("main")
        self.loginDone.emit(animated)
        self._engine_task = self.spawn(self.engine.run_forever())
        self.update_power()
        if await self.gw.download_avatar("me", av) and round_avatar(av, av_png):
            self._me = {**self._me, "avatar": file_url(av_png)}
            self.meChanged.emit()
        self.editorReset.emit()
        self.spawn(self._refresh_avatars())

    @Slot()
    def logout(self):
        self.spawn(self._logout())

    async def _logout(self):
        if self._engine_task:
            self._engine_task.cancel()
            self._engine_task = None
        await self.gw.logout()
        if self.store and self.store.protected():
            self.set_gateway(self.store.forget())
            self.sessionChanged.emit()
        self.update_power(force_off=True)
        self._qr_url = ""
        self.set_screen("login")
        self._set_login("connecting")
        await self._qr_loop()

    # ------------------------------------------------------------------ the account itself is refused
    def _on_account_problem(self):
        alert = self.engine.account_alert()
        if not alert:
            return
        if alert["code"] in ("auth_lost", "account_banned"):
            if self._relogin_task is None or self._relogin_task.done():
                self._relogin_task = self.spawn(self._relogin(alert["code"]))
            return
        self.update_power()
        self.refresh_all()
        self.accountAlertChanged.emit()
        self.trayMessage.emit(self.t(f"tray_{alert['code']}"))

    async def _relogin(self, code):
        """The login is no longer valid: back to the QR screen with an explanation. Chats and plans stay."""
        if self._engine_task:
            self._engine_task.cancel()
            self._engine_task = None
        old = self.gw
        try:
            await old.logout()  # Telethon: fails quietly when the key is already revoked
        except Exception:
            log.info("logout after a lost login failed", exc_info=True)
        if self.store:
            try:
                await old.close()
            except Exception:
                pass
            self.set_gateway(self.store.forget())  # the old session file is useless now
            self.sessionChanged.emit()
        self.update_power(force_off=True)
        self._login_notice = self.t(f"relogin_{code}")
        self.trayMessage.emit(self._login_notice)
        self._qr_url = ""
        self.set_screen("login")
        self._set_login("connecting")
        await self._qr_loop()

    @Property("QVariantMap", notify=accountAlertChanged)
    def accountAlert(self):
        a = self.engine.account_alert()
        if not a or a["code"] in ("auth_lost", "account_banned") or (a.get("at") or "") <= self.repo.get("account_alert_seen"):
            return {"show": False}
        when = dt_parse(a["at"])
        k = f"alert_{a['code']}"
        return {"show": True, "code": a["code"], "title": self.t(f"{k}_title"),
                "intro": self.t(f"{k}_intro", a.get("chat") or "", self._when_long(when)),
                "why": self.t(f"{k}_why"), "what": self.t(f"{k}_what"), "tech": a.get("detail") or a["code"]}

    @Slot()
    def ackAccountAlert(self):
        a = self.engine.account_alert()
        if a:
            self.repo.set("account_alert_seen", a.get("at") or "")
        self.accountAlertChanged.emit()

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
            })
        self.channels.set_items(rows)
        sel = self.repo.channel(self._selected) if self._selected else None
        self._sel_info = {
            "has": sel is not None, "id": sel.id if sel else 0, "title": sel.title if sel else "",
            "enabled": bool(sel.enabled) if sel else False, "deletePrevious": bool(sel.delete_previous) if sel else False,
            "own": bool(sel and self.content.has_own(sel.id)),
        }
        self._stats = {"active": len([c for c in all_chs if c.enabled]), "total": len(all_chs),
                       "errors": len([c for c in all_chs if c.last_status == "error"]),
                       "groups": len([c for c in all_chs if c.kind != "channel"]),
                       "channels": len([c for c in all_chs if c.kind == "channel"]),
                       "ownCount": len([c for c in all_chs if self.content.has_own(c.id)])}
        self.channelsChanged.emit()

    @Property("QVariantMap", notify=channelsChanged)
    def selectedInfo(self):
        return getattr(self, "_sel_info", {"has": False})

    @Property("QVariantMap", notify=channelsChanged)
    def channelStats(self):
        return getattr(self, "_stats", {"active": 0, "total": 0, "errors": 0, "groups": 0, "channels": 0, "ownCount": 0})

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

    @Property("QVariantMap", notify=stateChanged)
    def bar(self):
        return self._bar

    # ------------------------------------------------------------------ editor (п.5, 7)
    def _editor_cid(self):
        return self._selected if (self._tab == "channel" and self._selected and self.mode == "detailed") else 0

    def refresh_editor(self):
        cid = self._editor_cid()
        g = self.repo.global_post()
        texts, own_text = self.content.variants(cid or None)
        self._variant = max(0, min(self._variant, len(texts) - 1))
        text = texts[self._variant]
        atts, own_atts = self.content.attachments_for(cid or None, self._variant)
        if cid:
            ch = self.repo.channel(cid)
            caption = bool(ch.caption_mode_override) if ch.caption_mode_override is not None else bool(g.caption_mode)
        else:
            ch, own_atts = None, False
            caption = bool(g.caption_mode)
        # text and pictures of this variant: own ones, «as in variant N» (only variants with their own can be
        # picked) or, in a chat, those of a general variant (key < -1: general variant -key-2)
        n_gen = len(self.content.variants(None)[0]) if cid else 0
        v = self._variant

        def options(choice, own_key, as_key, gen_key, gen_one):
            opts = [{"key": -1, "label": self.t(own_key)}] + [
                {"key": j, "label": self.t(as_key, j + 1)} for j in range(len(texts))
                if j != v and choice(cid or None, j) is None]
            opts += [{"key": -(g + 2), "label": self.t(gen_one) if n_gen == 1 else self.t(gen_key, g + 1)}
                     for g in range(n_gen)]
            return opts

        def key(c):  # content: None own, k ≥ 0, k < 0 general → UI: -1 own, k, -(g+2) general
            return -1 if c is None else (c if c >= 0 else c - 1)

        def hint(c, as_key, gen_key, gen_one):
            if c is None:
                return ""
            if c >= 0:
                return self.t(as_key, c + 1)
            return self.t(gen_one) if n_gen == 1 else self.t(gen_key, -c)

        text_c = self.content.text_choice(cid or None, v)
        media_c = self.content.media_choice(cid or None, v)
        text_opts = options(self.content.text_choice, "text_src_own", "text_src_as", "text_src_gen", "text_src_gen1")
        media_opts = options(self.content.media_choice, "media_own", "media_as", "media_gen", "media_gen1")
        add_opts = [{"key": "empty", "label": self.t("add_variant_empty")}] + [
            {"key": f"copy:{j}", "label": self.t("add_copy", j + 1)} for j in range(len(texts))] + [
            {"key": f"gen:{g}", "label": self.t("add_gen1") if n_gen == 1 else self.t("add_gen", g + 1)}
            for g in range(n_gen)]
        has_spin = spin.has_spin(text)
        post = self.content.effective_post(cid or None, self._variant)
        post.text, post.caption_mode = spin.longest(text) if has_spin else text, caption
        n, lim, ok = posting.check(post, self.engine.premium)
        shown = spin.spin(text, random.Random(self._preview_seed)) if has_spin else text
        att_rows = [{"id": a.id, "url": file_url(a.file_path), "kind": a.kind, "name": a.name or os.path.basename(a.file_path),
                     "size": fmt_size(a.size or 0), "missing": not os.path.isfile(a.file_path)} for a in atts]
        media = [a for a in att_rows if a["kind"] in ("photo", "video")]
        docs = [a for a in att_rows if a["kind"] == "document"]
        from ..textfmt import to_html
        self._editor = {
            "isChannel": bool(cid), "channelTitle": ch.title if ch else "",
            "text": text, "ownText": own_text, "ownAtts": own_atts, "caption": caption,
            "canRevert": bool(cid and self.content.has_own(cid)),
            "textFrom": key(text_c), "textOptions": text_opts,
            "textHint": hint(text_c, "text_hint_as", "text_hint_gen", "text_hint_gen1"),
            "mediaHint": hint(media_c, "media_shared_hint", "media_hint_gen", "media_hint_gen1"),
            "addOptions": add_opts,
            "count": n, "limit": lim, "tooLong": n > lim, "atts": att_rows,
            "variant": self._variant, "variants": len(texts), "spin": has_spin,
            "mediaFrom": key(media_c), "mediaOptions": media_opts,
            "combos": spin.count(text) if has_spin else 1,
            "captionLimit": posting.CAPTION_LIMIT_PREMIUM if self.engine.premium else posting.CAPTION_LIMIT,
            "deletePrevious": bool(ch.delete_previous) if ch else False,
            "previewHtml": to_html(shown.strip()), "media": media, "docs": docs,
            "previewEmpty": not text.strip() and not att_rows,
            "missing": sum(1 for a in att_rows if a["missing"]),
            "time": datetime.now().strftime("%H:%M"),
        }
        self.editorChanged.emit()

    @Slot(QObject)
    def attachHighlighter(self, qdoc):
        from .highlight import MarkupHighlighter
        doc = qdoc.textDocument() if hasattr(qdoc, "textDocument") else None
        if doc is not None:
            self._highlighter = MarkupHighlighter(doc)

    @Slot(str)
    def setTab(self, tab):
        self.activateTab("general" if tab == "general" else f"ch:{self._selected}" if self._selected else "general")

    # ------------------------------------------------------------------ IDE-like tabs in the centre
    @Property("QVariantList", notify=tabsChanged)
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

    @Property(str, notify=tabsChanged)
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

    @Slot(str)
    def closeTab(self, key):
        if key == "general" or key not in self._tabs:
            return
        i = self._tabs.index(key)
        self._tabs.remove(key)
        if self._active == key:
            self._active = self._tabs[max(0, i - 1)]
            self._apply_active()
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

    @Slot(str)
    def editText(self, text):
        cid = self._editor_cid()
        cur = self._editor.get("text")
        if text == cur:
            return
        self.content.set_variant(cid or None, self._variant, text)
        self.refresh_editor()
        if cid:
            self.refresh_channels()

    # ---- text variants
    @Slot(int)
    def setVariant(self, i):
        if i != self._variant:
            self._variant = i
            self.refresh_editor()
            self.editorReset.emit()

    @Slot()
    def addVariant(self):
        self.addVariantFrom(f"copy:{self._variant}")

    @Slot(str)
    def addVariantFrom(self, how):
        """«empty», «copy:N» (variant N of this tab) or «gen:N» (general variant N, in a chat)."""
        cid = self._editor_cid()
        kind, _, n = how.partition(":")
        if kind == "gen" and cid:
            self._variant = self.content.add_variant(cid, general=int(n))
        else:
            self._variant = self.content.add_variant(cid or None, int(n) if kind == "copy" else None)
        self.refresh_editor()
        self.editorReset.emit()
        if cid:
            self.refresh_channels()

    @Slot(int)
    def removeVariant(self, i):
        cid = self._editor_cid()
        self.content.remove_variant(cid or None, i)
        if self._variant >= i:
            self._variant = max(0, self._variant - 1)
        self.refresh_editor()
        self.editorReset.emit()

    @staticmethod
    def _choice(k):
        """UI key → content choice: -1 own, k ≥ 0 variant k, -(g+2) general variant g."""
        return None if k == -1 else (k if k >= 0 else k + 1)

    @Slot(int)
    def setMediaFrom(self, k):
        cid = self._editor_cid()
        self.content.set_media_source(cid or None, self._variant, self._choice(k))
        self.refresh_editor()
        if cid:
            self.refresh_channels()

    @Slot(int)
    def setTextFrom(self, k):
        cid = self._editor_cid()
        self.content.set_text_source(cid or None, self._variant, self._choice(k))
        self.refresh_editor()
        self.editorReset.emit()
        if cid:
            self.refresh_channels()

    @Slot()
    def reshufflePreview(self):
        self._preview_seed += 1
        self.refresh_editor()

    @Slot(bool)
    def setCaptionMode(self, on):
        cid = self._editor_cid()
        if cid:
            self.content.set_channel_caption_mode(cid, on)
        else:
            self.repo.set_global_caption_mode(on)
        self.refresh_editor()

    @Slot("QVariantList")
    def addFiles(self, urls):
        cid = self._editor_cid()
        for u in urls:
            path = QUrl(u).toLocalFile() if isinstance(u, str) and u.startswith("file:") else (
                u.toLocalFile() if isinstance(u, QUrl) else str(u))
            if path and os.path.isfile(path):
                self.content.add_file(cid, path, self._variant)
        self.refresh_editor()
        self.refresh_channels()

    @Slot(int)
    def removeAttachment(self, att_id):
        self.content.remove_file(self._editor_cid(), att_id, self._variant)
        self.refresh_editor()
        self.refresh_channels()

    @Slot(int, int)
    def moveAttachment(self, a, b):
        self.content.move_file(self._editor_cid(), a, b, self._variant)
        self.refresh_editor()

    @Slot()
    def applyGeneral(self):
        cid = self._editor_cid()
        if cid:
            self.content.apply_global_to_channel(cid)
            self.refresh_editor()
            self.editorReset.emit()
            self.refresh_channels()

    @Slot(result="QVariantMap")
    def ownInfo(self):
        own = self.content.channels_with_own()
        return {"count": len(own), "names": ", ".join(c.title for c in own)}

    @Slot(bool, bool)
    def applyAll(self, text, atts):
        self.content.apply_global_to_all(text, atts)
        self.refresh_editor()
        self.editorReset.emit()
        self.refresh_channels()

    @Slot(bool)
    def setDeletePrevious(self, on):
        cid = self._editor_cid()
        if cid:
            self.repo.update_channel(cid, delete_previous=int(on))
            self.refresh_editor()
            self.refresh_channels()

    @Slot()
    def sendTest(self):
        self.spawn(self._send_test())

    async def _send_test(self):
        cid = self._editor_cid() or None
        try:
            await self.engine.send_test(cid, self._variant)
            self.toast.emit(self.t("test_sent"), "info")
        except errors.SendError as e:
            self.toast.emit(self.t("test_failed", self._err_text(e.code, max(1, e.seconds // 60), str(e))), "error")
        except Exception as e:
            self.toast.emit(self.t("test_failed", str(e)), "error")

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

    # ------------------------------------------------------------------ channels
    @Slot(str)
    def setSearch(self, q):
        self._search = q
        self.refresh_channels()

    @Slot(int)
    def selectChannel(self, cid):
        if self.mode == "detailed":
            self.activateTab(f"ch:{cid}" if cid else "general")
        else:
            self._selected = cid
            self._apply_active()

    @Slot(int, bool)
    def setChannelEnabled(self, cid, on):
        self.engine.set_channel_enabled(cid, on)
        self.refresh_all()

    @Slot(int)
    def removeChannel(self, cid):
        self.repo.remove_channel(cid)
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

    @Property(bool, notify=dialogsChanged)
    def dialogsLoading(self):
        return self._dlg_loading

    @Property(int, notify=dialogsChanged)
    def dialogsChecked(self):
        return len(self._dlg_checked)

    @Property(str, notify=dialogsChanged)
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

    @Slot(int)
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
        n_enabled = len([c for c in self.repo.channels() if c.enabled])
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
            runs = self.repo.active_runs(cid)
            run = runs[0] if runs else None
        else:
            run = self.engine.next_publication()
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
            "pickedDays": [{"n": i + 1, "date": d.isoformat(),
                            "label": f"{self.t('wd_abbr').split(',')[d.weekday()]} {d:%d.%m.%Y}",
                            "time": t_str(s.date_times[d]) if d in s.date_times else ""}
                           for i, d in enumerate(self._picked_days(cid, s))],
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

    @Property("QVariantMap", notify=bigCalendarChanged)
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
        for ch in own_scope + common_scope[:1]:
            s = self.engine.schedule_for(ch)
            ids = {ch.id} if ch.id not in common_ids else common_ids
            planned_cycles = {cycle_index(s, dt_parse(r.original_planned_at or r.planned_at).date())
                              for r in self.repo.active_runs() if r.channel_id in ids}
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
                rows.append({"time": t.strftime("%H:%M"), "channel": name, "status": st, "statusText": label})
            cells.append({"day": d.day, "date": d.isoformat(), "inMonth": d.month == first.month,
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
        return {dt_parse(r.planned_at).date() for r in self.repo.active_runs()
                if r.channel_id in ids and dt_parse(r.planned_at).date() >= today}

    @Property("QVariantMap", notify=planCalendarChanged)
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
            picked = {d for d in mine if d >= today}
        order = {d: i + 1 for i, d in enumerate(sorted(d for d in picked if d >= today))}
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
        cells = []
        for d in days:
            items = [{"time": dt_parse(r.planned_at).strftime("%H:%M"), "channel": chans[r.channel_id].title,
                      "mine": r.channel_id in mine_ids, "status": r.status}
                     for r in sorted(mine.get(d, []) + others.get(d, []), key=lambda r: r.planned_at)]
            cells.append({"day": d.day, "date": d.isoformat(), "inMonth": d.month == first.month, "today": d == today,
                          "state": state[d], "picked": d in picked, "window": d in window and d not in picked,
                          "n": order.get(d, 0),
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

    # ------------------------------------------------------------------ chats switched off automatically
    @Property("QVariantList", notify=noticesChanged)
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

    @Slot(str)
    def copyText(self, text):
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.clipboard().setText(text)

    # ------------------------------------------------------------------ journal (п.3.3)
    @Slot(int)
    def setJournalChannel(self, cid):
        self._j_channel = cid
        self.refresh_journal()

    @Slot(str)
    def setJournalStatus(self, st):
        self._j_status = st
        self.refresh_journal()

    @Property("QVariantList", notify=journalChanged)
    def journalChannels(self):
        return [{"id": 0, "title": self.t("all_channels")}] + [{"id": c.id, "title": c.title}
                                                               for c in self.repo.channels()]

    @Property("QVariantList", notify=journalChanged)
    def journalStatuses(self):
        return [{"id": k, "title": self.t(t)} for k, t in (("", "all_statuses"), ("planned", "st_planned"),
                ("rescheduled", "st_rescheduled"), ("sent", "st_sent"), ("sent_late", "st_sent_late"),
                ("error", "st_error"), ("skipped", "st_skipped"))]

    @Property("QVariantList", notify=journalChanged)
    def recentHistory(self):
        return self.history.items()[:3]

    @Slot()
    def markErrorsSeen(self):
        self.repo.mark_errors_seen()
        self.stateChanged.emit()

    def _row_base(self, r, ch):
        return {"id": r.id, "channel": ch.title, "avatar": file_url(ch.avatar_path), "initials": initials(ch.title),
                "color": color_for(ch.tg_peer_id)}

    @staticmethod
    def _done_status(r) -> str:
        return "sent_late" if r.status == "sent" and r.original_planned_at and r.note != "send_now" else r.status

    def _done_texts(self, r, n_variants: int = 1, views: bool = True) -> tuple[str, list[str]]:
        """What went wrong (or why skipped) and the small extras of a finished publication."""
        err = self._err_text(r.error, r.error_arg, r.note) if r.status == "error" else ""
        if r.status == "sent" and r.note == "delete_failed":
            err = self.t("err_delete_failed")
        if r.status == "skipped":
            err = self.t({"missed_too_close": "note_missed_too_close", "limit_skip": "note_limit_skip"}.get(
                r.note or "", "note_missed_skip"))
        extra = []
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

    def refresh_journal(self):
        chans = {c.id: c for c in self.repo.channels()}
        detailed = self.mode == "detailed"
        up, hist, probs = [], [], []
        active = list(self.repo.active_runs())
        # which variant each upcoming post gets (in-turn order): the chat's posts in time order
        nxt: dict[int, list] = {}
        for cid in {r.channel_id for r in active if r.channel_id in chans}:
            mine = sorted((r for r in active if r.channel_id == cid), key=lambda r: r.planned_at)
            seq = self.content.upcoming_variants(cid, len(mine))
            if seq:
                nxt.update({r.id: v for r, v in zip(mine, seq)})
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
            elif r.note == "send_now":
                note = self.t("note_send_now")
            own = detailed and self.content.has_own(ch.id)
            var = self.t("variant_n_lower", nxt[r.id] + 1) if r.id in nxt else ""
            details = " · ".join(x for x in (self._countdown(t), self.t("label_own" if own else "label_shared"), var, note)
                                 if x)
            up.append({**self._row_base(r, ch), "when": self._when_long(t), "date": t.strftime("%d.%m %H:%M"),
                       "countdown": self._countdown(t), "status": r.status, "statusText": self.t(f"st_{r.status}"),
                       "note": note, "details": details})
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
            row = {**self._row_base(r, ch), "when": self._when_long(t), "date": t.strftime("%d.%m %H:%M"),
                   "status": st, "statusText": self.t(f"st_{st}"), "errorText": err, "link": r.link or "",
                   "details": " · ".join(x for x in [err] + extra if x)}
            hist.append(row)
            if st == "error":
                probs.append(row)
        if self._j_status and self._j_status != "error":
            probs = []
        self.upcoming.set_items(up)
        self.history.set_items(hist)
        self.problems.set_items(probs)
        self.journalChanged.emit()

    @Slot(str)
    def openLink(self, url):
        if url:
            QDesktopServices.openUrl(QUrl(url))

    # ------------------------------------------------------------------ шаблоны объявлений
    @Property("QVariantList", notify=templatesChanged)
    def templates(self):
        return self._templates

    def refresh_templates(self):
        from ..textfmt import to_plain
        out = []
        for t in self.repo.templates():
            files = self.repo.attachments("template", t.id)
            plain = " ".join(to_plain(t.text).split())
            when = dt_parse(t.used_at or t.created_at) if (t.used_at or t.created_at) else None
            out.append({"id": t.id, "name": t.name, "preview": plain[:160] + ("…" if len(plain) > 160 else ""),
                        "files": len(files), "filesText": self.plural("tpl_files", len(files)) if files else "",
                        "thumb": next((QUrl.fromLocalFile(a.file_path).toString() for a in files
                                       if a.kind == "photo" and os.path.isfile(a.file_path)), ""),
                        "when": self.t("tpl_used" if t.used_at else "tpl_created", when.strftime("%d.%m.%Y")) if when else "",
                        "empty": not plain and not files})
        if out != self._templates:
            self._templates = out
            self.templatesChanged.emit()

    @Slot(result="QVariantMap")
    def templateDraft(self):
        """What «Сохранить как шаблон» starts from: the suggested name and what goes in."""
        cid = self._editor_cid()
        texts = self.content.variants(cid or None)[0]
        text = texts[min(self._variant, len(texts) - 1)]
        files, _ = self.content.attachments_for(cid or None, self._variant)
        return {"name": self.content.default_template_name(text), "variant": self._variant + 1,
                "variants": len(texts), "files": len(files), "empty": not text.strip() and not files}

    @Slot(str, result=bool)
    def templateExists(self, name):
        return self.repo.template_by_name(name) is not None if name.strip() else False

    @Slot(str)
    def saveTemplate(self, name):
        cid = self._editor_cid()
        tid = self.content.save_template(name, cid or None, self._variant)
        self.refresh_templates()
        t = self.repo.template(tid)
        self.toast.emit(self.t("tpl_saved", t.name), "info")

    @Slot(int, bool)
    def applyTemplate(self, tid, as_new):
        """Into the variant open now (replacing its text and files) or into a new variant."""
        t = self.repo.template(tid)
        if t is None:
            return
        cid = self._editor_cid()
        if as_new:
            self._variant = self.content.add_variant(cid or None, None)
        self.content.apply_template(tid, cid or None, self._variant)
        self.refresh_templates()
        self.refresh_editor()
        self.editorReset.emit()
        self.refresh_channels()
        self.toast.emit(self.t("tpl_applied", t.name, self._variant + 1), "info")

    @Slot(int, str, result=bool)
    def renameTemplate(self, tid, name):
        ok = self.content.rename_template(tid, name)
        self.refresh_templates()
        return ok

    @Slot(int)
    def deleteTemplate(self, tid):
        self.content.delete_template(tid)
        self.refresh_templates()

    # ------------------------------------------------------------------ статистика
    @Property("QVariantMap", notify=statsChanged)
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
        self._report = {
            **s, "byDay": by_day, "problems": problems, "deltaText": delta, "deltaUp": (t["sent"] - p["sent"]) if p else 0,
            "rateText": f'{t["rate"]} %' if t["rate"] is not None else "—", "bestHour": best, "topHourCount": top,
            "bestText": self.t("stats_best", f"{best:02d}:00", f"{(best + 1) % 24:02d}:00") if best >= 0 else "",
            "periodText": self.t("stats_range", date.fromisoformat(s["start"]).strftime("%d.%m.%Y"),
                                 date.fromisoformat(s["end"]).strftime("%d.%m.%Y")),
            "channels": chans, "channel": self._stats_channel,
            "channelIndex": next((i for i, c in enumerate(chans) if c["id"] == self._stats_channel), 0),
            "empty": t["sent"] + t["errors"] + t["skipped"] == 0,
        }
        self.statsChanged.emit()

    # ------------------------------------------------------------------ «Опубликовать сейчас»
    @Slot(int)
    def sendNow(self, run_id):
        if self.engine.send_now(run_id):
            self.toast.emit(self.t("send_now_queued" if self.engine.enabled else "send_now_off"), "info")
        self.refresh_all()

    # ------------------------------------------------------------------ «Проверить чаты»
    @Property("QVariantMap", notify=chatCheckChanged)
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

    # ------------------------------------------------------------------ settings (п.3.4)
    @Property("QVariantMap", notify=settingsChanged)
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
        from .. import backup
        try:
            path = backup.export(self.repo, self._local(url))
            self.toast.emit(self.t("export_done", os.path.basename(path)), "info")
        except OSError as e:
            self.toast.emit(str(e), "error")

    @Slot("QVariant")
    def importSettings(self, url):
        from .. import backup
        try:
            backup.restore(self.repo, self.content.files_dir, self._local(url))
        except backup.BadBackup:
            self.toast.emit(self.t("import_bad"), "error")
            return
        except OSError as e:
            self.toast.emit(str(e), "error")
            return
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
    @Property("QVariantMap", notify=layoutChanged)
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
