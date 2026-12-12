"""Password protection of the Telegram login: AES-256-GCM, key from the password via scrypt."""
from __future__ import annotations

import hashlib
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"RSV1"
SCRYPT = {"n": 2 ** 15, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024, "dklen": 32}


class WrongPassword(Exception):
    pass


def _key(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, **SCRYPT)


def encrypt(data: bytes, password: str) -> bytes:
    salt, nonce = os.urandom(16), os.urandom(12)
    return MAGIC + salt + nonce + AESGCM(_key(password, salt)).encrypt(nonce, data, MAGIC)


def decrypt(blob: bytes, password: str) -> bytes:
    if not blob.startswith(MAGIC) or len(blob) < len(MAGIC) + 28:
        raise WrongPassword("damaged file")
    salt, nonce, body = blob[4:20], blob[20:32], blob[32:]
    try:
        return AESGCM(_key(password, salt)).decrypt(nonce, body, MAGIC)
    except InvalidTag:
        raise WrongPassword() from None


def save(path: str, text: str, password: str):
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(encrypt(text.encode("utf-8"), password))
    os.replace(tmp, path)


def load(path: str, password: str) -> str:
    with open(path, "rb") as f:
        return decrypt(f.read(), password).decode("utf-8")


def wipe(path: str):
    """Overwrite with zeros, then delete (best effort: SSDs may keep old blocks)."""
    try:
        n = os.path.getsize(path)
        with open(path, "r+b") as f:
            f.write(b"\0" * n)
            f.flush()
            os.fsync(f.fileno())
    except OSError:
        pass
    try:
        os.remove(path)
    except OSError:
        pass
