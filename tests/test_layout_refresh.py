"""The window really redraws after a change: a post moved to another day moves in the «Неделя» grid too.

A binding that only *names* a signal (`backend.journalChanged; …`) never re-runs, so the grid kept the old picture.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r'''
import asyncio, sys
from datetime import date, timedelta
sys.path.insert(0, sys.argv[1])
from rassylka.app import App

app = App(["--demo", "--demo-instant"])
app.repo.set("ui_variant", "planner")
app.backend.settingsChanged.emit()

def walk(item):
    yield item
    for c in item.childItems():
        yield from walk(c)

def pills():
    return {i.property("runId"): i.property("day") for i in walk(app.window.contentItem())
            if i.property("runId") is not None and i.property("movable") is not None}

async def scenario():
    b = app.backend
    while b.screen != "main":
        await asyncio.sleep(0.1)
    await asyncio.sleep(2.0)
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    run = [r for r in b.periodRuns(monday.isoformat(), 7) if r["future"]][0]
    target = monday + timedelta(days=(date.fromisoformat(run["dayIso"]).weekday() + 1) % 7)
    if target < today:
        target = today
    b.moveRunToDay(run["id"], target.isoformat())
    await asyncio.sleep(1.0)
    data = {r["id"]: r["dayIso"] for r in b.periodRuns(monday.isoformat(), 7)}
    shown = pills()
    assert data[run["id"]] != run["dayIso"], "the post did not move at all"
    print("OK" if shown == data else f"STALE data={data} shown={shown}", flush=True)

async def main():
    try:
        await scenario()
    finally:
        app.qapp.quit()

with app.loop:
    app.loop.create_task(app.backend.start())
    app.loop.create_task(main())
    app.loop.run_forever()
    app.shutdown()
'''


@pytest.mark.skipif(os.environ.get("RASSYLKA_SKIP_UI_SMOKE") == "1", reason="UI smoke test switched off")
def test_week_grid_redraws_after_a_post_is_moved(tmp_path):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", RASSYLKA_DATA_DIR=str(tmp_path / "data"))
    env.pop("DISPLAY", None)
    r = subprocess.run([sys.executable, "-c", SCRIPT, str(ROOT)], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=120)
    out = r.stdout + r.stderr
    if "libEGL" in out or "could not load the Qt platform plugin" in out:
        pytest.skip("Qt cannot start here")
    assert "OK" in r.stdout.split(), out[-2000:]
