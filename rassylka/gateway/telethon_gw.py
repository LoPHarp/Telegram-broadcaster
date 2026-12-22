"""Real Telegram via Telethon (MTProto, personal account). Checked by the developer manually — see STATUS.md."""
from __future__ import annotations

import asyncio
import datetime as _dt
import errno
import functools
import logging
import os
import socket
import tempfile

from telethon import TelegramClient, utils
from telethon import errors as te
from telethon.sessions import SQLiteSession, StringSession
from telethon.tl.types import Channel, Chat, User

from .. import errors
from ..textfmt import to_tg_html
from .base import ChatCheck, Dialog, MediaFile, Me, QrToken, TelegramGateway

log = logging.getLogger(__name__)

def _errs(*names):
    """Telethon error classes by name; names missing in this Telethon version are skipped."""
    return tuple(getattr(te, n) for n in names if hasattr(te, n))


_FORBIDDEN = _errs(
    "ChatWriteForbiddenError", "ChatAdminRequiredError", "ChatRestrictedError", "ChatSendMediaForbiddenError",
    "ChatSendPhotosForbiddenError", "ChatSendVideosForbiddenError", "ChatSendDocsForbiddenError",
    "ChatSendPlainForbiddenError", "ChatGuestSendForbiddenError", "ChatForbiddenError", "ChatSendGifsForbiddenError",
    "TopicClosedError")
_NOT_FOUND = _errs("ChannelPrivateError", "ChannelInvalidError", "PeerIdInvalidError", "ChatIdInvalidError",
                   "ChannelPublicGroupNaError", "TopicDeletedError")
# the account itself is limited: every other chat would refuse the same way (stop the whole mailing).
# USER_BANNED_IN_CHANNEL is what a spam-limited account gets in public groups (Telegram Desktop shows
# «you are restricted from posting to public groups» with a link to @SpamBot for it), not a ban by one admin —
# an admin's ban comes as CHAT_WRITE_FORBIDDEN / CHANNEL_PRIVATE.
_SPAM = _errs("PeerFloodError", "UserRestrictedError", "UserBannedInChannelError")
_ACCOUNT_GONE = _errs("UserDeactivatedBanError", "UserDeactivatedError")
_AUTH_LOST = _errs("AuthKeyUnregisteredError", "SessionRevokedError", "SessionExpiredError", "AuthKeyInvalidError",
                   "AuthKeyDuplicatedError")
_TOO_LONG = _errs("MessageTooLongError", "MediaCaptionTooLongError")
_BAD_MEDIA = _errs("MediaInvalidError", "PhotoInvalidDimensionsError", "ImageProcessFailedError", "PhotoExtInvalidError",
                   "PhotoInvalidError", "FilePartsInvalidError", "FilePartTooBigError", "FilePartsMissingError",
                   "MediaEmptyError", "WebpageMediaEmptyError", "PhotoSaveFileInvalidError", "VideoContentTypeInvalidError")
# OSError numbers that mean «no connection» (the rest — disk, rights, missing files — are not about the network)
_NET_ERRNO = {getattr(errno, n) for n in (
    "ENETUNREACH", "ENETDOWN", "ENETRESET", "EHOSTUNREACH", "EHOSTDOWN", "ECONNREFUSED", "ECONNRESET", "ECONNABORTED",
    "ETIMEDOUT", "EPIPE", "ENOTCONN", "ESHUTDOWN", "EADDRNOTAVAIL") if hasattr(errno, n)}
_NET_ERRNO |= {10050, 10051, 10052, 10053, 10054, 10057, 10060, 10061, 10064, 10065}  # the same on Windows (WSAE*)


def map_error(e: BaseException) -> errors.SendError | None:
    """The app's error for a Telethon / OS exception; None when it is something else (a bug, not Telegram)."""
    if isinstance(e, errors.SendError):
        return e
    if isinstance(e, (te.FloodWaitError, getattr(te, "FloodPremiumWaitError", te.FloodWaitError))):
        return errors.FloodWait(str(e), seconds=e.seconds)
    if isinstance(e, te.SlowModeWaitError):
        return errors.SlowMode(str(e), seconds=e.seconds)
    if isinstance(e, _SPAM):
        return errors.SpamLimited(str(e))
    if isinstance(e, _ACCOUNT_GONE):
        return errors.AccountBanned(str(e))
    if isinstance(e, _AUTH_LOST) or isinstance(e, te.UnauthorizedError):
        return errors.AuthLost(str(e))
    if isinstance(e, _FORBIDDEN):
        return errors.WriteForbidden(str(e))
    if isinstance(e, _NOT_FOUND):
        return errors.ChatNotFound(str(e))
    if isinstance(e, _TOO_LONG):
        return errors.TooLong(str(e))
    if isinstance(e, _BAD_MEDIA):
        return errors.MediaInvalid(str(e))
    if isinstance(e, te.ForbiddenError):  # 403 that this Telethon does not know by name: «you may not write here»
        return errors.WriteForbidden(str(e))
    if isinstance(e, (te.ServerError, te.TimedOutError)):  # Telegram's side is busy: try again later
        return errors.NetworkError(str(e))
    if isinstance(e, (FileNotFoundError, IsADirectoryError)):
        return errors.FileMissing(str(e))
    if isinstance(e, (ConnectionError, asyncio.TimeoutError, TimeoutError, socket.gaierror)):
        return errors.NetworkError(str(e))
    if isinstance(e, OSError) and (e.errno in _NET_ERRNO or getattr(e, "winerror", None) in _NET_ERRNO):
        return errors.NetworkError(str(e))
    return None


def _mapped(fn):
    @functools.wraps(fn)
    async def wrapper(self, *a, **kw):
        try:
            return await fn(self, *a, **kw)
        except Exception as e:
            mapped = map_error(e)
            if mapped is None or mapped is e:
                raise
            raise mapped from e
    return wrapper


def photo_path(path: str, folder: str) -> str:
    """Telethon sends only .jpg / .png as photos: other pictures are turned into a JPEG copy in `folder`."""
    if utils.is_image(path):
        return path
    from PIL import Image
    out = os.path.join(folder, os.path.splitext(os.path.basename(path))[0] + ".jpg")
    os.makedirs(folder, exist_ok=True)
    with Image.open(path) as im:
        im = im.convert("RGBA")
        flat = Image.new("RGB", im.size, "white")  # JPEG has no transparency
        flat.paste(im, mask=im.getchannel("A"))
        flat.save(out, "JPEG", quality=92)
    return out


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


def chat_check(entity) -> ChatCheck:
    """Rights from a fresh Chat/Channel object: admins may do everything; others are limited by the chat's
    default restrictions and by their own (Channel.banned_rights). send_media is the old «no media at all» flag,
    send_photos/videos/docs the newer granular ones."""
    if _can_post(entity) is None:
        return ChatCheck(can_post=False)
    slow = bool(getattr(entity, "slowmode_enabled", False))
    if getattr(entity, "creator", False) or getattr(entity, "admin_rights", None):
        return ChatCheck()  # admins are not limited by the chat's restrictions or slow mode
    rights = [r for r in (getattr(entity, "banned_rights", None), getattr(entity, "default_banned_rights", None)) if r]

    def banned(*names):
        return any(getattr(r, n, False) for r in rights for n in names)

    return ChatCheck(text=not banned("send_messages", "send_plain"), photos=not banned("send_media", "send_photos"),
                     videos=not banned("send_media", "send_videos"), docs=not banned("send_media", "send_docs"),
                     links=not banned("embed_links"), slow_mode=slow)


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
        await self.connect()  # Telethon gives up reconnecting after a few tries: connect again before sending
        if peer_id == "me":
            return "me"
        try:
            return await self.client.get_input_entity(peer_id)
        except ValueError:
            pass
        try:
            if not self._dialogs_loaded:
                await self.client.get_dialogs()
                self._dialogs_loaded = True
            return await self.client.get_input_entity(peer_id)
        except ValueError as e:  # the chat is not among the dialogs any more (left, deleted, kicked)
            raise errors.ChatNotFound(str(e)) from e

    def is_connected(self) -> bool:
        return self.client.is_connected()

    async def download_avatar(self, peer_id, dest):
        try:
            ent = await self._peer(peer_id)
            path = await self.client.download_profile_photo(ent, file=dest, download_big=False)
            return bool(path)
        except Exception:
            log.info("avatar for %s not loaded", peer_id)
            return False

    @_mapped
    async def check_chat(self, peer_id):
        peer = await self._peer(peer_id)
        return chat_check(await self.client.get_entity(peer))  # a request: the rights are fresh, not cached

    @_mapped
    async def send_album(self, peer_id, files: list[MediaFile], caption):
        peer = await self._peer(peer_id)
        docs = all(f.kind == "document" for f in files)
        with tempfile.TemporaryDirectory(prefix="rassylka-send-") as tmp:
            # a folder per file: two pictures may share a name (a.webp, a.bmp)
            paths = [photo_path(f.path, os.path.join(tmp, str(i))) if f.kind == "photo" else f.path
                     for i, f in enumerate(files)]
            res = await self.client.send_file(
                peer, paths if len(paths) > 1 else paths[0], caption=to_tg_html(caption or ""), parse_mode="html",
                force_document=docs, supports_streaming=True)
        msgs = res if isinstance(res, list) else [res]
        return [m.id for m in msgs]

    @_mapped
    async def send_text(self, peer_id, text, reply_to=None):
        peer = await self._peer(peer_id)
        m = await self.client.send_message(peer, to_tg_html(text), reply_to=reply_to, parse_mode="html",
                                           link_preview=True)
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
