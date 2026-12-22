"""One message by a timer, outside the mailing: Telegram's own «scheduled messages».

Telegram keeps the message on its side and sends it at the time, even if this computer is off; it is visible (and
can be edited or deleted) in the phone's Telegram. Used by tools/later.py.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from telethon.tl import functions

SAVED = "me"
SAVED_TITLE = "Избранное"
MIN_AHEAD = timedelta(seconds=60)    # Telegram sends a nearer (or past) time at once
MAX_AHEAD = timedelta(days=364)      # Telegram's own limit


class LaterError(ValueError):
    """Something the person should be told; the text is in Russian."""


def parse_when(text: str, now: datetime) -> datetime:
    """«09:30» (today or tomorrow), «2026-12-31 12:00», or «+10m», «+2h», «+1d» from now."""
    s = text.strip()
    try:
        if m := re.fullmatch(r"\+(\d+)\s*([mhd])", s):
            unit = {"m": "minutes", "h": "hours", "d": "days"}[m[2]]
            t = now + timedelta(**{unit: int(m[1])})
        elif re.fullmatch(r"\d{1,2}:\d{2}", s):
            t = datetime.combine(now.date(), datetime.strptime(s, "%H:%M").time())
            if t - now < MIN_AHEAD:
                t += timedelta(days=1)
        else:
            t = datetime.strptime(s, "%Y-%m-%d %H:%M")
    except (ValueError, OverflowError):
        raise LaterError(f"Не понимаю время «{text}». Можно: 09:30, 2026-12-31 12:00, +10m, +2h, +1d") from None
    _check_time(t, now)
    return t


def _check_time(t: datetime, now: datetime):
    if t - now < MIN_AHEAD:
        raise LaterError(f"Время {t:%d.%m.%Y %H:%M} уже прошло или меньше минуты вперёд")
    if t - now > MAX_AHEAD:
        raise LaterError("Telegram не откладывает сообщения больше чем на год")


def find_chat(repo, name: str):
    """(peer, title). Only «Избранное» or a chat already added in the app, so a message cannot go to a random chat."""
    q = (name or SAVED).strip().casefold()
    if q in (SAVED, SAVED_TITLE.casefold()):
        return SAVED, SAVED_TITLE
    chats = repo.channels()
    found = [c for c in chats if c.title.casefold() == q] or [c for c in chats if q in c.title.casefold()]
    if len(found) != 1:
        titles = ", ".join(f"«{c.title}»" for c in (found or chats)) or "ни одного"
        raise LaterError(f"{'Подходит несколько чатов' if found else 'Такого чата в программе нет'}: {titles}")
    return found[0].tg_peer_id, found[0].title


async def _entity(client, peer):
    if peer != SAVED:
        await client.get_dialogs()  # a fresh connection does not know the chats by their ids yet
    return await client.get_input_entity(peer)


async def schedule(client, peer, text: str, when: datetime, now: datetime) -> int:
    if not text.strip():
        raise LaterError("Текст сообщения пустой")
    _check_time(when, now)
    msg = await client.send_message(await _entity(client, peer), text, schedule=when.astimezone())
    return msg.id


async def waiting(client, peer) -> list[tuple[int, datetime, str]]:
    """(id, local time, text) of the messages still waiting in this chat, the nearest first."""
    res = await client(functions.messages.GetScheduledHistoryRequest(peer=await _entity(client, peer), hash=0))
    rows = [(m.id, m.date.astimezone().replace(tzinfo=None), getattr(m, "message", "") or "") for m in res.messages]
    return sorted(rows, key=lambda r: r[1])


async def cancel(client, peer, msg_id: int):
    if msg_id not in [r[0] for r in await waiting(client, peer)]:
        raise LaterError(f"Отложенного сообщения №{msg_id} в этом чате нет")
    await client(functions.messages.DeleteScheduledMessagesRequest(peer=await _entity(client, peer), id=[msg_id]))
