"""Every window layout starts in --demo and opens all its pages without a single QML warning.

Runs tools/shots_variants.py in a separate process (offscreen), like a user would open the pages one after another.
Skip with RASSYLKA_SKIP_UI_SMOKE=1 (e.g. on a machine without libEGL).
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGES = "home,ads,ads-chat,schedule,schedule-chat,spread,journal,chats,stats,settings,account,calendar,chat,run"


@pytest.mark.skipif(os.environ.get("RASSYLKA_SKIP_UI_SMOKE") == "1", reason="UI smoke test switched off")
@pytest.mark.parametrize("variant", ["pult", "planner", "messenger", "classic"])
def test_layout_opens_every_page_without_qml_warnings(variant, tmp_path):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", SHOT_VARIANT=variant, SHOT_PAGES=PAGES,
               RASSYLKA_DATA_DIR=str(tmp_path / "data"))
    env.pop("DISPLAY", None)
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "shots_variants.py"), str(tmp_path / "out")],
                       cwd=ROOT, env=env, capture_output=True, text=True, timeout=240)
    out = r.stdout + r.stderr
    if "libEGL" in out or "could not load the Qt platform plugin" in out:
        pytest.skip("Qt cannot start here")
    assert r.returncode == 0, out[-2000:]
    bad = [ln for ln in out.splitlines()
           if (".qml" in ln or "JS error" in ln or "scenario failed" in ln) and "D-Bus" not in ln]
    assert not bad, "\n".join(bad[:15])
    assert out.count("saved ") == len(PAGES.split(","))
