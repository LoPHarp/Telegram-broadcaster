"""The pictures of the README: the showcase data in every layout, twice the size.

    python tools/readme_shots.py ru|en OUTDIR
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
LANG, OUT = sys.argv[1], Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_SCALE_FACTOR"] = "2"
os.environ["RASSYLKA_DATA_DIR"] = tempfile.mkdtemp(prefix="rassylka-readme-")

import showcase  # noqa: E402
from PySide6.QtQml import QQmlEngine, QQmlExpression  # noqa: E402

from rassylka.app import App  # noqa: E402

app = App(["--demo", "--demo-instant"])
win, b = app.window, app.backend


def qml(js):
    e = QQmlExpression(QQmlEngine.contextForObject(win), win, js)
    e.evaluate()
    if e.hasError():
        raise RuntimeError(e.error().toString())


async def shot(name, wait=1.6):
    await asyncio.sleep(wait)
    win.grabWindow().save(str(OUT / f"{name}.png"))
    print(name, flush=True)


async def scenario():
    win.resize(1440, 900)
    while b.screen != "main":
        await asyncio.sleep(0.1)
    b.setLang(LANG)
    if b._engine_task:
        b._engine_task.cancel()
    await asyncio.sleep(2.5)
    qml("noticeDlg.close()")
    ids = showcase.fill(app, LANG)
    chat = ids[showcase.CHATS[LANG][0][0]]
    b.setSetting("uiVariant", "classic")
    await asyncio.sleep(1)
    qml("mainScreen.goto('schedule')")
    await shot("classic")
    b.setLayout("journalOn", False)
    qml("mainScreen.goto('ads')")
    await shot("ad")
    qml("mainScreen.goto('calendar')")
    await shot("calendar")
    qml("mainScreen.goto('stats')")
    await shot("stats", 3)
    b.setSetting("theme", "light")
    qml("mainScreen.goto('calendar')")
    await shot("light", 2)
    b.setSetting("theme", "dark")
    for variant, page in (("pult", "home"), ("planner", "plan"), ("messenger", "")):
        b.setSetting("uiVariant", variant)
        await asyncio.sleep(1)
        if page:
            qml(f"mainScreen.goto('{page}')")
        else:
            b.openChannel(chat)
        await shot(variant)


async def main():
    code = 1
    try:
        await scenario()
        code = 0
    finally:
        sys.stdout.flush()
        os._exit(code)


with app.loop:
    app.loop.create_task(b.start())
    app.loop.create_task(main())
    app.loop.run_forever()
