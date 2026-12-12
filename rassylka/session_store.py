"""Where the Telegram login lives: a plain session file, or the same login encrypted with the user's password.

The app folder is in the user profile (AppData on Windows), never next to the .exe: a running program cannot
rewrite its own .exe, and a one-file build unpacks itself into a temporary folder on every start.
"""
from __future__ import annotations

import os
from typing import Callable

from . import vault

ENC_NAME = "telegram.session.enc"


class SessionStore:
    def __init__(self, data_dir: str, make_gateway: Callable, plain_files: tuple[str, ...] = (),
                 write_plain: Callable | None = None):
        """make_gateway(session_string | None) → gateway; None means the plain session file.
        write_plain(session_string) turns a session string back into the plain file."""
        self.enc_path = os.path.join(data_dir, ENC_NAME)
        self.make_gateway = make_gateway
        self.plain_files = plain_files
        self.write_plain = write_plain

    def protected(self) -> bool:
        return os.path.exists(self.enc_path)

    def open(self, password: str | None = None):
        """Gateway for the stored login. Raises vault.WrongPassword."""
        if self.protected():
            return self.make_gateway(vault.load(self.enc_path, password or ""))
        return self.make_gateway(None)

    async def protect(self, gw, password: str):
        s = gw.export_session()
        if not s:
            raise RuntimeError("no session")
        vault.save(self.enc_path, s, password)
        await gw.close()
        for p in self.plain_files:
            vault.wipe(p)
        return self.make_gateway(s)

    async def unprotect(self, gw, password: str):
        s = vault.load(self.enc_path, password)  # checks the password
        await gw.close()
        if self.write_plain:
            self.write_plain(s)
        vault.wipe(self.enc_path)
        return self.make_gateway(None)

    def forget(self):
        """Forgotten password: the protected login is deleted, a new QR login follows."""
        vault.wipe(self.enc_path)
        for p in self.plain_files:
            vault.wipe(p)
        return self.make_gateway(None)
