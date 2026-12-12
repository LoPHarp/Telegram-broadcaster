"""Real Telegram via Telethon (MTProto, personal account). Checked by the developer manually — see STATUS.md."""
from __future__ import annotations

import asyncio
import datetime as _dt
import functools
import logging

from telethon import TelegramClient, utils
from telethon import errors as te
from telethon.sessions import SQLiteSession, StringSession
from telethon.tl.types import Channel, Chat, User

from .. import errors
from .base import Dialog, MediaFile, Me, QrToken, TelegramGateway

log = logging.getLogger(__name__)

_FORBIDDEN = tuple(getattr(te, n) for n in (
    "ChatWriteForbiddenError", "ChatAdminRequiredError", "ChatRestrictedError", "ChatSendMediaForbiddenError",
    "ChatSendPhotosForbiddenError", "ChatSendVideosForbiddenError", "ChatSendDocsForbiddenError",
    "ChatSendPlainForbiddenError", "ChatGuestSendForbiddenError", "ChatForbiddenError",
) if hasattr(te, n))
_NOT_FOUND = tuple(getattr(te, n) for n in (
    "ChannelPrivateError", "ChannelInvalidError", "PeerIdInvalidError", "ChatIdInvalidError", "ChannelPublicGroupNaError",
) if hasattr(te, n))


def _mapped(fn):
    @functools.wraps(fn)
    async def wrapper(self, *a, **kw):
        try:
            return await fn(self, *a, **kw)
        except errors.SendError:
            raise
        except te.FloodWaitError as e:
            raise errors.FloodWait(str(e), seconds=e.seconds)
        except te.SlowModeWaitError as e:
            raise errors.SlowMode(str(e), seconds=e.seconds)
        except te.UserBannedInChannelError as e:
            raise errors.Banned(str(e))
        except _FORBIDDEN as e:
            raise errors.WriteForbidden(str(e))
        except _NOT_FOUND as e:
            raise errors.ChatNotFound(str(e))
        except ValueError as e:  # entity cannot be resolved
            raise errors.ChatNotFound(str(e))
        except (ConnectionError, OSError, asyncio.TimeoutError) as e:
            raise errors.NetworkError(str(e))
    return wrapper


def _can_post(entity) -> str | None:
    """'group' / 'channel' if the account can post there, else None."""
    if isinstance(entity, User):
        return None
    if isinstance(entity, Chat):
        if getattr(entity, "left", False) or getattr(entity, "deactivated", False) or getattr(entity, "migrated_to", None) is not None:
            return None
        if entity.creator or entity.admin_rights:
            return "group"
        dbr = entity.default_banned_rights
        return None if dbr and dbr.send_messages else "group"
    if isinstance(entity, Channel):
        if getattr(entity, "left", False):
            return None
        if entity.broadcast:
            ar = entity.admin_rights
            return "channel" if entity.creator or (ar and ar.post_messages) else None
        if entity.creator or entity.admin_rights:
            return "group"
        if entity.banned_rights and entity.banned_rights.send_messages:
            return None
        dbr = entity.default_banned_rights
        return None if dbr and dbr.send_messages else "group"
    return None


class TelethonGateway(TelegramGateway):
    def __init__(self, session_path: str, api_id: int, api_hash: str, session_string: str | None = None):
        """session_string: the login decrypted from the password-protected file (kept only in memory)."""
        session = StringSession(session_string) if session_string else session_path
        self.client = TelegramClient(session, api_id, api_hash, device_model="Rassylka Desktop",
                                     app_version="1.0", lang_code="ru", system_lang_code="ru")
        self._qr = None
        self._usernames: dict = {}
        self._dialogs_loaded = False

    async def connect(self):
        if not self.client.is_connected():
            await self.client.connect()

    async def is_authorized(self):
        await self.connect()
        return await self.client.is_user_authorized()

    async def qr_start(self):
        await self.connect()
        if self._qr is None:
            self._qr = await self.client.qr_login()
        else:
            await self._qr.recreate()
        left = (self._qr.expires - _dt.datetime.now(tz=_dt.timezone.utc)).total_seconds()
        return QrToken(self._qr.url, max(5.0, left))

    async def qr_wait(self, timeout):
        try:
            await self._qr.wait(timeout)
            return "ok"
        except asyncio.TimeoutError:
            return "expired"
        except te.SessionPasswordNeededError:
            return "password"

    async def submit_password(self, password):
        try:
            await self.client.sign_in(password=password)
        except te.PasswordHashInvalidError:
            raise errors.WrongPassword()

    async def get_me(self):
        me = await self.client.get_me()
        name = " ".join(x for x in (me.first_name, me.last_name) if x) or (me.username or str(me.id))
        return Me(id=me.id, name=name, premium=bool(getattr(me, "premium", False)))

    async def logout(self):
        try:
            await self.client.log_out()
        except Exception:
            log.exception("logout")
        self._qr = None

    async def list_dialogs(self):
        out = []
        async for d in self.client.iter_dialogs():
            kind = _can_post(d.entity)
            if not kind:
                continue
            pid = utils.get_peer_id(d.entity)
            self._usernames[pid] = getattr(d.entity, "username", None)
            out.append(Dialog(pid, d.name or "", kind, getattr(d.entity, "participants_count", None) or 0))
        self._dialogs_loaded = True
        return out

    def username(self, peer_id):
        return self._usernames.get(peer_id)

    async def _peer(self, peer_id):
        if peer_id == "me":
            return "me"
        try:
            return await self.client.get_input_entity(peer_id)
        except ValueError:
            if not self._dialogs_loaded:
                await self.client.get_dialogs()
                self._dialogs_loaded = True
            return await self.client.get_input_entity(peer_id)

    async def download_avatar(self, peer_id, dest):
        try:
            ent = await self._peer(peer_id)
            path = await self.client.download_profile_photo(ent, file=dest, download_big=False)
            return bool(path)
        except Exception:
            log.info("avatar for %s not loaded", peer_id)
            return False

    @_mapped
    async def send_album(self, peer_id, files: list[MediaFile], caption):
        peer = await self._peer(peer_id)
        docs = all(f.kind == "document" for f in files)
        paths = [f.path for f in files]
        res = await self.client.send_file(
            peer, paths if len(paths) > 1 else paths[0], caption=caption or "", parse_mode="md",
            force_document=docs, supports_streaming=True)
        msgs = res if isinstance(res, list) else [res]
        return [m.id for m in msgs]

    @_mapped
    async def send_text(self, peer_id, text, reply_to=None):
        peer = await self._peer(peer_id)
        m = await self.client.send_message(peer, text, reply_to=reply_to, parse_mode="md", link_preview=True)
        return m.id

    async def delete_messages(self, peer_id, ids):
        try:
            peer = await self._peer(peer_id)
            res = await self.client.delete_messages(peer, ids, revoke=True)
        except Exception as e:
            raise errors.DeleteFailed(str(e))
        if not any(getattr(r, "pts_count", 0) for r in (res or [])):
            raise errors.DeleteFailed("nothing deleted")

    def export_session(self):
        if not self.client.session.auth_key:
            return None
        return StringSession.save(self.client.session)

    @staticmethod
    def write_plain_session(session_path: str, session_string: str):
        """Turns the in-memory login back into the usual session file (when the password is removed)."""
        ss = StringSession(session_string)
        sq = SQLiteSession(session_path)
        sq.set_dc(ss.dc_id, ss.server_address, ss.port)
        sq.auth_key = ss.auth_key
        sq.save()
        sq.close()

    async def get_views(self, peer_id, ids):
        peer = await self._peer(peer_id)
        msgs = await self.client.get_messages(peer, ids=list(ids))
        return {m.id: m.views for m in (msgs or []) if m is not None and getattr(m, "views", None) is not None}

    def message_link(self, peer_id, msg_id, username=None):
        return super().message_link(peer_id, msg_id, username or self._usernames.get(peer_id))

    async def close(self):
        if self.client.is_connected():
            await self.client.disconnect()
