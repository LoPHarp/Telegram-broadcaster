"""Tour of the window layouts: opens every page of one layout in --demo and saves a screenshot of each.

    SHOT_VARIANT=pult|planner|messenger|classic QT_QPA_PLATFORM=offscreen python tools/shots_variants.py [outdir]
    (SHOT_THEME=light, SHOT_FONT=large, SHOT_W/SHOT_H like in tools/screenshots.py)
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
else:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP_DATA = None
if "RASSYLKA_DATA_DIR" not in os.environ:
    TMP_DATA = tempfile.mkdtemp(prefix="rassylka-shots-")
    os.environ["RASSYLKA_DATA_DIR"] = TMP_DATA

from rassylka.app import App  # noqa: E402

VARIANT = os.environ.get("SHOT_VARIANT", "pult")
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "screenshots" / VARIANT
OUT.mkdir(parents=True, exist_ok=True)
W, H = int(os.environ.get("SHOT_W", 1440)), int(os.environ.get("SHOT_H", 900))
PREFIX = os.environ.get("SHOT_PREFIX", "")


async def scenario(app: App):
    win, b = app.window, app.backend
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtQml import QQmlEngine, QQmlExpression
    from PySide6.QtTest import QTest
    win.setFlags(win.flags() | Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
    win.setPosition(-6000, -6000)
    win.resize(W, H)

    async def shot(name, wait=0.7):
        QTest.mouseMove(win, QPoint(W // 2 + 120, 4))     # nothing hovered: no tooltip in the picture
        await asyncio.sleep(wait)
        img = win.grabWindow()
        img.save(str(OUT / f"{PREFIX}{name}.png"))
        print("saved", name, img.width(), img.height())

    def qml(js):
        e = QQmlExpression(QQmlEngine.contextForObject(win), win, js)
        v = e.evaluate()
        if e.hasError():
            print("JS error:", e.error().toString())
        return v[0] if isinstance(v, tuple) else v

    while b.screen != "main":
        await asyncio.sleep(0.2)
    if "SHOT_LANG" in os.environ:
        b.setLang(os.environ["SHOT_LANG"])
    await asyncio.sleep(4)
    qml("noticeDlg.close()")
    await asyncio.sleep(0.3)
    pages = os.environ.get("SHOT_PAGES", "home,ads,chats,schedule,journal,stats,settings,account,calendar").split(",")
    ch = [c for c in app.repo.channels() if c.title == "Работа Лимассол"][0]
    for i, p in enumerate(pages):
        if p == "ads-chat":
            b.openChannel(ch.id)
            qml("mainScreen.goto('ads')")
        elif p.startswith("ads-chat:"):      # объявление чата по названию, например ads-chat:Объявления Кипр
            b.openChannel([c for c in app.repo.channels() if c.title == p.split(":", 1)[1]][0].id)
            qml("mainScreen.goto('ads')")
        elif p == "schedule-chat":
            b.openChannel(ch.id)
            qml("mainScreen.goto('schedule')")
        elif p == "ads-many":        # много вложений: полоса должна прокручиваться, подпись и «Добавить» на месте
            import tempfile
            from PySide6.QtGui import QImage, QColor
            tmp = Path(tempfile.mkdtemp(prefix="shots_att_"))
            files = []
            for n in range(6):
                im = QImage(320, 220, QImage.Format.Format_RGB32)
                im.fill(QColor.fromHsv(n * 50, 140, 200))
                f = tmp / f"photo{n}.png"
                im.save(str(f))
                files.append(str(f))
            pdf = tmp / "Прайс-лист.pdf"
            pdf.write_bytes(b"%PDF-1.4 demo")
            files.append(str(pdf))
            b.activateTab("general")
            qml("mainScreen.goto('ads')")
            b.addFiles(files)
        elif p == "enable-off":      # включаем первый выключенный чат: он должен появиться в расписании, «Для» и календаре
            off = [c for c in app.repo.channels() if not c.enabled]
            if off:
                b.setChannelEnabled(off[0].id, True)
                b.openChannel(off[0].id)
                print("enabled:", off[0].title)
            qml("mainScreen.goto('schedule')")
        elif p == "enable-all":      # включаем все выключенные чаты и смотрим страницу «Чаты»
            for c in [c for c in app.repo.channels() if not c.enabled]:
                b.setChannelEnabled(c.id, True)
            qml("mainScreen.goto('chats')")
        elif p in ("drag-template", "drag-template-mid"):   # перетаскиваем первый шаблон мышью на блок варианта (Пульт, 1440×900)
            b.activateTab("general")
            qml("mainScreen.goto('ads')")
            await asyncio.sleep(0.6)
            start, end = QPoint(380, 630), QPoint(800, 520)
            QTest.mousePress(win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
            for k in range(1, 13):
                QTest.mouseMove(win, start + (end - start) * k / 12)
                await asyncio.sleep(0.03)
            await asyncio.sleep(0.3)
            if p == "drag-template-mid":
                await shot(f"{i:02d}_{p}", 0.1)
            QTest.mouseRelease(win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
            await asyncio.sleep(0.5)
        elif p == "spread":
            b.activateTab("general")
            qml("mainScreen.goto('schedule')")
            b.startSpread()
        elif p.startswith("variant:"):        # switch the layout while the app runs (Settings → Appearance)
            b.setSetting("uiVariant", p.split(":", 1)[1])
            await asyncio.sleep(1.0)
        elif p == "run":
            qml("mainScreen.goto('home')")
            qml(f"(function () {{ if (!('runSnap' in mainScreen)) return; var r = backend.chatRuns({ch.id}, 10).filter(function (x) {{ return x.future }})[0]; "
                "mainScreen.runSnap = r; mainScreen.runId = r.id; mainScreen.weekStart = mainScreen.mondayOf(new Date(r.iso)) })()")
        elif p == "chat":
            qml("mainScreen.goto('home')")
            b.openChannel(ch.id)
        elif p == "settings-appearance":
            qml("mainScreen.goto('settings')")
            qml("mainScreen.settingsPage.section = 8")
        elif p == "palette":
            qml("palette.open()")
        elif p == "journal-problems":
            qml("mainScreen.goto('journal')")
            qml("mainScreen.journal.tab = 2")
        else:
            qml(f"mainScreen.goto('{p}')")
        if p != "drag-template-mid":
            await shot(f"{i:02d}_{p}")
        if p == "palette":
            qml("palette.close()")
        if p == "spread":
            b.cancelSpread()
    app.qapp.quit()


def main():
    app = App(["--demo"])
    for env, key in (("SHOT_THEME", "theme"), ("SHOT_FONT", "font_size"), ("SHOT_DENSITY", "density")):
        if os.environ.get(env):
            app.repo.set(key, os.environ[env])
    app.repo.set("ui_variant", VARIANT)
    app.backend.settingsChanged.emit()
    with app.loop:
        app.loop.create_task(app.backend.start())
        task = app.loop.create_task(scenario(app))
        task.add_done_callback(lambda t: t.exception() and print("scenario failed:", repr(t.exception())))
        app.loop.run_forever()
        if TMP_DATA:
            import shutil
            shutil.rmtree(TMP_DATA, ignore_errors=True)
        app.shutdown()


if __name__ == "__main__":
    main()
