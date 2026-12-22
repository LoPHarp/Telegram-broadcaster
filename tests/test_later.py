"""Messages by a timer (tools/later.py): Telegram's own «scheduled messages», on a stand-in client."""
import asyncio
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from rassylka import later
from rassylka.db import Repo

NOW = datetime(2026, 12, 22, 23, 0)


class Client:
    def __init__(self):
        self.sent, self.deleted, self.waiting, self.dialogs_read = [], [], [], 0

    async def get_dialogs(self):
        self.dialogs_read += 1

    async def get_input_entity(self, peer):
        return ("peer", peer)

    async def send_message(self, entity, text, schedule=None):
        self.sent.append((entity, text, schedule))
        return SimpleNamespace(id=len(self.sent))

    async def __call__(self, request):
        name = type(request).__name__
        if name == "DeleteScheduledMessagesRequest":
            self.deleted.append((request.peer, list(request.id)))
            return None
        return SimpleNamespace(messages=self.waiting)


def test_times():
    assert later.parse_when("09:30", NOW) == datetime(2026, 12, 23, 9, 30)   # already past today → tomorrow
    assert later.parse_when("23:15", NOW) == datetime(2026, 12, 22, 23, 15)
    assert later.parse_when("2026-12-31 12:00", NOW) == datetime(2026, 12, 31, 12, 0)
    assert later.parse_when("+10m", NOW) == NOW + timedelta(minutes=10)
    assert later.parse_when("+2h", NOW) == NOW + timedelta(hours=2)
    assert later.parse_when("+1d", NOW) == NOW + timedelta(days=1)


@pytest.mark.parametrize("text", ["2026-12-01 10:00", "+0m", "soon", "25:00", "2028-01-01 10:00"])
def test_bad_times_are_refused(text):
    # Telegram sends a message with a time in the past at once, so it must never get that far
    with pytest.raises(later.LaterError):
        later.parse_when(text, NOW)


def test_default_is_saved_messages():
    c = Client()
    mid = asyncio.run(later.schedule(c, "me", "привет", NOW + timedelta(minutes=5), NOW))
    assert mid == 1 and c.sent[0][0] == ("peer", "me") and c.sent[0][1] == "привет"
    assert c.sent[0][2].tzinfo is not None and c.sent[0][2].replace(tzinfo=None) == NOW + timedelta(minutes=5)


def test_empty_text_is_refused():
    with pytest.raises(later.LaterError):
        asyncio.run(later.schedule(Client(), "me", "  ", NOW + timedelta(minutes=5), NOW))


def test_only_a_chat_added_in_the_app_and_only_one():
    repo = Repo(":memory:")
    repo.add_channel(-100111, "Работа Лимассол", "group")
    repo.add_channel(-100222, "Работа Пафос", "group")
    assert later.find_chat(repo, "лимассол") == (-100111, "Работа Лимассол")
    assert later.find_chat(repo, "me") == ("me", "Избранное")
    for bad in ("Работа", "Ларнака"):
        with pytest.raises(later.LaterError):
            later.find_chat(repo, bad)


def test_list_and_cancel():
    c = Client()
    c.waiting = [SimpleNamespace(id=7, message="второе", date=datetime(2026, 12, 23, 12, 0).astimezone()),
                 SimpleNamespace(id=5, message="первое", date=datetime(2026, 12, 23, 9, 0).astimezone())]
    rows = asyncio.run(later.waiting(c, "me"))
    assert [(r[0], r[2]) for r in rows] == [(5, "первое"), (7, "второе")]
    asyncio.run(later.cancel(c, "me", 7))
    assert c.deleted == [(("peer", "me"), [7])]
    with pytest.raises(later.LaterError):
        asyncio.run(later.cancel(c, "me", 99))


def test_command_uses_the_app_login_and_sends_nothing_real(tmp_path, monkeypatch, capsys):
    """The whole command with a made-up login: reads the app's session and keys, talks to a stand-in client."""
    import importlib.util
    from pathlib import Path
    from telethon.crypto import AuthKey
    from telethon.sessions import SQLiteSession

    spec = importlib.util.spec_from_file_location("later_tool", Path(__file__).parents[1] / "tools" / "later.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)

    sq = SQLiteSession(str(tmp_path / "telegram"))
    sq.set_dc(2, "149.154.167.40", 443)
    sq.auth_key = AuthKey(bytes(range(256)))
    sq.save()
    sq.close()
    monkeypatch.setenv("RASSYLKA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("TG_API_ID", "12345")
    monkeypatch.setenv("TG_API_HASH", "0" * 32)
    made = []

    class Stand(Client):
        def __init__(self, *a, **kw):
            super().__init__()
            made.append(self)

        async def connect(self): pass
        async def disconnect(self): pass
        async def is_user_authorized(self): return True

    monkeypatch.setattr(tool, "TelegramClient", Stand)
    assert tool.main(["send", "напоминание", "--at", "+10m"]) == 0
    assert made[0].sent[0][:2] == (("peer", "me"), "напоминание")
    assert "Отложено №1" in capsys.readouterr().out
    assert tool.main(["send", "x", "--at", "2020-01-01 10:00"]) == 1 and len(made) == 1
