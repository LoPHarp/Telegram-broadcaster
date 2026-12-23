"""Shared pieces of the QML bridge: constants, small helpers and every signal (in one class, so each part
can name the signals its properties notify)."""
from __future__ import annotations

import os
from datetime import date

from PySide6.QtCore import Property, QUrl, Signal

PALETTE = ["#6A5ACD", "#2F7F7A", "#96703F", "#3C7FA0", "#8E4F6E", "#5B7A3A", "#4A5568"]
ACCENTS = ("#2F6BEB", "#7A4FE0", "#C2305F", "#1F8A5B", "#C2600F", "#5A6B7D")
ADVISED_GAP = 3  # below this pause between chats the settings warn (the user may still choose it)
AVATAR_TTL = 24 * 3600
LAYOUT_DEFAULTS = {"channelsW": 250, "propsW": 280, "journalH": 200, "previewW": 330,
                   "channelsOn": True, "propsOn": True, "journalOn": True}
UI_VARIANTS = ("pult", "planner", "messenger", "classic")  # layouts of the main window, the first is the default
TOOL_TABS = ("settings", "account", "calendar", "stats")
# seconds between connection attempts while Telegram is unreachable at startup (Windows autostart often runs
# before the network is up): quick at first, then once a minute
RETRY_STEPS = (10, 20, 30, 60)


def initials(title: str) -> str:
    words = [w for w in "".join(c if c.isalnum() or c.isspace() else " " for c in title).split() if w]
    if not words:
        return "?"
    return (words[0][0] + (words[1][0] if len(words) > 1 else "")).upper()


def color_for(peer) -> str:
    try:
        return PALETTE[abs(int(peer)) % len(PALETTE)]
    except (TypeError, ValueError):
        return PALETTE[0]


def file_url(path: str | None) -> str:
    return QUrl.fromLocalFile(path).toString() if path and os.path.exists(path) else ""


def face(ch) -> dict:
    """What an Avatar needs to draw a chat."""
    return {"avatar": file_url(ch.avatar_path), "initials": initials(ch.title), "color": color_for(ch.tg_peer_id)}


def round_avatar(src: str, dst: str, size: int = 96) -> bool:
    """Square PNG with slightly rounded corners (alpha), so QML needs no shader mask."""
    try:
        from PIL import Image, ImageDraw
        im = Image.open(src).convert("RGB")
        w, h = im.size
        k = min(w, h)
        im = im.crop(((w - k) // 2, (h - k) // 2, (w - k) // 2 + k, (h - k) // 2 + k)).resize((size, size), Image.LANCZOS)
        big = Image.new("L", (size * 4, size * 4), 0)
        ImageDraw.Draw(big).rounded_rectangle([0, 0, size * 4 - 1, size * 4 - 1], radius=size * 4 // 8, fill=255)
        im.putalpha(big.resize((size, size), Image.LANCZOS))
        im.save(dst, "PNG")
        return True
    except Exception:
        return False


def _dmy(iso: str) -> str:
    try:
        return date.fromisoformat(iso).strftime("%d.%m.%Y")
    except ValueError:
        return iso


def fmt_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return str(n)


ZOOMS = (0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.75, 2.0)


class Signals:
    langChanged = Signal()
    screenChanged = Signal()
    loginChanged = Signal()
    meChanged = Signal()
    stateChanged = Signal()
    editorChanged = Signal()
    editorReset = Signal()
    scheduleChanged = Signal()
    calendarChanged = Signal()
    journalChanged = Signal()
    settingsChanged = Signal()
    dialogsChanged = Signal()
    tabsChanged = Signal()
    channelsChanged = Signal()
    layoutChanged = Signal()
    bigCalendarChanged = Signal()
    planCalendarChanged = Signal()
    loginDone = Signal(bool)
    toast = Signal(str, str)  # text, kind (info|error)
    sessionChanged = Signal()
    zoomChanged = Signal()
    noticesChanged = Signal()
    channelGlitch = Signal(int)
    trayMessage = Signal(str)
    accountAlertChanged = Signal()
    chatCheckChanged = Signal()
    statsChanged = Signal()
    templatesChanged = Signal()
    spreadChanged = Signal()
    runsMoved = Signal("QVariant")  # publications changed places: the calendars show them flying to the new day
    postSent = Signal()        # a post has just gone out: the window lets a letter fly
    overviewChanged = Signal()
    holdChanged = Signal()
    openPage = Signal(str)     # show a page of the layout (from the calendar legend)
    openSettings = Signal(int)  # show a section of «Настройки»
    tabActivated = Signal(str)  # a tab was asked for (menu, palette, a click): the layouts without tabs show its page

    # A QML binding that calls a slot (chatRuns, periodRuns, …) re-runs only when a *property* it reads changes;
    # naming a signal does nothing. These carry no value, a binding reads one to be told «ask again».
    journalWatch = Property(int, lambda self: 0, notify=journalChanged)
    channelsWatch = Property(int, lambda self: 0, notify=channelsChanged)
    editorWatch = Property(int, lambda self: 0, notify=editorChanged)
    spreadWatch = Property(int, lambda self: 0, notify=spreadChanged)
