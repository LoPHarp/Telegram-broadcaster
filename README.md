<div align="center">

**English** · [Русский](README.ru.md)

<img src="media/logo.png" width="88" alt="">

# Rassylka

**Posts your announcements to Telegram chats on a schedule, from your own account.**

![Python](https://img.shields.io/badge/Python-3.11+-5b7fa8?style=flat-square&labelColor=1e1f22)
![PySide6](https://img.shields.io/badge/PySide6-Qt_Quick-5b7fa8?style=flat-square&labelColor=1e1f22)
![Telethon](https://img.shields.io/badge/Telethon-1.36+-5b7fa8?style=flat-square&labelColor=1e1f22)
![SQLite](https://img.shields.io/badge/SQLite-5b7fa8?style=flat-square&labelColor=1e1f22)
![Windows | Linux](https://img.shields.io/badge/Windows_|_Linux-5b7fa8?style=flat-square&labelColor=1e1f22)

<img src="media/en/demo.webp" width="100%" alt="Dragging a post, automatic layout, publishing and statistics">

[Full quality video](media/en/demo.mp4) · all chats and announcements shown are invented

[User guide (Russian)](docs/manual/РУКОВОДСТВО.md) · [Developer notes (Russian)](docs/РАЗРАБОТКА.md)

</div>

## Why

One announcement has to appear in dozens of chats every week: on different days, not all at once, not at night, and without losing track of where it has already been. The app does that. You write the text and pick the days once, and the calendar shows the rest.

## What it does

- **Schedule.** Pick days in a calendar, with an exact time or a random one within a range. Drag a post to another day with the mouse.
- **Automatic layout.** Auto-spread distributes posts over the days so that they don't go out back to back. It shows the proposal first and applies it when you agree.
- **Text variants.** Several variants take turns, and substitutions such as `{Selling|For sale}` make each post slightly different.
- **Shared or individual.** One text and schedule for all chats, or separate ones for any chat.
- **Photos and files.** Build an album with a caption next to a live Telegram-style preview.
- **Journal and statistics.** What went out, what didn't and why, and channel views.

## Four window layouts

The same features in each. Switch in the settings.

<table>
<tr>
<td width="50%"><b>Console</b><br><img src="media/en/pult.png" alt="Console"></td>
<td width="50%"><b>Planner</b><br><img src="media/en/planner.png" alt="Planner"></td>
</tr>
<tr>
<td><b>Messenger</b><br><img src="media/en/messenger.png" alt="Messenger"></td>
<td><b>Classic</b><br><img src="media/en/classic.png" alt="Classic"></td>
</tr>
</table>

**An announcement and how it will look in Telegram**

<img src="media/en/ad.png" width="100%" alt="Announcement editor and preview">

## Careful with your account

- There is always a pause between chats, plus an optional daily limit, active hours and blocked days.
- When Telegram asks to wait, the whole queue waits. Late posts move to the morning instead of going out at night.
- If the account is limited for spam, all posting stops, and only a person can turn it back on.
- A chat that refuses a post twice in a row is switched off, with the reason explained.
- A connection lost in the middle of an album doesn't cause a repeat: only the missing part is sent.

The app writes only to chats you added yourself. Please follow the rules of those chats and of Telegram.

## How it works

```mermaid
flowchart LR
    A[Announcement<br>and variants] --> C[Planner<br>days, pauses, limits]
    B[Chat<br>schedules] --> C
    C --> D[Queue]
    D --> E[Telegram]
    E -- sent / error --> F[(Journal)]
    F --> C
```

## Try it without Telegram

A window with invented data. It connects to nothing and sends nothing. Run in the project folder:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python run.py --demo
```

On Windows use `.venv\Scripts\` instead of `.venv/bin/`. The language switch is in the bottom right corner.

## Run it for real

```bash
.venv/bin/python run.py
```

You need an `api_id` and `api_hash` from [my.telegram.org](https://my.telegram.org) (the app asks for them) and a QR code login. Posts go out while the app is running, and it can stay in the tray.

## Privacy

Your data stays on your computer, and the app has no server of its own. The Telegram login can be encrypted with a password.

## Quality

- About 300 automated tests, including real mouse clicks on every page of all four layouts.
- A simulation of 300 chats over two weeks with lost connections, Telegram limits, crashes and user actions. After every step it checks for duplicates, lost posts and posts at night.

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

| Folder | Contents |
|---|---|
| `rassylka/` | scheduling, queue, sending, database |
| `rassylka/gateway/` | Telegram connection: a real one and a fake one for tests |
| `rassylka/ui/` | Qt Quick window in Russian and English |
| `tests/` | tests and simulation |
| `installer/` | Windows installer |
