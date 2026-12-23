"""Every window layout offers the same actions: a function added to one view must not be missing in another.

Reads the QML: which backend calls can be reached from each layout's screen (through the components it uses).
"""
import re
from pathlib import Path

import pytest

QML = Path(__file__).resolve().parents[1] / "rassylka" / "ui" / "qml"
FILES = {p.stem: p.read_text(encoding="utf-8") for p in QML.glob("*.qml")}

# what a person can do with the mailing; Main.qml (menus, palette, dialogs) is common to every layout
ACTIONS = ["sendNow", "skipRun", "setRunTime", "shiftRun", "stepRunDay", "swapRuns", "rerollRun",
           "startSpread", "applySpread", "cancelSpread", "revertSpread", "setSearch", "setChannelEnabled",
           "sendTest", "toggleBot", "openAddDialog", "checkChats", "removeChannel", "exportJournal",
           "applyTemplate", "saveTemplate", "savePost", "logout", "exportSettings", "importSettings"]


def reachable(root: str) -> set[str]:
    seen, todo = set(), [root]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        todo += [m for m in FILES if m not in seen and re.search(rf"\b{m}\s*\{{|\b{m}\.qml|\"{m}\"", FILES[name])]
    return seen


def calls(files) -> set[str]:
    # called directly or handed to Qt.callLater
    return {c for f in files for c in re.findall(r"\bbackend\.([A-Za-z_]+)\(|callLater\(backend\.([A-Za-z_]+)", FILES[f]) for c in c if c}


LAYOUTS = ["PultScreen", "PlannerScreen", "MessengerScreen", "ClassicScreen"]
COMMON = calls(reachable("Main") - set().union(*(reachable(s) for s in LAYOUTS)))


@pytest.mark.parametrize("screen", LAYOUTS)
def test_layout_offers_every_action(screen):
    missing = sorted(set(ACTIONS) - calls(reachable(screen)) - COMMON)
    assert not missing, f"{screen} has no way to: {', '.join(missing)}"
