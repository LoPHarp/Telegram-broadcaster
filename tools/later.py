"""A message by a timer from the command line. Telegram holds it and sends it on time, even with the computer off.

    python tools/later.py send "Текст" --at +10m                 # to «Избранное»
    python tools/later.py send "Текст" --at "2026-12-24 09:00" --chat "Работа Лимассол"
    python tools/later.py list [--chat ...]
    python tools/later.py cancel 123 [--chat ...]

Needs the app to be logged in to Telegram once (QR). Uses that login and changes nothing in the app's data.
«--chat» accepts only chats already added in the app. With a password-protected login it asks for the password.
"""
import argparse
import asyncio
import getpass
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv  # noqa: E402
from telethon import TelegramClient  # noqa: E402
from telethon.sessions import SQLiteSession, StringSession  # noqa: E402

from rassylka import later, vault  # noqa: E402
from rassylka.db import Repo  # noqa: E402
from rassylka.paths import data_dir  # noqa: E402
from rassylka.session_store import ENC_NAME  # noqa: E402

NOT_LOGGED_IN = "Программа ещё не вошла в Telegram. Запустите «Рассылку» и один раз войдите по QR-коду."


def session_string(folder: Path) -> str:
    """The app's login, copied into memory: the running app keeps its own session file to itself."""
    enc, plain = folder / ENC_NAME, folder / "telegram.session"
    if enc.exists():
        try:
            return vault.load(str(enc), getpass.getpass("Пароль программы: "))
        except vault.WrongPassword:
            raise later.LaterError("Неверный пароль") from None
    if not plain.exists():
        raise later.LaterError(NOT_LOGGED_IN)
    sq = SQLiteSession(str(plain))
    try:
        if not sq.auth_key:
            raise later.LaterError(NOT_LOGGED_IN)
        return StringSession.save(sq)
    finally:
        sq.close()


def keys(folder: Path) -> tuple[int, str]:
    for env in (folder / ".env", Path(__file__).resolve().parents[1] / ".env"):
        if env.exists():
            load_dotenv(env, override=False)
    api_id, api_hash = os.environ.get("TG_API_ID", ""), os.environ.get("TG_API_HASH", "")
    if not (api_id.isdigit() and api_hash):
        raise later.LaterError(NOT_LOGGED_IN)
    return int(api_id), api_hash


async def run(a) -> None:
    folder = data_dir()
    api_id, api_hash = keys(folder)
    session = session_string(folder)
    db = folder / "rassylka.db"
    repo = Repo(str(db) if db.exists() else ":memory:")
    peer, title = later.find_chat(repo, a.chat)
    when = later.parse_when(a.at, datetime.now()) if a.cmd == "send" else None  # fails before connecting
    client = TelegramClient(StringSession(session), api_id, api_hash, device_model="Rassylka Desktop",
                            receive_updates=False)
    await client.connect()
    try:
        if not await client.is_user_authorized():
            raise later.LaterError(NOT_LOGGED_IN)
        if a.cmd == "send":
            mid = await later.schedule(client, peer, a.text, when, datetime.now())
            print(f"Отложено №{mid}: «{title}», {when:%d.%m.%Y в %H:%M}")
        elif a.cmd == "cancel":
            await later.cancel(client, peer, a.id)
            print(f"Отменено №{a.id} («{title}»)")
        else:
            rows = await later.waiting(client, peer)
            print(f"Ждут отправки в «{title}»: {len(rows)}")
            for mid, t, text in rows:
                print(f"  №{mid}  {t:%d.%m.%Y %H:%M}  {text}")
    finally:
        await client.disconnect()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Сообщение в Telegram по таймеру")
    sub = ap.add_subparsers(dest="cmd", required=True)
    send = sub.add_parser("send")
    send.add_argument("text")
    send.add_argument("--at", required=True)
    drop = sub.add_parser("cancel")
    drop.add_argument("id", type=int)
    for p in (send, drop, sub.add_parser("list")):
        p.add_argument("--chat", default=later.SAVED)
    try:
        asyncio.run(run(ap.parse_args(argv)))
    except later.LaterError as e:
        print(e)
        return 1
    except (OSError, ConnectionError) as e:
        print(f"Нет связи с Telegram: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
