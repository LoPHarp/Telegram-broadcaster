"""Films the video for the README: the demo app (invented chats, no Telegram) on a stage with a camera, a drawn
cursor, captions and a phone that shows what the app has just posted.

    python tools/film.py ru media/ru        # → demo.mp4 (1920 × 1080, needs ffmpeg)
    python tools/film.py en media/en
    python tools/film.py ru out intro,random    # only some scenes
"""
import asyncio
import contextlib
import math
import os
import queue
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_SCALE_FACTOR"] = "2"             # the window is grabbed twice as sharp, so the camera can come close
os.environ["RASSYLKA_DATA_DIR"] = tempfile.mkdtemp(prefix="rassylka-film-")  # never the real data

import showcase  # noqa: E402
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter,  # noqa: E402
                           QPainterPath, QPen, QPolygonF, QRadialGradient, QTransform)
from PySide6.QtQml import QQmlEngine, QQmlExpression  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from rassylka.app import App  # noqa: E402

LANG = sys.argv[1] if len(sys.argv) > 1 else "ru"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "media" / LANG
ONLY = sys.argv[3].split(",") if len(sys.argv) > 3 else []
W, H, FPS = 1920, 1080, 30
AW, AH, BASE = 1440, 900, 0.99                  # the app's window and its size on the stage
SAY = {
    "ru": {"name": "Рассыльщик", "slogan": "Объявления в Telegram по расписанию, от вашего аккаунта",
           "calendar": "Весь месяц публикаций на одном экране", "next": "И следующий тоже",
           "editor": "Пишете объявление один раз", "roll": "Подстановки меняют слова в каждом посте",
           "random": "Каждый чат получает немного другой текст", "time": "Время выбирает кубик, в ваших пределах",
           "spread": "«Раскидать»: посты сами разлетаются по дням", "done": "«Готово»: каждый пост улетел в свой день",
           "settings": "Настройки: паузы, часы активности, вид окна", "drag": "Или перетащите пост мышью",
           "wait": "Пост ждёт своего времени", "timer": "Время подошло: пост ушёл в Telegram сам", "pause": "Между чатами пауза, как у живого человека",
           "stats": "Статистика: дни, часы, просмотры, чаты", "looks": "Четыре вида окна, тёмная и светлая тема",
           "end": "Windows и Linux  ·  Python, Qt Quick, Telethon", "subs": "подписчиков", "today": "сегодня",
           "sent": "опубликовано", "next_post": "следующий пост"},
    "en": {"name": "Telegram broadcaster", "slogan": "Scheduled Telegram ads, posted from your own account",
           "calendar": "A whole month of posts on one screen", "next": "And the next one too",
           "editor": "Write the ad once", "roll": "Substitutions change the words in every post",
           "random": "Every chat gets a slightly different text", "time": "A die picks the time, within your limits",
           "spread": "Auto-spread: the posts fly to their days", "done": "Done: every post is on its way to its day",
           "settings": "Settings: pauses, active hours, the look of the window", "drag": "Or drag a post with the mouse",
           "wait": "A post waits for its time", "timer": "Time is up: the post goes to Telegram by itself", "pause": "A pause between chats, as a person would do",
           "stats": "Statistics: days, hours, views, chats", "looks": "Four layouts, a dark and a light theme",
           "end": "Windows and Linux  ·  Python, Qt Quick, Telethon", "subs": "subscribers", "today": "today",
           "sent": "published", "next_post": "next post"},
}[LANG]


def ease(k):
    k = max(0.0, min(1.0, k))
    return k * k * k * (k * (6 * k - 15) + 10)


def out_back(k):
    k = max(0.0, min(1.0, k)) - 1
    return 1 + 2.2 * k ** 3 + 1.2 * k ** 2


def rrect(x, y, w, h, r):
    p = QPainterPath()
    p.addRoundedRect(QRectF(x, y, w, h), r, r)
    return p


class Film:
    def __init__(self, app):
        self.app, self.win, self.b = app, app.window, app.backend
        self.pos, self.down, self.cursor = QPointF(AW * 0.6, AH * 0.6), 0.0, False
        self.cam = [AW / 2, AH / 2, 1.0]        # where it looks (window coordinates) and how close
        self.at = [W / 2, 492.0]                # where that point stands on the stage
        self.show_app = 0.0
        self.layers = []                        # painters of a scene: fn(p, now)
        self.caption, self.cap_t, self.old, self.old_t = "", 0.0, "", 0.0
        self.now = 0.0
        self.svg = QSvgRenderer(str(ROOT / "rassylka/assets/icon.svg"))
        self.family = app.env.fontFamily
        self.back = self.backdrop()
        self.shadow = self.make_shadow()
        OUT.mkdir(parents=True, exist_ok=True)
        self.path = OUT / "demo.mp4"
        self.master = Path(tempfile.mkdtemp(prefix="rassylka-film-")) / "master.mkv"
        self.ff = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
             "-i", "-", "-c:v", "libx264", "-qp", "8", "-preset", "ultrafast", str(self.master)], stdin=subprocess.PIPE)
        self.queue = queue.Queue(maxsize=24)
        self.writer = threading.Thread(target=self.write, daemon=True)
        self.writer.start()
        self.on, self.t0, self.n, self.drawn = False, 0.0, 0, 0
        self.timer = QTimer()
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.frame)

    # ---- the stage
    def backdrop(self):
        im = QImage(W, H, QImage.Format.Format_RGB32)
        p = QPainter(im)
        g = QLinearGradient(0, 0, W, H)
        for at, c in ((0, "#0B1024"), (0.5, "#0E1633"), (1, "#0A1A2E")):
            g.setColorAt(at, QColor(c))
        p.fillRect(im.rect(), g)
        for x, y, r, c in ((260, 120, 760, "#5B3FD6"), (1700, 980, 860, "#1277B8"), (1500, 60, 560, "#2F6BEB")):
            g = QRadialGradient(x, y, r)
            a, b = QColor(c), QColor(c)
            a.setAlpha(120)
            b.setAlpha(0)
            g.setColorAt(0, a)
            g.setColorAt(1, b)
            p.fillRect(im.rect(), g)
        p.end()
        return im

    @staticmethod
    def make_shadow():
        """A blurred rectangle, stretched under the window."""
        im = QImage(400, 280, QImage.Format.Format_ARGB32_Premultiplied)
        im.fill(Qt.GlobalColor.transparent)
        p = QPainter(im)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(30):
            p.setBrush(QColor(0, 0, 0, 9))
            p.drawPath(rrect(i, i, 400 - 2 * i, 280 - 2 * i, 40 - i))
        p.end()
        return im

    def font(self, px, weight=QFont.Weight.Normal):
        f = QFont(self.family)
        f.setPixelSize(max(1, round(px)))
        f.setWeight(weight)
        return f

    def text(self, p, x, y, w, h, s, px, color="#FFFFFF", weight=QFont.Weight.Normal, align=Qt.AlignmentFlag.AlignLeft):
        p.setFont(self.font(px, weight))
        p.setPen(QColor(color))
        p.drawText(QRectF(x, y, w, h), int(align | Qt.AlignmentFlag.AlignVCenter), s)

    def to_stage(self, x, y):
        z = BASE * self.cam[2]
        return self.at[0] + (x - self.cam[0]) * z, self.at[1] + (y - self.cam[1]) * z

    def say(self, key):
        text = SAY.get(key, "")
        if text != self.caption:
            self.old, self.old_t, self.caption, self.cap_t = self.caption, self.now, text, self.now

    def start(self):
        self.on, self.t0 = True, time.monotonic()
        self.timer.start(1000 // FPS)

    def frame(self):
        """One picture; repeated when drawing was slow, so that the video keeps the real speed."""
        if not self.on:
            return
        self.now = time.monotonic() - self.t0
        due = int(self.now * FPS) + 1 - self.n
        if due <= 0:
            return
        img = QImage(W, H, QImage.Format.Format_RGB32)
        p = QPainter(img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.TextAntialiasing)
        p.drawImage(0, 0, self.back)
        if self.show_app > 0:
            shot = self.win.grabWindow()
            shot.setDevicePixelRatio(1)
            z = BASE * self.cam[2]
            x, y = self.to_stage(0, 0)
            k = ease(self.show_app)
            y += (1 - k) * 90
            p.setOpacity(k)
            m = 46 * z
            p.drawImage(QRectF(x - m, y - m + 16 * z, AW * z + 2 * m, AH * z + 2 * m), self.shadow)
            brush = QBrush(shot)
            brush.setTransform(QTransform(z / 2, 0, 0, z / 2, x, y))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(brush)
            p.drawPath(rrect(x, y, AW * z, AH * z, 12 * z))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 40), 1.2))
            p.drawPath(rrect(x, y, AW * z, AH * z, 12 * z))
            p.setOpacity(1)
        for fn in list(self.layers):
            p.save()
            fn(p, self.now)
            p.restore()
        if self.cursor and self.show_app >= 1:
            self.draw_cursor(p)
        self.draw_caption(p)
        p.end()
        self.queue.put((img, due))
        self.n += due
        self.drawn += 1

    def draw_cursor(self, p):
        x, y = self.to_stage(self.pos.x(), self.pos.y())
        s = 1.5 + 0.25 * (self.cam[2] - 1)
        if self.down > 0:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(110, 170, 255, 110))
            p.drawEllipse(QPointF(x, y), 24, 24)
        p.setPen(QPen(QColor(10, 14, 28), 1.6))
        p.setBrush(QColor("white"))
        p.drawPolygon(QPolygonF([QPointF(x + a * s, y + b * s) for a, b in
                                 ((0, 0), (0, 19), (4.6, 14.8), (7.8, 22), (11, 20.6), (7.9, 13.6), (14, 13.4))]))

    def draw_caption(self, p):
        for text, k, up in ((self.old, 1 - (self.now - self.old_t) / 0.25, -14), (self.caption, (self.now - self.cap_t - 0.15) / 0.45, 26)):
            k = ease(k)
            if not text or k <= 0:
                continue
            f = self.font(38, QFont.Weight.DemiBold)
            w = QFontMetricsF(f).horizontalAdvance(text) + 76
            y = 974 + (1 - k) * up
            p.setOpacity(k)
            p.setPen(QPen(QColor(255, 255, 255, 46), 1.2))
            p.setBrush(QColor(12, 18, 40, 226))
            p.drawPath(rrect((W - w) / 2, y, w, 72, 36))
            self.text(p, 0, y - 1, W, 72, text, 38, weight=QFont.Weight.DemiBold, align=Qt.AlignmentFlag.AlignHCenter)
            p.setOpacity(1)

    def write(self):
        while (job := self.queue.get()) is not None:
            for _ in range(job[1]):
                self.ff.stdin.write(job[0].constBits())
        self.ff.stdin.close()

    def close(self):
        self.timer.stop()
        self.queue.put(None)
        self.writer.join()
        self.ff.wait()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(self.master), "-c:v", "libx264", "-crf", "21", "-preset", "slow",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(self.path)], check=True)
        shutil.rmtree(self.master.parent, ignore_errors=True)

    # ---- movement
    async def run(self, seconds, fn):
        """fn(0…1) every frame for this long."""
        t0 = self.now
        while True:
            k = min(1.0, (self.now - t0) / seconds)
            fn(k)
            if k >= 1:
                return
            await asyncio.sleep(0.008)

    def look(self, x, y, z, seconds=1.2, at=None):
        """The camera moves there in the background."""
        a, b, at0, at1 = list(self.cam), [x, y, z], list(self.at), list(at or self.at)

        def go(k):
            e = ease(k)
            self.cam = [p + (q - p) * e for p, q in zip(a, b)]
            self.at = [p + (q - p) * e for p, q in zip(at0, at1)]
        return asyncio.ensure_future(self.run(seconds, go))

    def whole(self, seconds=1.0):
        return self.look(AW / 2, AH / 2, 1, seconds, at=(W / 2, 492))

    def fade_app(self, to, seconds=0.6):
        a = self.show_app
        return self.run(seconds, lambda k: setattr(self, "show_app", a + (to - a) * k))

    @contextlib.asynccontextmanager
    async def off_stage(self):
        """The film does not run while the scene is being changed."""
        self.on, t = False, time.monotonic()
        yield
        self.t0 += time.monotonic() - t
        self.on = True

    async def cut(self, change, wait=0.6):
        """The window leaves for a moment, changes and comes back whole."""
        self.cursor, held = False, self.cursor
        await self.fade_app(0, 0.28)
        async with self.off_stage():
            change()
            self.cam, self.at = [AW / 2, AH / 2, 1.0], [W / 2, 492.0]
            await asyncio.sleep(wait)
        await self.fade_app(1, 0.45)
        self.cursor = held

    async def do(self, fn):
        QTimer.singleShot(0, fn)     # input arrives outside an asyncio task, as it does for a person
        await asyncio.sleep(0.02)

    async def glide(self, x, y, seconds=0.7):
        a = QPointF(self.pos)

        def go(k):
            e = ease(k)
            self.pos = QPointF(a.x() + (x - a.x()) * e, a.y() + (y - a.y()) * e)
            QTimer.singleShot(0, lambda q=self.pos.toPoint(): QTest.mouseMove(self.win, q))
        await self.run(seconds, go)

    async def press(self, on):
        self.down = 1.0 if on else 0.0
        fn = QTest.mousePress if on else QTest.mouseRelease
        await self.do(lambda: fn(self.win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, self.pos.toPoint()))

    async def click(self, item, pause=0.6, seconds=0.7):
        await self.glide(*self.middle(item), seconds)
        await asyncio.sleep(0.12)
        await self.press(True)
        await asyncio.sleep(0.13)
        await self.press(False)
        await asyncio.sleep(pause)

    # ---- the eye
    def walk(self, item=None):
        item = item or self.win.contentItem()
        if item.isVisible() and item.opacity() > 0:
            yield item
            for c in item.childItems():
                yield from self.walk(c)

    def middle(self, it):
        p = it.mapToScene(QPointF(it.width() / 2, it.height() / 2))
        return p.x(), p.y()

    def find(self, text=None, last=False, **props):
        hits = [i for i in self.walk() if (text is None or i.property("text") == text)
                and all(i.property(k) == v for k, v in props.items()) and i.width() > 0
                and 0 < self.middle(i)[0] < AW and 0 < self.middle(i)[1] < AH]
        if not hits:
            raise LookupError(text or props)
        return hits[-1 if last else 0]

    def named(self, name):
        return next(i for i in self.walk() if i.objectName() == name)

    def qml(self, js):
        e = QQmlExpression(QQmlEngine.contextForObject(self.win), self.win, js)
        e.evaluate()
        if e.hasError():
            raise RuntimeError(e.error().toString())


# ───────────────────────────────────────────────────────────── the scenes
async def title(f: Film, line, seconds, hide=True):
    t0 = f.now
    gone = [None]

    def draw(p, now):
        k = (now - t0) / 0.7
        fade = 1 - ease((now - gone[0]) / 0.4) if gone[0] is not None else 1
        s = 250 * out_back(k) * (1 + 0.012 * math.sin(now * 2))
        p.setOpacity(min(1, max(0, k * 2)) * fade)
        f.svg.render(p, QRectF(W / 2 - s / 2, 360 - s / 2, s, s))
        a = ease((now - t0 - 0.45) / 0.6)
        p.setOpacity(a * fade)
        f.text(p, 0, 530 + (1 - a) * 40, W, 130, SAY["name"], 104, weight=QFont.Weight.Bold, align=Qt.AlignmentFlag.AlignHCenter)
        a = ease((now - t0 - 0.8) / 0.6)
        p.setOpacity(a * fade)
        f.text(p, 0, 672 + (1 - a) * 30, W, 60, line, 40, "#B9C8EE", align=Qt.AlignmentFlag.AlignHCenter)
    f.layers.append(draw)
    await asyncio.sleep(seconds)
    if hide:
        gone[0] = f.now
        await asyncio.sleep(0.4)
        f.layers.remove(draw)


async def intro(f, ids):
    await title(f, SAY["slogan"], 2.6)


async def calendar(f, ids):
    f.cam, f.at = [AW / 2, AH / 2, 1.0], [W / 2, 492.0]
    await f.fade_app(1, 0.8)
    f.say("calendar")
    f.cursor = True
    await asyncio.sleep(0.9)
    f.look(900, 470, 1.32, 2.2)
    await f.glide(760, 480, 1.2)
    await asyncio.sleep(1.5)
    f.say("next")
    arrow = [i for i in f.walk() if i.property("icon") == "right" and f.middle(i)[0] > 1200]
    await f.click(arrow[0], 1.6, 0.9)


async def editor(f, ids):
    f.say("editor")
    await f.cut(lambda: (f.b.activateTab("general"), f.qml("mainScreen.goto('ads')")))
    await asyncio.sleep(1.3)
    f.say("roll")
    f.look(1110, 400, 1.5, 1.3)
    die = [i for i in f.walk() if i.property("icon") == "dice" and i.width() < 26 and f.middle(i)[0] > 1100][0]
    await f.click(die, 0.7, 1.2)
    for _ in range(3):
        await f.click(die, 0.55, 0.1)


async def rolling(f, ids):
    """Three chats, the same ad: the words in braces roll like a slot machine and stop on different ones."""
    f.cursor = False
    f.say("random")
    await f.fade_app(0, 0.4)
    src = re.sub(r"\*\*", "", showcase.TEXT[LANG][0].split("\n\nПодробн")[0].split("\n\nDetails")[0])
    title_, body = src.split("\n\n")
    names = [c.title for c in f.app.repo.channels() if c.title in (showcase.CHATS[LANG][0][0], showcase.CHATS[LANG][1][0], showcase.CHATS[LANG][3][0])]
    pics = [QImage(a.file_path) for a in f.app.repo.attachments("global", 0) if a.kind == "photo"]
    t0 = f.now

    def pieces(line):
        for part in re.split(r"(\{[^}]*\})", line):
            if part.startswith("{"):
                yield part[1:-1].split("|")
            else:
                for word in re.findall(r"\s*\S+|\s+$", part):
                    yield word

    def flow(p, x, y, w, line, px, weight, col, card, now):
        """Words one after another, wrapped; a rolled word stands on a coloured plate."""
        f_ = f.font(px, weight)
        fm = QFontMetricsF(f_)
        cx, n = x, 0
        for it in pieces(line):
            hot = isinstance(it, list)
            if hot:
                stop = 1.1 + card * 0.45 + n * 0.35
                t = now - t0
                it, still = (it[(card + n) % len(it)], True) if t > stop else (it[int(t * 13 + card) % len(it)], False)
                n += 1
            word = it if hot or cx > x else it.lstrip()
            ww = fm.horizontalAdvance(word)
            if cx + ww > x + w:
                cx, y, word = x, y + px * 1.42, word.lstrip()
                ww = fm.horizontalAdvance(word)
            if hot:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(62, 123, 255, 190) if still else QColor(255, 160, 70, 150))
                p.drawPath(rrect(cx - 5, y - px * 0.16, ww + 10, px * 1.36, 7))
            p.setFont(f_)
            p.setPen(QColor("white") if hot else QColor(col))
            p.drawText(QPointF(cx, y + px * 0.86), word)
            cx += ww
        return y + px * 1.42

    def draw(p, now):
        for i, name in enumerate(names):
            a = ease((now - t0 - i * 0.16) / 0.6)
            if a <= 0:
                continue
            cw, x = 540, 110 + i * 580
            y = 170 + (1 - a) * 80 + 6 * math.sin(now * 1.5 + i)
            p.setOpacity(a)
            p.drawImage(QRectF(x - 34, y - 20, cw + 68, 680), f.shadow)
            p.setPen(QPen(QColor(255, 255, 255, 34), 1))
            p.setBrush(QColor("#182533"))
            p.drawPath(rrect(x, y, cw, 640, 26))
            f.text(p, x + 28, y + 14, cw - 56, 54, name, 25, "#6AB3F3", QFont.Weight.DemiBold)
            pic = pics[i % len(pics)]
            br = QBrush(pic)
            k = max((cw - 32) / pic.width(), 330 / pic.height())
            br.setTransform(QTransform(k, 0, 0, k, x + 16, y + 74))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(br)
            p.drawPath(rrect(x + 16, y + 74, cw - 32, 330, 14))
            yy = flow(p, x + 28, y + 436, cw - 56, title_, 29, QFont.Weight.Bold, "#F2F5FA", i, now)
            flow(p, x + 28, yy + 16, cw - 56, body, 25, QFont.Weight.Normal, "#D5DDE8", i, now)
    f.layers.append(draw)
    await asyncio.sleep(5.2)
    f.layers.remove(draw)


async def dice(f, ids):
    await f.cut(lambda: (f.b.activateTab("general"), f.qml("mainScreen.goto('schedule')")))
    f.cursor = True
    f.say("time")
    f.look(560, 440, 1.75, 1.3)
    dies = [i for i in f.walk() if i.metaObject().className().startswith("Dice") and i.isVisible()]
    await f.click(dies[1], 1.0, 1.3)
    await f.click(dies[2], 1.0, 0.6)
    await f.glide(700, 640, 0.4)


async def spread(f, ids):
    f.say("spread")
    await f.cut(lambda: (showcase.plan(f.app, heap=True), f.b.activateTab("general"), f.qml("mainScreen.goto('schedule')")))
    await asyncio.sleep(1.0)
    f.look(1040, 470, 1.18, 1.6)
    await f.click(f.find(f.b.s["spread_btn"]), 3.4, 0.8)
    await f.click(f.find(f.b.s["spread_apply"]), 1.0)


async def done(f, ids):
    f.say("done")
    f.whole(0.7)
    await f.click(f.find(f.b.s["pt_done"]), 0.5, 0.9)
    f.look(900, 520, 1.3, 1.6)
    await f.glide(1330, 700, 0.8)
    await asyncio.sleep(3.0)


async def settings(f, ids):
    f.say("settings")
    f.cursor = False
    await f.cut(lambda: f.qml("mainScreen.goto('settings')"))
    f.look(800, 400, 1.25, 1.6)
    await asyncio.sleep(1.9)
    f.qml("mainScreen.settingsPage.section = 8")
    await asyncio.sleep(2.4)


async def drag(f, ids):
    f.say("drag")
    await f.cut(lambda: (showcase.plan(f.app), f.b.setSetting("uiVariant", "planner")), 0.7)
    f.cursor = True
    await asyncio.sleep(0.4)
    pill = [i for i in f.walk() if i.property("movable") is True and f.middle(i)[0] > 500][0]
    x, y = f.middle(pill)
    step = pill.width() + 8
    f.look(700, 420, 1.3, 1.2)
    await f.glide(x, y, 0.8)
    await f.press(True)
    await f.glide(x - step if x - step > 640 else x + step, y, 1.0)
    await asyncio.sleep(0.15)
    await f.press(False)
    await asyncio.sleep(1.2)


async def timer(f, ids):
    """The app on the left, a phone on the right: what the (fake) Telegram has got from the app appears there."""
    from rassylka.textfmt import to_plain
    b, repo, gw = f.b, f.app.repo, f.app.gw
    f.cursor = False
    name = showcase.CHATS[LANG][1][0]
    chat = repo.channel(ids[name])
    f.say("wait")
    await f.fade_app(0, 0.28)
    f.on, held = False, time.monotonic()        # off the stage until everything stands in its place
    b.setSetting("uiVariant", "messenger")
    due = datetime.now() + timedelta(seconds=60)
    for r in repo.active_runs(chat.id)[:1]:
        repo.update_run(r.id, planned_at=due)
        repo.update_channel(chat.id, last_variant=1)
        run_id = r.id
    b.refresh_all()
    await asyncio.sleep(0.8)
    b.openChannel(chat.id)
    await asyncio.sleep(0.6)
    f.cam, f.at = [AW / 2, AH / 2, 0.8], [650.0, 492.0]
    due = datetime.now() + timedelta(seconds=5.6)
    repo.update_run(run_id, planned_at=due)
    b.refresh_all()
    f.t0 += time.monotonic() - held
    f.on = True
    asyncio.ensure_future(f.fade_app(1, 0.6))
    pics = [QImage(a.file_path) for a in repo.attachments("global", 0) if a.kind == "photo"]
    old = [r for r in repo.runs(chat.id, ("sent",)) if r.sent_text and r.variant == 1][-1]
    t0, st = f.now, {"text": None, "at": 0.0, "cards": []}
    fly = {"at": None}
    PX, PY, PW, PH = 1372, 60, 430, 880

    def wrapped(p, text, x, y, w, px, paint=True):
        first, _, rest = text.partition("\n")
        for part, wt, gap in ((first, QFont.Weight.Bold, 8), (rest.strip("\n"), QFont.Weight.Normal, 0)):
            p.setFont(f.font(px, wt))
            r = QFontMetricsF(f.font(px, wt)).boundingRect(QRectF(0, 0, w, 4000), int(Qt.TextFlag.TextWordWrap), part)
            if paint:
                p.setPen(QColor("#EDF2F8"))
                p.drawText(QRectF(x, y, w, r.height() + 4), int(Qt.TextFlag.TextWordWrap), part)
            y += r.height() + gap
        return y

    def bubble(p, bottom, text, when, views):
        """Draws a post with its album above `bottom`; returns its top."""
        x, w = PX + 24, PW - 48
        body = wrapped(p, text, x + 16, 0, w - 32, 18, False)
        h = 236 + body + 34
        y = bottom - h
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#182533"))
        p.drawPath(rrect(x, y, w, h, 16))
        half = (w - 11) / 2
        for img, (ix, iy, iw, ih) in zip(pics, ((x + 4, y + 4, w - 8, 140), (x + 4, y + 147, half, 78), (x + 7 + half, y + 147, half, 78))):
            k = max(iw / img.width(), ih / img.height())
            br = QBrush(img)
            br.setTransform(QTransform(k, 0, 0, k, ix, iy + (ih - img.height() * k) / 2))
            p.setBrush(br)
            p.drawPath(rrect(ix, iy, iw, ih, 10))
        wrapped(p, text, x + 16, y + 236, w - 32, 18)
        f.text(p, x, y + h - 30, w - 16, 22, f"{views:,}".replace(",", " ") + "  ·  " + when, 14, "#8A9BAB", align=Qt.AlignmentFlag.AlignRight)
        return y

    def draw(p, now):
        a = ease((now - t0 - 0.5) / 0.9)
        p.translate((1 - a) * 560, 0)
        p.setOpacity(a)
        p.drawImage(QRectF(PX - 50, PY - 30, PW + 100, PH + 90), f.shadow)
        p.setPen(QPen(QColor("#3A4560"), 2))
        p.setBrush(QColor("#05070D"))
        p.drawPath(rrect(PX - 10, PY - 10, PW + 20, PH + 20, 54))
        p.setPen(Qt.PenStyle.NoPen)
        g = QLinearGradient(PX, PY, PX + PW, PY + PH)
        g.setColorAt(0, QColor("#0E1B30"))
        g.setColorAt(1, QColor("#142A4A"))
        p.setBrush(g)
        screen = rrect(PX, PY, PW, PH, 44)
        p.drawPath(screen)
        p.save()
        p.setClipPath(screen)
        # the new post pushes the old one up
        k = ease((now - st["at"]) / 0.5) if st["text"] else 0
        bottom = PY + PH - 26
        if st["text"]:
            p.save()
            s = 0.86 + 0.14 * out_back((now - st["at"]) / 0.45)
            p.translate(PX + PW / 2, bottom)
            p.scale(s, s)
            p.translate(-(PX + PW / 2), -bottom + (1 - k) * 70)
            p.setOpacity(a * k)
            top = bubble(p, bottom, st["text"], due.strftime("%H:%M"), 1 + int(max(0, now - st["at"] - 0.8) ** 1.7 * 46))
            p.restore()
            shift = (bottom - top + 14) * k
        else:
            shift = 0
        bubble(p, bottom - shift, to_plain(old.sent_text), datetime.fromisoformat(old.sent_at).strftime("%H:%M"), old.views or 900)
        # the header over the messages
        p.setBrush(QColor(20, 31, 48, 250))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(PX, PY, PW, 96))
        p.setBrush(QColor("#96703F"))
        p.drawEllipse(QPointF(PX + 54, PY + 58), 23, 23)
        f.text(p, PX + 31, PY + 35, 46, 46, "".join(w_[0] for w_ in name.split()[:2]).upper(), 17, weight=QFont.Weight.Bold, align=Qt.AlignmentFlag.AlignHCenter)
        f.text(p, PX + 92, PY + 34, 320, 26, name, 20, weight=QFont.Weight.DemiBold)
        f.text(p, PX + 92, PY + 60, 320, 22, f"{chat.members:,}".replace(",", " ") + " " + SAY["subs"], 15, "#8FA3BC")
        p.restore()
        # the clock between the app and the phone
        left = (due - datetime.now()).total_seconds()
        cx, cy = 1290, 215
        if fly["at"] is None or now - fly["at"] < 0.5:
            fade = 1 if fly["at"] is None else 1 - ease((now - fly["at"]) / 0.5)
            p.setOpacity(a * fade)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(12, 18, 40, 240))
            p.drawEllipse(QPointF(cx, cy), 92, 92)
            p.setPen(QPen(QColor(255, 255, 255, 40), 10))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), 78, 78)
            pen = QPen(QColor("#FFA24D"), 10)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(QRectF(cx - 78, cy - 78, 156, 156), 90 * 16, -int(360 * 16 * max(0.0, min(1.0, 1 - left / 5))))
            f.text(p, cx - 80, cy - 34, 160, 56, f"0:{max(0, math.ceil(left)):02d}", 42, weight=QFont.Weight.Bold, align=Qt.AlignmentFlag.AlignHCenter)
            f.text(p, cx - 80, cy + 18, 160, 22, SAY["next_post"], 13, "#A9B9DE", align=Qt.AlignmentFlag.AlignHCenter)
        if fly["at"] is not None and now - fly["at"] < 0.9:       # the plane flies to the phone
            k = ease((now - fly["at"]) / 0.75)
            x, y = cx + (PX + PW / 2 - cx) * k, cy + (760 - cy) * k - 120 * math.sin(math.pi * k)
            p.setOpacity(1 - max(0, k - 0.8) * 5)
            p.translate(x, y)
            p.rotate(70 * k)
            p.scale(0.24, 0.24)
            for pts, c in ((((-179, 24), (143, -125), (-45, 67)), "#FFFFFF"), (((-45, 67), (143, -125), (51, 169)), "#C9DBFF"),
                           (((-45, 67), (3, 120), (-32, 163)), "#8FB2F7")):
                p.setPen(QPen(QColor(c), 10))
                p.setBrush(QColor(c))
                p.drawPolygon(QPolygonF([QPointF(*q) for q in pts]))

    def cards(p, now):
        for i, (at, who, when) in enumerate(st["cards"]):
            k = ease((now - at) / 0.5)
            x, y = 900 + (1 - k) * 90, 330 + i * 104
            p.setOpacity(k)
            p.drawImage(QRectF(x - 20, y - 12, 480, 128), f.shadow)
            p.setPen(QPen(QColor(255, 255, 255, 40), 1))
            p.setBrush(QColor(16, 24, 50, 248))
            p.drawPath(rrect(x, y, 440, 86, 20))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#1F8A5B"))
            p.drawEllipse(QPointF(x + 46, y + 43), 23, 23)
            pen = QPen(QColor("white"), 4)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawPolyline(QPolygonF([QPointF(x + 36, y + 44), QPointF(x + 43, y + 51), QPointF(x + 57, y + 36)]))
            f.text(p, x + 86, y + 14, 250, 32, who, 22, weight=QFont.Weight.DemiBold)
            f.text(p, x + 86, y + 44, 250, 26, SAY["sent"], 17, "#8FA3BC")
            f.text(p, x + 330, y + 26, 90, 34, when, 24, "#FFC45F", QFont.Weight.Bold, Qt.AlignmentFlag.AlignRight)

    f.layers += [draw, cards]
    while datetime.now() < due:
        await asyncio.sleep(0.01)
    fly["at"] = f.now
    f.say("timer")
    n = len(gw.sent)
    gw.send_delay = 0.45
    repo.set("next_send_allowed", "")
    await f.app.engine.step()
    st["text"], st["at"] = to_plain(gw.sent[n].text or ""), f.now
    assert repo.run(run_id).status == "sent"
    b.refresh_all()
    await asyncio.sleep(2.4)
    f.say("pause")
    t = due
    for who in (showcase.CHATS[LANG][2][0], showcase.CHATS[LANG][4][0], showcase.CHATS[LANG][6][0]):
        t += timedelta(minutes=random.Random(who).randint(4, 9))
        st["cards"].append((f.now, who, t.strftime("%H:%M")))
        await asyncio.sleep(0.75)
    await asyncio.sleep(1.5)
    f.layers.clear()


async def stats(f, ids):
    b = f.b
    f.say("stats")
    await f.do(lambda: QTest.mouseMove(f.win, QPointF(700, 896).toPoint()))
    f.cursor = False
    await f.cut(lambda: (b.setSetting("uiVariant", "classic"), QTimer.singleShot(400, lambda: b.activateTab("stats"))), 1.0)
    f.b.setStatsPeriod("7")
    f.b.setStatsPeriod("30")       # the figures grow in once more, in view
    f.look(865, 440, 1.24, 1.4)
    await asyncio.sleep(2.2)
    fl = f.named("statsFlick")
    far = min(560.0, fl.property("contentHeight") - fl.height())
    # the software renderer does not cut line icons at the edge of a scrolled page: these would show above it
    for i in list(f.walk(fl)):
        if i.property("paths") is not None and i.property("stroke") is not None:
            i.setProperty("visible", False)
    await asyncio.sleep(0.05)
    await f.run(1.8, lambda k: fl.setProperty("contentY", far * ease(k)))
    await asyncio.sleep(1.7)


async def looks(f, ids):
    b = f.b
    f.say("looks")
    for variant, page, theme in (("pult", "home", "dark"), ("messenger", "", "dark"), ("planner", "plan", "light"), ("classic", "calendar", "light"),
                                 ("classic", "calendar", "dark")):
        async with f.off_stage():
            b.setSetting("theme", theme)
            b.setSetting("uiVariant", variant)
            await asyncio.sleep(0.9)
            if page:
                f.qml(f"mainScreen.goto('{page}')")
            f.cam, f.at = [AW / 2, AH / 2, 0.94], [W / 2, 492.0]
            await asyncio.sleep(0.5)
        f.look(AW / 2, AH / 2, 1, 0.7)
        await asyncio.sleep(1.45)


async def end(f, ids):
    f.say("")
    f.cursor = False
    await f.fade_app(0, 0.5)
    await title(f, SAY["end"], 3.0, hide=False)


SCENES = {"intro": intro, "calendar": calendar, "editor": editor, "random": rolling, "dice": dice, "spread": spread, "done": done, "drag": drag,
          "timer": timer, "stats": stats, "settings": settings, "looks": looks, "end": end}


async def scenario(f: Film):
    f.win.resize(AW, AH)
    while f.b.screen != "main":
        await asyncio.sleep(0.1)
    f.b.setLang(LANG)
    if f.app.backend._engine_task:          # the film itself says when to send
        f.app.backend._engine_task.cancel()
    await asyncio.sleep(2.5)
    f.qml("noticeDlg.close()")
    ids = showcase.fill(f.app, LANG)
    f.b.setSetting("uiVariant", "classic")
    f.b.setLayout("journalOn", False)
    await asyncio.sleep(0.8)
    f.qml("mainScreen.goto('calendar')")
    await asyncio.sleep(0.5)
    f.start()
    for name, scene in SCENES.items():
        if ONLY and name not in ONLY:
            continue
        if ONLY and f.show_app == 0 and name not in ("intro", "calendar", "random", "end", "dice"):
            f.show_app, f.cursor = 1.0, True
        await scene(f, ids)


def main():
    app = App(["--demo", "--demo-instant"])
    film = Film(app)
    code = 0

    async def go():
        nonlocal code
        try:
            await scenario(film)
        except Exception:
            import traceback
            code = 1
            traceback.print_exc()
        film.close()
        print("saved", film.path, f"{film.n / FPS:.0f} s, {film.drawn} of {film.n} pictures drawn", flush=True)
        os._exit(code)

    with app.loop:
        app.loop.create_task(app.backend.start())
        app.loop.create_task(go())
        app.loop.run_forever()
    return code


if __name__ == "__main__":
    sys.exit(main())
