<div align="center">

**English** · [Русский](README.ru.md)

<img src="media/logo.png" width="88" alt="">

# Telegram broadcaster

**Posts your announcements to Telegram chats on a schedule, from your own account.**

![Python](https://img.shields.io/badge/Python-3.11+-2f6beb?style=flat-square&labelColor=1e2329)
![PySide6](https://img.shields.io/badge/PySide6-Qt_Quick-2f6beb?style=flat-square&labelColor=1e2329)
![Telethon](https://img.shields.io/badge/Telethon-1.36+-2f6beb?style=flat-square&labelColor=1e2329)
![SQLite](https://img.shields.io/badge/SQLite-2f6beb?style=flat-square&labelColor=1e2329)
![Windows | Linux](https://img.shields.io/badge/Windows_|_Linux-2f6beb?style=flat-square&labelColor=1e2329)

<img src="media/en/demo.webp" width="100%" alt="A month of posts, auto-spread, envelopes flying to their days, a post going out by the timer, statistics">

[Full quality video](media/en/demo.mp4) · the chats and announcements in the video and pictures are invented

**[The full guide](GUIDE.md)** · you can give it to an AI, and it will explain everything

</div>

## Why

One announcement has to appear in dozens of chats every week: on different days, not all at once, not at night, and without losing track of where it has already been. The program does that. You write the text and choose the days once, and the calendar shows the rest.

## How it looks

**Everything on one screen: chats, the schedule, the calendar and the journal**

<img src="media/en/classic.png" width="100%" alt="The Classic layout">

<table>
<tr>
<td width="50%"><b>A month of posts</b><br><img src="media/en/calendar.png" alt="Calendar"></td>
<td width="50%"><b>Statistics</b><br><img src="media/en/stats.png" alt="Statistics"></td>
</tr>
<tr>
<td><b>The announcement and its preview</b><br><img src="media/en/ad.png" alt="Announcement editor"></td>
<td><b>The light theme</b><br><img src="media/en/light.png" alt="Light theme"></td>
</tr>
</table>

This is the Classic layout. There are three more with the same features, and they switch in the settings without a restart:

<table>
<tr>
<td width="33%"><b>Console</b><br><img src="media/en/pult.png" alt="Console"></td>
<td width="33%"><b>Planner</b><br><img src="media/en/planner.png" alt="Planner"></td>
<td width="33%"><b>Messenger</b><br><img src="media/en/messenger.png" alt="Messenger"></td>
</tr>
</table>

## What it does

- **Schedule.** Repeat every few days or mark days in a calendar. The time is exact or random within a range. A post can be dragged to another day.
- **Spread automatically.** Puts the posts of different chats on different days. It shows the proposal first and applies it when you agree.
- **Every post is a little different.** Text variants take turns, substitutions such as `{Selling|For sale}` change the words, and pictures can be drawn at random.
- **Shared or individual.** One text and schedule for all chats, or separate ones for any chat.
- **One-off posts.** Send something once at a chosen time without touching the schedule.
- **Journal and statistics.** What went out, what did not and why, on which days and hours, how many views.
- **Chat check.** Shows in advance where the announcement will not be accepted.

## Careful with your account

- There is always a random pause between chats. A daily limit and days off are there too.
- A time the program picks itself is never at night. A time you set yourself is not changed.
- When Telegram asks to wait, the whole queue waits.
- If the account is limited for spam, all posting stops, and only a person can turn it back on.
- A chat that refuses twice in a row is switched off, with the reason explained.
- If the connection breaks in the middle of an album, only the missing part is sent, without a repeat.

The program writes only to chats you added yourself. Please follow the rules of those chats and of Telegram.

## How it works

```mermaid
flowchart LR
    A[Announcement<br>and variants] --> C[Planner<br>days, hours, limits]
    B[Chat<br>schedules] --> C
    C --> D[Queue<br>one by one, with pauses]
    D --> E[Telegram]
    E -- sent / error --> F[(Journal)]
    F --> C
```

## Try it without Telegram

A window with invented chats. It connects to nothing and sends nothing.

```bash
git clone https://github.com/LoPHarp/Telegram-broadcaster.git
cd Telegram-broadcaster
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python tools/showcase.py en
```

On Windows write `python` instead of `python3` and `.venv\Scripts\` instead of `.venv/bin/`.

## Run it for real

```bash
.venv/bin/python run.py
```

You need `api_id` and `api_hash` from [my.telegram.org](https://my.telegram.org) and a QR code sign-in. Posts go out while the program is running, and it can stay near the clock. Every step is in [the guide](GUIDE.md#first-start).

## Privacy

Your data stays on your computer, and the program has no server of its own. The Telegram login can be encrypted with a password.

## Quality

- More than 300 automated tests, including real mouse clicks on every page of all four layouts.
- A simulation of 300 chats over two weeks with lost connections, Telegram limits, crashes and user actions. After every step it checks for duplicates, lost posts and posts on days off.

What is where in the code is described [in the guide](GUIDE.md#for-developers).
