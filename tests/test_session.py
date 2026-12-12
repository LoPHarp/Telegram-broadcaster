"""Password protection of the Telegram login."""
import asyncio
import os

import pytest

from rassylka import vault
from rassylka.gateway.fake import FakeGateway
from rassylka.session_store import SessionStore


def test_encrypt_roundtrip_and_wrong_password():
    blob = vault.encrypt("секрет".encode(), "пароль")
    assert b"\xd1\x81" not in blob  # nothing readable inside
    assert vault.decrypt(blob, "пароль") == "секрет".encode()
    with pytest.raises(vault.WrongPassword):
        vault.decrypt(blob, "другой")
    with pytest.raises(vault.WrongPassword):
        vault.decrypt(b"garbage", "пароль")


def test_wipe_removes_file(tmp_path):
    p = tmp_path / "s"
    p.write_bytes(b"x" * 100)
    vault.wipe(str(p))
    assert not p.exists()


def test_store_protect_open_unprotect(tmp_path):
    plain = tmp_path / "telegram.session"
    plain.write_text("plain login")
    made = []
    written = []

    def make(s):
        made.append(s)
        return FakeGateway(authorized=True)

    store = SessionStore(str(tmp_path), make, (str(plain),), written.append)
    gw = make(None)
    assert not store.protected()
    asyncio.run(store.protect(gw, "1234"))
    assert store.protected() and not plain.exists() and made[-1] == "demo-session"
    assert b"demo-session" not in (tmp_path / "telegram.session.enc").read_bytes()
    with pytest.raises(vault.WrongPassword):
        store.open("0000")
    store.open("1234")
    assert made[-1] == "demo-session"
    with pytest.raises(vault.WrongPassword):
        asyncio.run(store.unprotect(gw, "bad"))
    asyncio.run(store.unprotect(gw, "1234"))
    assert not store.protected() and written == ["demo-session"] and made[-1] is None


def test_forget_deletes_protected_login(tmp_path):
    store = SessionStore(str(tmp_path), lambda s: FakeGateway())
    asyncio.run(store.protect(FakeGateway(authorized=True), "1234"))
    store.forget()
    assert not store.protected()


def test_telethon_session_string_to_file_and_back(tmp_path):
    from telethon.crypto import AuthKey
    from telethon.sessions import SQLiteSession, StringSession

    from rassylka.gateway.telethon_gw import TelethonGateway
    ss = StringSession()
    ss.set_dc(2, "149.154.167.51", 443)
    ss.auth_key = AuthKey(os.urandom(256))
    s = ss.save()
    path = str(tmp_path / "telegram")
    TelethonGateway.write_plain_session(path, s)
    back = SQLiteSession(path)
    assert back.auth_key.key == ss.auth_key.key and back.dc_id == 2
    assert StringSession.save(back) == s
    back.close()
