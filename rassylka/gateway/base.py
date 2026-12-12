from __future__ import annotations

import abc
from dataclasses import dataclass, field


@dataclass
class Me:
    id: int
    name: str
    premium: bool = False


@dataclass
class Dialog:
    peer_id: int
    title: str
    kind: str  # "group" | "channel"
    members: int = 0


@dataclass
class QrToken:
    url: str
    expires_in: float  # seconds


@dataclass
class MediaFile:
    path: str
    kind: str  # photo | video | document
    name: str = ""
    size: int = 0


@dataclass
class SentLog:
    """What a gateway actually sent; used by the fake gateway and tests."""
    peer_id: int
    kind: str  # album | text
    files: list = field(default_factory=list)
    text: str | None = None
    reply_to: int | None = None
    ids: list = field(default_factory=list)


@dataclass
class ChatCheck:
    """What the account may post in a chat right now, from the rights Telegram gives it there."""
    can_post: bool = True  # False: read-only for us (not an admin of a channel, writing closed, left)
    text: bool = True
    photos: bool = True
    videos: bool = True
    docs: bool = True
    links: bool = True
    slow_mode: bool = False  # ordinary members may write only once in a while


SAVED = "me"  # peer for Saved Messages


class TelegramGateway(abc.ABC):
    """Everything the app needs from Telegram. Implementations raise rassylka.errors.*"""

    @abc.abstractmethod
    async def connect(self) -> None: ...

    @abc.abstractmethod
    async def is_authorized(self) -> bool: ...

    @abc.abstractmethod
    async def qr_start(self) -> QrToken: ...

    @abc.abstractmethod
    async def qr_wait(self, timeout: float) -> str:
        """Returns 'ok', 'expired' or 'password'."""

    @abc.abstractmethod
    async def submit_password(self, password: str) -> None: ...

    @abc.abstractmethod
    async def get_me(self) -> Me: ...

    @abc.abstractmethod
    async def logout(self) -> None: ...

    @abc.abstractmethod
    async def list_dialogs(self) -> list[Dialog]:
        """Only chats the account can post into (п.3.2)."""

    @abc.abstractmethod
    async def download_avatar(self, peer_id: int | str, dest: str) -> bool: ...

    @abc.abstractmethod
    async def send_album(self, peer_id, files: list[MediaFile], caption: str | None) -> list[int]: ...

    @abc.abstractmethod
    async def send_text(self, peer_id, text: str, reply_to: int | None = None) -> int: ...

    @abc.abstractmethod
    async def delete_messages(self, peer_id, ids: list[int]) -> None: ...

    async def check_chat(self, peer_id) -> ChatCheck:
        """The account's rights in that chat (asks Telegram afresh). Raises ChatNotFound and the usual errors."""
        return ChatCheck()

    def is_connected(self) -> bool:
        """True while the connection to Telegram is up (as far as the gateway knows)."""
        return True

    def export_session(self) -> str | None:
        """The login as a string (to keep it encrypted); None when there is no login."""
        return None

    async def get_views(self, peer_id, ids: list[int]) -> dict[int, int]:
        """Views of own messages (channels only). Message id → views; missing ids are left out."""
        return {}

    def message_link(self, peer_id, msg_id: int, username: str | None = None) -> str | None:
        if username:
            return f"https://t.me/{username}/{msg_id}"
        pid = abs(int(peer_id))
        s = str(pid)
        if s.startswith("100") and len(s) > 10:
            s = s[3:]
        return f"https://t.me/c/{s}/{msg_id}"

    async def close(self) -> None:
        pass
