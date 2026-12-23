**English** · [Русский](GUIDE.ru.md)

# Telegram broadcaster: the full guide

Everything is described here: what the program does, how to install it, what each button means and what to do when something does not work. You do not have to read it all.

## Don’t feel like reading? Give this file to an AI

1. Download the file: open [GUIDE.md](https://github.com/LoPHarp/Telegram-broadcaster/blob/main/GUIDE.md) on GitHub and press the download button above the text on the right.
2. Attach it to a chat with any AI assistant: ChatGPT, Claude, Gemini or another one.
3. Paste this text and add your question:

```text
I have attached the guide to a program called “Telegram broadcaster”. Help me with it.
Explain in plain words and go one step at a time: give a step, wait for my answer, give the next one.
Rely on the guide. If the answer is not in it, say so, do not invent buttons or settings.
My system: (Windows or Linux).
My question: 
```

> [!WARNING]
> Never paste your `api_hash`, password, login code, QR code or files from the data folder into a chat with an AI. They are not needed to help you. Cover them on screenshots too.

**Questions you can ask:** “Take me through the installation from scratch”, “Make me a schedule: 12 chats, once a week, weekdays only”, “Rewrite my announcement as three variants with substitutions”, “A post did not go out, help me find out why”.

<details>
<summary><b>Notes for the AI assistant</b></summary>

- First find out the operating system and the step the person is stuck on. Give one step at a time and check the result.
- Take the names of buttons and sections from this file word for word. The window can be in English or Russian, and the guide exists in both. The window has four layouts with buttons in different places, so ask which one is chosen first.
- Do not ask for `api_hash`, a password, a login code, a QR code, the `.env` file or the `telegram.session` file. If the person has sent the login file, advise them to end the program’s session: Telegram → Settings → Devices.
- Do not advise deleting the data folder before a backup has been made: it holds the chats, the texts and the journal.
- If a post did not go out, go through [Posts do not go out](#posts-do-not-go-out) from top to bottom.
- Do not advise a pause of less than 3 minutes, ways around Telegram’s limits, or posting where advertising is forbidden.
- If you are asked for variants of a text, write substitutions like this: `{Selling|Offering}`. Check that the sentence reads well with every word in the braces.
- Do not claim anything that is not in the file. The code is open and can be checked.

</details>

## Contents

- [The program in short](#the-program-in-short)
- [Glossary](#glossary)
- [What you will need](#what-you-will-need)
- [Installation](#installation)
- [First start](#first-start)
- [Your first posts in five steps](#your-first-posts-in-five-steps)
- [The main window and its four layouts](#the-main-window-and-its-four-layouts)
- [Chats](#chats)
- [The announcement](#the-announcement)
- [The schedule](#the-schedule)
- [How posts go out](#how-posts-go-out)
- [Calendar, journal and statistics](#calendar-journal-and-statistics)
- [Settings](#settings)
- [How not to get limited by Telegram](#how-not-to-get-limited-by-telegram)
- [Posts do not go out](#posts-do-not-go-out)
- [Error messages](#error-messages)
- [Common questions](#common-questions)
- [Where the data is kept](#where-the-data-is-kept)
- [Updating, moving and removing](#updating-moving-and-removing)
- [For developers](#for-developers)

## The program in short

The program publishes your announcements in Telegram groups and channels on a schedule. It runs on your computer and writes from your own account, without bots.

The path of every post:

1. **The announcement.** You write the text and add pictures once.
2. **The schedule.** You choose the days and the time. The program lays the posts out on a calendar.
3. **The queue.** At the set hour the posts go out one by one, with a pause between chats.
4. **The journal.** You see what went out, what did not and why.

**What the program does not do:** it does not write private messages, does not join chats, does not post anywhere you have not added.

> [!IMPORTANT]
> Posts go out only while the computer is on and the program is running. You can close the window: the program stays near the clock.

## Glossary

| Word | What it is |
|---|---|
| **Chat** | A group or a channel the announcement goes to. The window sometimes calls them channels |
| **Shared variant** | The announcement every chat gets unless it has its own |
| **Variant** | The same announcement in other words or with other pictures |
| **Substitution** | Words to choose from, right in the text: `{Selling\|Offering}`. One is taken each time |
| **Template** | A saved announcement you can put back later |
| **Period** | How often the announcement goes out: once in so many days |
| **Spread** | Put the posts of different chats on different days |
| **One-off post** | A post outside the schedule, it goes once |
| **Saved Messages** | Your personal chat in Telegram. Tests go there |
| **Active hours** | The hours inside which the program picks a time itself |
| **Days off** | Days when nothing is published |

## What you will need

| What | Where to get it | Cost |
|---|---|---|
| A computer with Windows 10/11 or Linux | | |
| Python 3.11 or newer | [python.org](https://www.python.org/downloads/) | free |
| A Telegram account that is a member of the chats you need | | free |
| `api_id` and `api_hash` | [my.telegram.org](https://my.telegram.org) | free |

> [!NOTE]
> The program signs in to Telegram as one more device. Telegram may limit an account that sends out advertising, especially if people report it. The program makes pauses and stops at the first sign of a limit, but nobody can give you a guarantee. Read [the advice](#how-not-to-get-limited-by-telegram) before you turn posting on.

## Installation

You can simply have a look first: the command with `showcase` opens a window with made-up chats. There is nothing to set up and nothing is sent anywhere.

### Windows

1. Install Python from [python.org](https://www.python.org/downloads/). In the first window of the installer tick **Add python.exe to PATH**.
2. On the [project page](https://github.com/LoPHarp/Telegram-broadcaster) press **Code → Download ZIP** and unpack the archive, for example into Documents.
3. Open the unpacked folder, click the address bar, type `cmd` and press Enter. A black window opens.
4. Run these one by one:

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python tools\showcase.py en
```

5. Do you like it? Close the demo and start the real program:

```bat
.venv\Scripts\python run.py
```

### Linux

```bash
git clone https://github.com/LoPHarp/Telegram-broadcaster.git
cd Telegram-broadcaster
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python tools/showcase.py en   # look at it with made-up data
.venv/bin/python run.py                 # run it for real
```

If `.venv` is not created on Ubuntu or Debian, install the `python3-venv` package. If the window does not open, install `libxcb-cursor0` and `libegl1`.

### Starting it next time

Installation is needed only once. After that open the same folder and run just the last command, `python run.py` from `.venv`.

## First start

The window opens in Russian. Press **EN** in the top right corner of the sign-in screen to switch. Later the language is in the bottom right corner and in **Settings → Appearance**.

### Step 1. Telegram keys

1. Press **Open my.telegram.org** and sign in with your phone number. The code comes to Telegram itself, not by SMS.
2. Open **API development tools**. Any title and short name will do. Press **Create application**.
3. Copy `App api_id` (digits) and `App api_hash` (32 characters) into the program and press **Save and connect**.

This is not the password to your account, but nobody needs to see it.

### Step 2. Signing in to Telegram

1. On your phone: **Settings → Devices → Link Desktop Device**.
2. Point the camera at the code in the window. The code refreshes by itself.
3. If the account has a cloud password, the program will ask for it.

A new device appears in Telegram’s list of devices. From that list you can disconnect the program at any time. Next time you will not have to sign in.

## Your first posts in five steps

Posting is on from the very beginning. If you would rather prepare everything first, turn it off with the main switch and turn it on at the end.

1. **Add chats.** Press **Add channels** and tick the ones you need. Two or three are enough to begin with.
2. **Write the announcement** on the “Announcement” step and add pictures. On the right you see how it will look in Telegram.
3. **Send a test.** **Test to Saved Messages** sends the announcement only to you.
4. **Choose the days and the time** on the “Schedule” step and press **Done**. The calendar opens, and the days of this post light up for a few seconds.
5. **Check the chats.** The menu **Posting → Check chats** tells you in advance where the announcement will not be accepted. If everything is green, turn posting on.

## The main window and its four layouts

The window has four layouts. The features are the same, only their places differ. They switch at once, without a restart: **Settings → Appearance → Window layout**.

| Layout | How it is arranged | Who it suits |
|---|---|---|
| **Console** | A menu on the left, one page at a time, an overview first. On from the start | Those who opened the program for the first time |
| **Planner** | A week as a table: chats in rows, days in columns. Posts can be dragged | Those who think in days |
| **Messenger** | Like Telegram: the list of chats on the left, in a chat you see what went out and what is planned | Those who think in chats |
| **Classic** | Everything on one screen: chats, the announcement or the schedule, the journal | Those who have many chats |

<img src="media/en/classic.png" width="100%" alt="The Classic layout: the list of chats, the schedule with a calendar and the journal">

The same in every layout:

- **The menu** at the top: File, Edit, View, Posting, Help. Every command is there.
- **Search** (**Ctrl+K**) finds both a chat and a command by name.
- **The main switch.** When posting is off, nothing goes out, but everything else works.
- **The status bar** at the bottom: the connection to Telegram, the pause, active hours, errors, the language RU / EN. Almost everything in it can be clicked.
- **The cross does not close the program** if your system has icons near the clock: the window hides there and the work goes on. To leave, right-click the icon and choose **Quit**.
- **Envelopes.** When a post goes out, an envelope flies up to your account. Animations can be turned off in the appearance settings.

## Chats

**Add channels** lists only the chats your account may write to: groups where members are allowed to, and channels where you are an admin. Private conversations are not there.

- **The switch of a chat.** A chat that is off stays in the list with all its settings, but nothing goes there.
- **Delete previous.** When a new post is out, the old one in this chat is deleted. In that order: until the new one has gone, the old one stays.
- **Remove from list** takes the chat out of the program. Nothing is deleted from Telegram.
- **Check chats** (the “Posting” menu) asks Telegram what you may do in every chat and compares it with the announcement. Nothing is sent. Green means you can post, yellow means with restrictions, red means you cannot.

The check sees only the rights Telegram reports. It does not see anti-spam bots and rules such as “no links for newcomers”.

## The announcement

<img src="media/en/ad.png" width="100%" alt="The “Announcement” step: variants, pictures, text and preview">

Everything is saved by itself.

### Text

| What | How |
|---|---|
| Bold | Select the words and press **B** or **Ctrl+B**. In the text: `**word**` |
| Italic | **I** or **Ctrl+I**. In the text: `__word__` |
| Link | The button with a chain. In the text: `[words](https://address)` |
| Substitution | The **Substitution** button. In the text: `{Selling\|Offering}` |

An ordinary message holds 4096 characters, a caption under pictures 1024, or 4096 with Telegram Premium. The counter at the bottom shows how much you have typed.

### Pictures and files

Add them with the button or drag them from a folder. Drag to change the order. Up to 10 photos and videos go as one album.

- **Send.** “All pictures at once”, “one random picture” or several random ones. With random pictures the posts in different chats differ. Documents always go.
- **Text as caption to attachments.** On: the text and the pictures are one message. Off: the pictures go first, then the text as a reply to them.

The program keeps its own copies of the files, so you can move or delete the originals.

### Making posts differ

Identical messages in a dozen chats look like spam. There are three ways to vary them, and they add up:

1. **Substitutions** change words inside the text. They can be nested: `{Urgent|{Very|Extremely} good price}`.
2. **Variants** change the whole text and the pictures. They go out in turn, and neighbouring chats get different ones.
3. **Random pictures** change the set of photos.

The dice in the preview shows another combination. Press it a few times and check that every sentence reads well.

### An announcement of a chat’s own

Open the chat and choose in the lists “Text” and “Pictures and files” where to take them from: **From the shared variant** or own ones. Shared ones change together with the shared variant, own ones do not.

- **Edit → Revert to shared variant** removes the own text of one chat.
- **Shared variant to all channels** does the same for all of them. The program shows who has their own text and asks again.

### Templates

The **Templates** button saves an announcement with its pictures and puts it back: in place of the open variant or as a new one. In “Console” and “Planner” you can drag a template right onto the announcement.

## The schedule

At the top you choose whose schedule it is: **Common for all** or **Own for this chat**.

### Which days

**Repeat.** The announcement goes out regularly:

- **Period:** once in so many days. It starts at every 7 days.
- **Days:** which weekdays are allowed.
- **Nearest fitting day:** on means the earliest one that fits. Off means a random one.
- **More** opens other rules: the last days of the period or always the same day.

**By calendar.** You mark the days yourself. A click picks a day, **Ctrl + click** adds or removes one, **Shift + click** takes all the days in a row. **Own time for each day** lets you type a time for every one.

The calendar gives hints: **advised** is a free day far from the others, **free** is an open day, **busy** means that day already has three posts or more.

### What time

**Random** within a range, for example from 10:00 to 14:00, or **Exact**. The dice rolls again: another day, another time or another range.

- A time the program picks **itself** is always inside active hours. It will not set anything for the night.
- A time **you** set does not change. If you set 23:30, it is 23:30.

### Spread automatically

If many chats share one schedule, their posts gather on the same days. **Spread automatically** moves them apart. First the program only shows with arrows what goes where. Nothing changes until you press **Apply**. **Spread again** offers another layout, and after applying there is **Take back**.

### Done

The **Done** button opens the calendar. Envelopes fly to the days of this post, and those days stay lit for a few seconds.

### A one-off post

Need to send something once without touching the schedule? **Posting → Add a one-off post…**: choose the chat, what to send (a variant of the announcement or a new text) and the time. While the post is waiting, you can change it, move it or skip it.

### Moving a planned post

- In “Planner” drag it to another day.
- In the journal type the time right in the row, change the day with the ‹ › arrows, or drag a row onto another one to swap them.
- **Publish now** sends it at once. It counts as this cycle’s post, the next one follows the schedule.

## How posts go out

- Chats go **one by one** with a random pause between them, from 4 to 10 minutes to begin with. The pause applies to “Publish now” too.
- **Telegram asked to wait?** The whole queue waits, then goes on by itself.
- **No internet?** The program tries again every 5 minutes until the posting window ends.
- **The connection broke in the middle of sending?** If the album has gone and the text has not, only the text is sent. There is no repeat.
- **A chat refused twice in a row?** The program switches it off and explains why.
- **The account is limited for spam?** All posting is switched off. Only a person can turn it back on.
- **The computer was off?** The program does what is chosen in the [settings](#settings). It starts at “Pick the nearest free time”.

## Calendar, journal and statistics

### Calendar

All the posts of all the chats by day. At the bottom are the names of the colours. Click a name, and the program explains what it means while the matching days blink. Click a day to see its posts.

<img src="media/en/calendar.png" width="100%" alt="The calendar of all posts for a month">

### Journal

Three tabs: **Upcoming**, **History** and **Problems**. Posts that went out have an **Open in Telegram** link, and in channels also views. **File → Export the journal to CSV…** saves a table for Excel.

| Status | What it means |
|---|---|
| scheduled | Waiting for its time |
| moved | It could not go on time, a new time is set |
| posted | Went out on time |
| posted later | Went out, but later than planned |
| error | Did not go out, the reason is next to it |
| skipped | Nothing went out this time. The reason is next to it |

### Statistics

How many posts went out, what share succeeded, errors, views and a comparison with the previous period. Below are posts by day, by weekday and hour, and by chat. Choose the period and the chat at the top. Telegram shows views only in channels.

<img src="media/en/stats.png" width="100%" alt="The statistics page with charts">

## Settings

Everything applies at once.

| Section | What is inside | To begin with |
|---|---|---|
| **Publishing** | The pause between chats. Switch a chat off after two refusals in a row. No more than so many posts a day | 4–10 minutes, switch off, no limit |
| **Active hours** | The hours inside which the program picks a time itself | 7:00–21:00 |
| **Days off** | Holidays: by dates or by clicks in a calendar | none |
| **If the computer was off** | Post when it is back on, don’t post, or pick the nearest free time | the nearest free time |
| **Text variants** | In turn or at random | in turn |
| **Summary to Saved Messages** | A report once a day: what went out, what did not and why. If nothing happened, it is not sent | on, at 00:00 |
| **Backup** | Save everything to one file and load it back. The program also makes a copy once a day and keeps the last 7 | |
| **System** | Start with the system. Keep the computer awake | don’t start, keep awake |
| **Appearance** | Window layout, theme, text size, density, scale, colour, animations, language | Console, dark |

Posts over the daily limit move to the nearest day with room.

### Account

Click your name at the top. It shows whose name the posts go out under, and **Log out** is there too: the chats and texts are kept.

**Protect with a password.** The Telegram login is kept in the program’s data folder. Whoever gets a copy of it can write as you. If somebody else uses the computer, set a password: the program will ask for it at the start. It cannot be recovered, but you can sign in again with a QR code.

### Keyboard shortcuts

| Keys | Action |
|---|---|
| Ctrl+K | Search chats and commands |
| Ctrl+B, Ctrl+I | Bold, italic |
| Ctrl + wheel, Ctrl+=, Ctrl+− | Zoom the window |
| Ctrl+0 | Actual size |
| Alt+←, Alt+→ | Back and forward through the pages |
| Ctrl+Q | Quit |

## How not to get limited by Telegram

Telegram watches for identical messages from personal accounts. The main cause of limits is reports from members.

1. **Post only where advertising is allowed.** Read the rules of the chat.
2. **No more than 15–20 chats** per account.
3. **A pause of 4–10 minutes.** The program lets you set less than three, but warns you.
4. **Two or three variants of the text** and substitutions.
5. **A random time** and a random day instead of exact ones.
6. **Did a chat switch itself off?** Find out why first, then switch it on.

**If a limit has come anyway**, the program switches posting off and shows the button **Open @SpamBot**. The bot tells you when the limit ends. Do not turn posting on before that. Then begin with fewer chats and longer pauses.

## Posts do not go out

Go from top to bottom:

1. **Is posting on?** The main switch is at the top or in the menu.
2. **Is there a connection?** The status bar should say “Telegram connected”.
3. **Is the chat on?** If the program switched it off, the reason is under its name.
4. **Is there anything to send?** Empty variants do not go. Neither does a text that is too long: the program warns with a red line.
5. **Is the post planned?** Open **Journal → Upcoming**. If it is empty, check the days in the schedule and the days off.
6. **What is in “Problems”?** The reason of every error is written there.
7. **Test it live:** **Test to Saved Messages**. If it arrives, the program is fine and the matter is the rights in that chat. Then **Check chats** will help.

## Error messages

| Text | What to do |
|---|---|
| writing forbidden | Open the chat in Telegram and try to write yourself. It does not work? Ask an admin or remove the chat |
| you were banned | Write to an admin or remove the chat |
| chat not found | The chat was deleted, made private, or you were removed. Take it off the list |
| text too long | Shorten it or turn off “Text as caption to attachments” |
| Telegram asked to wait | Nothing, the program will wait. If it repeats, make the pause longer |
| slow mode in the chat | Nothing, the post will go when it can |
| attached file is gone | Remove the picture and add it again |
| Telegram refused the file | Replace the file: its format or size did not fit |
| no internet | Check the internet. The post will go next time |
| sending was interrupted | The program was closed while sending. Look in the chat: the post may have gone out |
| went out only in part | A part is already in the chat. Open it by the link and delete it or add the rest |
| account limited for spam | [What to do](#how-not-to-get-limited-by-telegram) |
| Telegram login reset | Sign in again with the QR code. The posts will wait |

**Errors during installation**

| Text | What to do |
|---|---|
| `python` is not recognized as an internal or external command | Reinstall Python with **Add python.exe to PATH** ticked and open a new black window |
| `can't open file 'run.py'` | You are in the wrong folder. You need the one with `requirements.txt` |
| `No module named PySide6` or another name | The `pip install` step was skipped, or the program was not started from `.venv` |

If nothing helped, open **Help → Open the log folder**. The file `rassylka.log` holds technical details. Look through it before sending it to anybody: it may contain names of chats.

## Common questions

**Do the posts go out under my name?** Yes, as if you wrote them yourself. In channels, under the channel’s name.

**Does it work when the computer is off?** No. When you turn it on, the program deals with what it missed the way you chose in the settings.

**Can I use Telegram on my phone meanwhile?** Yes, the program is just one more device.

**Can I run it on two computers?** Better on one, otherwise both will publish the same thing.

**How do I change the announcement everywhere at once?** Change the shared variant. It does not touch chats with their own text; for those there is **Shared variant to all channels**.

**Why does a group have no views?** Telegram counts them only in channels.

**Why is the planned time not what I expected?** With a random time the program picks the minute inside the range. If you need an exact one, choose **Exact**.

**Does it work on a Mac?** Not tested. The program is made for Windows and Linux.

**What does it cost?** Nothing. The code is open.

**Is it legal?** The program writes where you can write anyway. Following the rules of the chats, Telegram’s terms and the advertising laws of your country is up to you.

## Where the data is kept

| System | Folder |
|---|---|
| Windows | `%APPDATA%\Rassylka` |
| Linux | `~/.local/share/rassylka` |

| File | What is in it |
|---|---|
| `rassylka.db` | Chats, texts, the schedule, the journal, the settings |
| `files/` | Copies of your pictures and files |
| `backups/` | The last seven backups |
| `telegram.session` | The Telegram login. **Never send it to anybody.** With a password there is an encrypted `telegram.session.enc` instead |
| `.env` | `api_id` and `api_hash`. **Nobody needs these either** |
| `logs/` | Technical records |

**What leaves the computer:** only the posts themselves and the usual exchange with Telegram. The program has no server of its own.

## Updating, moving and removing

**To update.** Quit the program. Download the new version into a new folder or run `git pull`, then run `pip install -r requirements.txt` again. The settings are safe, they are kept separately.

**To move to another computer.** **Settings → Backup → Save to file…**, and on the new computer **Load from file…**. The Telegram login is not in the file, so you will sign in with a QR code. Close the program on the old computer.

**To remove.** Delete the program’s folder and the data folder. In Telegram open **Settings → Devices** and end the program’s session.

## For developers

| Folder | What is in it |
|---|---|
| `rassylka/schedule.py` | Choosing days and times |
| `rassylka/engine.py` | The queue: pauses, retries, limits, missed posts |
| `rassylka/posting.py`, `content.py` | Putting one post together and sending it |
| `rassylka/rearrange.py` | “Spread” and moving by hand |
| `rassylka/db.py` | The SQLite database |
| `rassylka/errors.py`, `strings.py` | Telegram errors in plain words, texts in two languages |
| `rassylka/gateway/` | The connection to Telegram: a real one and a fake one for the demo and the tests |
| `rassylka/ui/` | The window on Qt Quick: `backend/` in Python, `qml/` the look itself |
| `tests/` | Tests without the network or the real Telegram |
| `tools/` | The demo, filming the video and pictures, a load simulation |

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

**The Windows installer** is built by `installer\build_windows.bat`. It needs Python and [Inno Setup 6](https://jrsoftware.org/isinfo.php). The finished file appears in the `dist` folder.
