"""Records the short video for the README: the demo app (invented chats, no Telegram) driven by a drawn cursor.

    QT_QPA_PLATFORM=offscreen python tools/demo_video.py ru media/ru      # → demo.mp4 (needs ffmpeg)
    python tools/demo_video.py en media/en
"""
import asyncio
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["RASSYLKA_DATA_DIR"] = tempfile.mkdtemp(prefix="rassylka-video-")  # never the real data

from PySide6.QtCore import QPointF, QRect, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPolygonF  # noqa: E402
from PySide6.QtQml import QQmlEngine, QQmlExpression  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from rassylka.app import App  # noqa: E402

LANG = sys.argv[1] if len(sys.argv) > 1 else "ru"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "media" / LANG
W, H, STRIP, FPS = 1280, 800, 60, 25
SAY = {
    "ru": ["Все публикации недели на одном экране", "Перетащили публикацию на другой день",
           "«Раскидать»: программа сама предложит расклад", "Каждый чат: что ушло и что запланировано",
           "Опубликовать сейчас", "Готово: пост в чате, следующий уже запланирован",
           "Тот же день в виде сводки", "Статистика по дням, чатам и просмотрам", "Есть и светлая тема"],
    "en": ["The whole week of posts on one screen", "Drag a post to another day",
           "Auto-spread: the app proposes a layout", "Every chat: what went out and what is planned",
           "Publish now", "Done: posted, and the next one is already planned",
           "The same day as an overview", "Statistics by day, chat and views", "There is a light theme too"],
}[LANG]


class Film:
    def __init__(self, app):
        self.app, self.win, self.b = app, app.window, app.backend
        self.pos, self.down, self.text = QPointF(W / 2, H / 2), False, ""
        OUT.mkdir(parents=True, exist_ok=True)
        self.path = OUT / "demo.mp4"
        self.ff = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H + STRIP}",
             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "20", "-preset", "slow", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(self.path)], stdin=subprocess.PIPE)
        self.on, self.t0, self.n = False, 0.0, 0
        self.timer = QTimer()
        self.timer.timeout.connect(self.frame)

    def start(self):
        self.on, self.t0 = True, time.monotonic()
        self.timer.start(1000 // FPS)

    def frame(self):
        """One picture of the window with the cursor and the caption; repeated when the grab was slow, so that the
        video keeps the real speed."""
        due = int((time.monotonic() - self.t0) * FPS) + 1 - self.n
        if due <= 0:
            return
        img = QImage(W, H + STRIP, QImage.Format.Format_RGB32)
        img.fill(QColor("#141517"))
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.drawImage(0, 0, self.win.grabWindow().scaled(W, H))
        f = QFont(self.app.env.fontFamily)
        f.setPixelSize(23)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(QColor("#E9EDF2"))
        p.drawText(QRect(0, H, W, STRIP), Qt.AlignmentFlag.AlignCenter, self.text)
        x, y = self.pos.x(), self.pos.y()
        if self.down:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(120, 170, 230, 110))
            p.drawEllipse(QPointF(x, y), 15, 15)
        p.setPen(QPen(QColor("black"), 1.4))
        p.setBrush(QColor("white"))
        p.drawPolygon(QPolygonF([QPointF(x + a, y + b) for a, b in
                                 ((0, 0), (0, 19), (4.6, 14.8), (7.8, 22), (11, 20.6), (7.9, 13.6), (14, 13.4))]))
        p.end()
        data = bytes(img.constBits())
        for _ in range(due):
            self.ff.stdin.write(data)
        self.n += due

    def close(self):
        self.timer.stop()
        self.ff.stdin.close()
        self.ff.wait()

    # ---- the hand
    async def do(self, fn):
        QTimer.singleShot(0, fn)     # input arrives outside an asyncio task, as it does for a person
        await asyncio.sleep(0.02)

    async def glide(self, x, y, seconds=0.7):
        a, t0 = QPointF(self.pos), time.monotonic()
        while True:
            k = min(1.0, (time.monotonic() - t0) / seconds)
            e = k * k * (3 - 2 * k)
            self.pos = QPointF(a.x() + (x - a.x()) * e, a.y() + (y - a.y()) * e)
            await self.do(lambda: QTest.mouseMove(self.win, self.pos.toPoint()))
            if k >= 1:
                return

    async def press(self, on: bool):
        self.down = on
        fn = QTest.mousePress if on else QTest.mouseRelease
        await self.do(lambda: fn(self.win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, self.pos.toPoint()))

    async def click(self, item, pause=0.8):
        await self.glide(*self.middle(item))
        await asyncio.sleep(0.15)
        await self.press(True)
        await asyncio.sleep(0.12)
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

    def find(self, text, last=False):
        hits = [i for i in self.walk() if i.property("text") == text and i.width() > 0
                and 0 < self.middle(i)[0] < W and 0 < self.middle(i)[1] < H]
        if not hits:
            raise LookupError(text)
        return hits[-1 if last else 0]

    def qml(self, js):
        e = QQmlExpression(QQmlEngine.contextForObject(self.win), self.win, js)
        e.evaluate()
        if e.hasError():
            raise RuntimeError(e.error().toString())


async def scenario(f: Film):
    b, repo, s = f.b, f.app.repo, f.b.s
    f.win.resize(W, H)
    while b.screen != "main":
        await asyncio.sleep(0.1)
    b.setLang(LANG)
    s = b.s
    b.setSetting("uiVariant", "planner")
    await asyncio.sleep(4.0)
    await f.click(f.find(s["notice_ok"]), 0.6)      # the demo tells about a switched-off chat
    for c in repo.channels():      # a fuller week
        if not c.disabled_reason:
            b.setChannelEnabled(c.id, True)
    await asyncio.sleep(1.0)
    ids = {c.title: c.id for c in repo.channels()}
    chat = ids["Объявления Кипр"]

    f.text = SAY[0]
    f.start()
    await asyncio.sleep(2.2)

    # drag a post to the neighbouring day
    f.text = SAY[1]
    pill = [i for i in f.walk() if i.property("movable") is True and i.property("cid") == chat][0]
    x, y = f.middle(pill)
    step = pill.width() + 8
    await f.glide(x, y)
    await f.press(True)
    await f.glide(x - step, y, 1.1)
    await asyncio.sleep(0.2)
    await f.press(False)
    await asyncio.sleep(1.8)

    f.text = SAY[2]
    b.startSpread()
    await asyncio.sleep(2.6)
    await f.click(f.find(s["spread_apply"]), 2.0)

    f.text = SAY[3]
    b.setSetting("uiVariant", "messenger")
    await asyncio.sleep(0.6)
    await f.click(f.find("Объявления Кипр"), 2.2)
    f.text = SAY[4]
    await f.click(f.find(s["send_now"]), 0.9)
    await f.click(f.find(s["send_now"], last=True), 0.6)
    for _ in range(40):
        if any(r.note == "send_now" and r.status == "sent" for r in repo.runs(chat)):
            break
        await f.app.engine.step()
        await asyncio.sleep(0.2)
    f.text = SAY[5]
    await asyncio.sleep(3.0)

    f.text = SAY[6]
    b.setSetting("uiVariant", "pult")
    await asyncio.sleep(2.8)
    f.text = SAY[7]
    await f.click([i for i in f.walk() if i.property("name") == "chart"][0], 2.8)
    f.text = SAY[8]
    b.setSetting("theme", "light")
    await asyncio.sleep(2.6)


def main():
    app = App(["--demo", "--demo-instant"])
    film = Film(app)
    code = 0

    async def go():
        nonlocal code
        try:
            await scenario(film)
        except Exception as e:
            code = 1
            print("FAILED", repr(e), flush=True)
        film.close()
        print("saved", film.path, f"{film.n / FPS:.0f} s", flush=True)
        app.qapp.quit()

    with app.loop:
        app.loop.create_task(app.backend.start())
        app.loop.create_task(go())
        app.loop.run_forever()
    return code


if __name__ == "__main__":
    sys.exit(main())
