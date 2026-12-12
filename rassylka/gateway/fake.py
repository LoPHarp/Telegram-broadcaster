"""Fake Telegram for --demo and tests: test chats, avatars, simulated errors."""
from __future__ import annotations

import asyncio
import itertools
import os

from .. import errors
from .base import ChatCheck, Dialog, MediaFile, Me, QrToken, SentLog, TelegramGateway

DEMO_DIALOGS = [
    # peer_id, title, kind, members, can_post, has_avatar
    (-1001000000001, "Объявления Кипр", "channel", 12400, True, True),
    (-1001000000002, "Работа Лимассол", "group", 8300, True, False),
    (-1001000000003, "Барахолка Пафос", "group", 6100, True, True),
    (-1001000000004, "Мой канал", "channel", 320, True, False),
    (-1001000000005, "Услуги Ларнака", "group", 4800, True, True),
    (-1001000000006, "Русские на Кипре", "group", 35200, True, False),
    (-1001000000007, "Аренда Кипр", "channel", 15100, True, True),
    (-1001000000008, "Кипр Чат", "group", 9600, True, False),
    (-1001000000009, "Арбитраж Кипр", "group", 2100, True, True),
    (-1001000000010, "Новости Никосии", "channel", 54000, False, True),  # no post rights → hidden
    (777000111, "Мама", "private", 0, False, False),  # private chat → hidden
]


class FakeGateway(TelegramGateway):
    def __init__(self, *, require_password: bool = False, password: str = "demo",
                 login_delay: float = 2.5, authorized: bool = False, premium: bool = False,
                 send_delay: float = 0.0):
        self.require_password = require_password
        self.password = password
        self.login_delay = login_delay
        self.authorized = authorized
        self.premium = premium
        self.send_delay = send_delay
        self.sent: list[SentLog] = []
        self.deleted: list[tuple] = []
        self.failures: dict = {}  # peer_id -> list of exceptions raised by the next sends (FIFO)
        self.permanent: dict = {}  # peer_id -> exception raised on every send
        self.delete_fail: set = set()
        self._ids = itertools.count(1000)
        self._qr_n = 0
        self._password_stage = False
        self.connect_failures = 0  # the next N connects fail as «no network» (startup without internet)
        self.connects = 0
        self.checks: dict = {}  # peer_id -> ChatCheck or exception for check_chat (default: everything allowed)
        self.check_requests = 0

    async def connect(self):
        self.connects += 1
        if self.connect_failures > 0:
            self.connect_failures -= 1
            raise errors.NetworkError("offline")

    async def is_authorized(self):
        return self.authorized

    async def qr_start(self):
        self._qr_n += 1
        return QrToken(url=f"tg://login?token=DEMO-{self._qr_n}-c2NhbiBtZSBpbiBkZW1v", expires_in=30)

    async def qr_wait(self, timeout):
        if self.login_delay is None or self.login_delay > timeout:
            await asyncio.sleep(timeout)
            return "expired"
        await asyncio.sleep(self.login_delay)
        if self.require_password:
            self._password_stage = True
            return "password"
        self.authorized = True
        return "ok"

    async def submit_password(self, password):
        await asyncio.sleep(0.3)
        if password != self.password:
            raise errors.WrongPassword()
        self.authorized = True

    async def get_me(self):
        return Me(id=42, name="Алексей", premium=self.premium)

    async def logout(self):
        self.authorized = False

    async def list_dialogs(self):
        await asyncio.sleep(0.2)
        return [Dialog(p, t, k, m) for p, t, k, m, can, _ in DEMO_DIALOGS if can and k != "private"]

    async def download_avatar(self, peer_id, dest):
        if peer_id == "me":
            return _make_avatar(dest, 42, face=True)
        for p, *_rest, has in DEMO_DIALOGS:
            if p == peer_id and has:
                return _make_avatar(dest, p)
        return False

    def _maybe_fail(self, peer_id):
        q = self.failures.get(peer_id)
        if q:
            exc = q.pop(0)  # None in the queue = this call goes through (fail a later step of a post)
            if exc is not None:
                raise exc
            return
        if peer_id in self.permanent:
            raise self.permanent[peer_id]

    async def send_album(self, peer_id, files: list[MediaFile], caption):
        if self.send_delay:
            await asyncio.sleep(self.send_delay)
        self._maybe_fail(peer_id)
        ids = [next(self._ids) for _ in files]
        self.sent.append(SentLog(peer_id, "album", list(files), caption, None, ids))
        return ids

    async def send_text(self, peer_id, text, reply_to=None):
        if self.send_delay:
            await asyncio.sleep(self.send_delay)
        self._maybe_fail(peer_id)
        mid = next(self._ids)
        self.sent.append(SentLog(peer_id, "text", [], text, reply_to, [mid]))
        return mid

    def export_session(self):
        return "demo-session" if self.authorized else None

    async def check_chat(self, peer_id):
        self.check_requests += 1
        c = self.checks.get(peer_id)
        if isinstance(c, Exception):
            raise c
        if c is None and peer_id in self.permanent:  # the demo's «writing forbidden» chat
            e = self.permanent[peer_id]
            if isinstance(e, errors.ChatNotFound):
                raise e
            return ChatCheck(can_post=False)
        return c or ChatCheck()

    async def get_views(self, peer_id, ids):
        self.views_requests = getattr(self, "views_requests", 0) + 1
        # demo: grows with the message id so the journal shows believable numbers
        members = next((m for p, _t, _k, m, *_r in DEMO_DIALOGS if p == peer_id), 1000)
        return {i: int(members * (0.08 + (i % 7) / 50)) for i in ids}

    async def delete_messages(self, peer_id, ids):
        if peer_id in self.delete_fail:
            raise errors.DeleteFailed()
        self.deleted.append((peer_id, list(ids)))


def _make_avatar(dest: str, seed: int, face: bool = False) -> bool:
    try:
        from PIL import Image, ImageDraw, ImageFilter
    except ImportError:
        return False
    import random
    rnd = random.Random(seed)
    size = 160
    img = Image.new("RGB", (size, size))
    d = ImageDraw.Draw(img)
    if face:
        for y in range(size):
            v = int(120 + 60 * y / size)
            d.line([(0, y), (size, y)], fill=(v, v - 10, v - 25))
        d.ellipse([45, 30, 115, 105], fill=(222, 184, 160))
        d.pieslice([20, 100, 140, 220], 180, 360, fill=(40, 44, 52))
        d.chord([45, 22, 115, 70], 180, 360, fill=(70, 50, 40))
    else:
        top = (rnd.randint(30, 120), rnd.randint(90, 170), rnd.randint(150, 230))
        bottom = (rnd.randint(160, 230), rnd.randint(140, 200), rnd.randint(100, 170))
        for y in range(size):
            t = y / size
            d.line([(0, y), (size, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
        for _ in range(6):
            x, y, r = rnd.randint(0, size), rnd.randint(60, size), rnd.randint(10, 40)
            c = (rnd.randint(200, 255), rnd.randint(200, 255), rnd.randint(200, 255))
            d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        img = img.filter(ImageFilter.GaussianBlur(2))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    img.save(dest, "JPEG", quality=88)
    return True
