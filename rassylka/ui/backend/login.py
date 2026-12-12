"""Login (QR, two-step password, app password), connection retries, the account refused."""
from __future__ import annotations

import asyncio
import logging
import os
import re
import time as _time

from PySide6.QtCore import Property, QTimer, Slot

from ... import errors
from ...db import dt_parse
from .common import RETRY_STEPS, Signals, color_for, file_url, initials, round_avatar

log = logging.getLogger(__name__)


class LoginPart(Signals):
    @Property(str, notify=Signals.loginChanged)
    def loginState(self):
        return self._login_state

    @Property(str, notify=Signals.loginChanged)
    def loginError(self):
        return self._login_error

    @Property(str, notify=Signals.loginChanged)
    def loginNotice(self):
        return self._login_notice

    @Property(str, notify=Signals.loginChanged)
    def qrSource(self):
        return f"image://qr/{self._qr_seq}" if self._qr_url else ""

    def qr_url(self):
        return self._qr_url

    @Property("QVariantMap", notify=Signals.meChanged)
    def me(self):
        return self._me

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
        from ...app import save_api_keys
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

    @Property(float, notify=Signals.loginChanged)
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
        from ... import vault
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

    @Slot(str)
    def unlockSession(self, pw):
        if self._unlock_future and not self._unlock_future.done():
            self._unlock_future.set_result(pw)

    @Slot()
    def forgetSession(self):
        if self._unlock_future and not self._unlock_future.done():
            self._unlock_future.set_result(None)

    @Property(bool, notify=Signals.sessionChanged)
    def sessionProtected(self):
        return bool(self.store and self.store.protected())

    @Property(bool, notify=Signals.sessionChanged)
    def sessionCanProtect(self):
        return self.store is not None

    @Slot(str)
    def protectSession(self, pw):
        self.spawn(self._switch_protection(True, pw))

    @Slot(str)
    def unprotectSession(self, pw):
        self.spawn(self._switch_protection(False, pw))

    async def _switch_protection(self, on: bool, pw: str):
        if not self.store or not self.gw:
            return
        self.engine.hold = True  # no new publication starts while the connection is swapped
        try:
            await self.engine.wait_idle()  # and the one on its way finishes first
            await self._swap_protection(on, pw)
        finally:
            self.engine.hold = False
            self.engine.notify("settings")

    async def _swap_protection(self, on: bool, pw: str):
        from ... import vault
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
        # a publication on its way finishes first (cut off, it would come back as «interrupted, check the chat»)
        self.engine.hold = True
        try:
            await self.engine.wait_idle(30)
        finally:
            self.engine.hold = False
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

    @Property("QVariantMap", notify=Signals.accountAlertChanged)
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
