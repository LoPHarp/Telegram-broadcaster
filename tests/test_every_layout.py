"""Real mouse clicks on the demo app, without a window: every page of every layout opens without a QML warning,
and in the queue the dice of one post and dragging one row onto another work wherever a layout shows its queue."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r'''
import asyncio, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QPoint, QPointF, Qt, QTimer, qInstallMessageHandler
from PySide6.QtTest import QTest
from PySide6.QtQml import QQmlEngine, QQmlExpression
from rassylka.app import App

app = App(["--demo", "--demo-instant"])
warnings = []
qInstallMessageHandler(lambda mode, ctx, msg: warnings.append(msg) if ".qml" in msg else None)

def qml(js):
    e = QQmlExpression(QQmlEngine.contextForObject(app.window), app.window, js)
    e.evaluate()
    if e.hasError():
        warnings.append(e.error().toString())

def value(js):
    e = QQmlExpression(QQmlEngine.contextForObject(app.window), app.window, js)
    v = e.evaluate()
    return v[0] if isinstance(v, tuple) else v

def walk(item):
    if not item.isVisible() or item.opacity() == 0:
        return
    yield item
    for c in item.childItems():
        yield from walk(c)

def on_screen(it):
    p = it.mapToScene(QPointF(it.width() / 2, it.height() / 2))
    return 0 <= p.x() <= app.window.width() and 0 <= p.y() <= app.window.height() and it.width() > 0

async def click(it):
    p = it.mapToScene(QPointF(it.width() / 2, it.height() / 2))
    at = QPoint(int(p.x()), int(p.y()))
    # input must arrive outside an asyncio task, as it does for a person
    QTimer.singleShot(0, lambda: (QTest.mouseMove(app.window, at), QTest.mouseClick(app.window, Qt.LeftButton, Qt.NoModifier, at)))
    await asyncio.sleep(0.4)

async def drag(it, to):
    a, b = it.mapToScene(QPointF(it.width() * 0.45, it.height() / 2)), to.mapToScene(QPointF(to.width() * 0.45, to.height() / 2))
    left, none = Qt.LeftButton, Qt.NoModifier
    steps = [(a + (b - a) * (k / 12)).toPoint() for k in range(13)]
    QTimer.singleShot(0, lambda: QTest.mousePress(app.window, left, none, steps[0]))
    for p in steps:
        await asyncio.sleep(0.03)
        QTimer.singleShot(0, lambda p=p: QTest.mouseMove(app.window, p))
    await asyncio.sleep(0.1)
    QTimer.singleShot(0, lambda: QTest.mouseRelease(app.window, left, none, steps[-1]))
    await asyncio.sleep(0.5)

def find(**props):
    return [i for i in walk(app.window.contentItem()) if on_screen(i)
            and all(i.property(k) == v for k, v in props.items()) and i.isEnabled()]

async def scenario():
    b = app.backend
    while b.screen != "main":
        await asyncio.sleep(0.1)
    app.window.resize(1440, 900)
    await asyncio.sleep(2.0)
    qml("noticeDlg.close()")
    for variant in ("pult", "planner", "messenger", "classic"):
        b.setSetting("uiVariant", variant)
        await asyncio.sleep(1.0)
        for page in ("home", "ads", "schedule", "journal", "chats", "stats", "settings", "account", "calendar", "home"):
            qml(f"mainScreen.goto('{page}')")
            await asyncio.sleep(0.25)
        # the demo announces a switched-off chat in a dialog of its own: close it, as a person would
        QTimer.singleShot(0, lambda: QTest.keyClick(app.window, Qt.Key_Escape))
        await asyncio.sleep(0.5)
        # «Готово» in the schedule: the calendar opens on the right month and the planned days light up as the letters land
        b.activateTab("general")
        qml("mainScreen.goto('schedule')")
        await asyncio.sleep(0.6)
        done = find(text=b.s["pt_done"], kind="primary")
        assert len(done) == 1, f"{variant}: {len(done)} «done» buttons"
        planned = b.plannedPosts()
        assert planned["days"] and planned["runs"]
        await click(done[0])
        assert b._active == "calendar", f"{variant}: the calendar did not open"
        await asyncio.sleep(2.6)
        cal = value("mainScreen.bigCalendar")
        shown = {c["date"] for c in b.bigCalendar["cells"] if c["inMonth"]}
        here = value("mainScreen.bigCalendar.here.join()").split(",")
        assert cal.isVisible() and here and set(here) == shown & set(planned["days"]), f"{variant}: {here}"
        # to the place with the queue, then the dice of one post
        if variant != "classic":
            qml("mainScreen.goto('journal')")
        else:
            opener = find(text="Изменить очередь")
            assert opener, "classic: no way to edit the queue"
            await click(opener[0])
        await asyncio.sleep(0.6)
        dice = [i for i in find(icon="dice") if i.property("iconSize") is not None]
        assert dice, f"{variant}: no dice on any post"
        before = {r.id: r.planned_at for r in app.repo.active_runs()}
        await click(dice[-1])
        after = {r.id: r.planned_at for r in app.repo.active_runs()}
        assert after != before, f"{variant}: the dice changed nothing"
        # two rows of the queue dragged onto each other trade places
        rows = [i for i in walk(app.window.contentItem()) if on_screen(i) and i.property("editable") is True
                and i.property("canAct") is True]
        assert len(rows) >= 2, f"{variant}: no rows to drag"
        await drag(rows[-1], rows[-2])
        swapped = {r.id: r.planned_at for r in app.repo.active_runs()}
        assert swapped != after and sorted(swapped.values()) == sorted(after.values()), f"{variant}: the rows did not trade places"
        if variant == "classic":
            QTimer.singleShot(0, lambda: QTest.keyClick(app.window, Qt.Key_Escape))
            await asyncio.sleep(0.4)
        print("DONE", variant, flush=True)
    assert not warnings, warnings[:5]
    print("OK", flush=True)

async def main():
    try:
        await scenario()
    except BaseException as e:
        print("FAIL", repr(e), flush=True)
    finally:
        sys.stdout.flush()
        app.qapp.quit()

with app.loop:
    app.loop.create_task(app.backend.start())
    app.loop.create_task(main())
    app.loop.run_forever()
    app.shutdown()
'''


@pytest.mark.skipif(os.environ.get("RASSYLKA_SKIP_UI_SMOKE") == "1", reason="UI smoke test switched off")
def test_every_page_and_the_post_dice_in_every_layout(tmp_path):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", RASSYLKA_DATA_DIR=str(tmp_path / "data"))
    env.pop("DISPLAY", None)
    r = subprocess.run([sys.executable, "-c", SCRIPT, str(ROOT)], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=180)
    out = r.stdout + r.stderr
    if "libEGL" in out or "could not load the Qt platform plugin" in out:
        pytest.skip("Qt cannot start here")
    assert "OK" in r.stdout.split(), out[-2000:]
