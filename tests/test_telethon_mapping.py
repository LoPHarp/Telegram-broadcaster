"""п.9 — Telethon exceptions are mapped onto app errors (no network involved)."""
import asyncio
import errno

import pytest
from telethon import errors as te

from rassylka import errors
from rassylka.gateway.telethon_gw import TelethonGateway, _mapped


class Dummy:
    def __init__(self, exc):
        self.exc = exc

    @_mapped
    async def go(self):
        raise self.exc


@pytest.mark.parametrize("exc,expected,seconds", [
    (te.FloodWaitError(request=None, capture=120), errors.FloodWait, 120),
    (te.SlowModeWaitError(request=None, capture=300), errors.SlowMode, 300),
    (te.ChatWriteForbiddenError(request=None), errors.WriteForbidden, 0),
    (te.ChatAdminRequiredError(request=None), errors.WriteForbidden, 0),
    (te.ChannelPrivateError(request=None), errors.ChatNotFound, 0),
    (ConnectionError("offline"), errors.NetworkError, 0),
    (OSError(errno.ENETUNREACH, "Network is unreachable"), errors.NetworkError, 0),
    (te.ServerError(request=None, message="RPC_CALL_FAIL", code=500), errors.NetworkError, 0),
    # the account, not the chat: the whole mailing has to stop
    (te.PeerFloodError(request=None), errors.SpamLimited, 0),
    (te.UserRestrictedError(request=None), errors.SpamLimited, 0),
    (te.UserBannedInChannelError(request=None), errors.SpamLimited, 0),
    (te.AuthKeyUnregisteredError(request=None), errors.AuthLost, 0),
    (te.SessionRevokedError(request=None), errors.AuthLost, 0),
    (te.UserDeactivatedBanError(request=None), errors.AccountBanned, 0),
    (te.MediaCaptionTooLongError(request=None), errors.TooLong, 0),
    (te.PhotoInvalidDimensionsError(request=None), errors.MediaInvalid, 0),
    (FileNotFoundError(2, "No such file", "/x/a.jpg"), errors.FileMissing, 0),
])
def test_mapping(exc, expected, seconds):
    with pytest.raises(expected) as ei:
        asyncio.run(Dummy(exc).go())
    assert ei.value.seconds == seconds


@pytest.mark.parametrize("exc", [
    ValueError("some bug far from Telegram"),  # used to become «chat not found» and could switch a good chat off
    OSError(errno.ENOSPC, "No space left on device"),  # used to become «no network» and retry all day
    PermissionError(13, "Permission denied"),
])
def test_unrelated_errors_are_not_disguised(exc):
    with pytest.raises(type(exc)):
        asyncio.run(Dummy(exc).go())


def test_account_errors_are_flagged():
    assert errors.SpamLimited().account and errors.AuthLost().account and errors.AccountBanned().account
    assert not errors.WriteForbidden().account and not errors.NetworkError().account


def test_gateway_constructs_without_network(tmp_path):
    gw = TelethonGateway(str(tmp_path / "s"), 1, "x" * 32)
    assert gw.message_link(-1001234567890, 5) == "https://t.me/c/1234567890/5"
    assert gw.message_link(-100123, 5, "mychan") == "https://t.me/mychan/5"


@pytest.mark.parametrize("ext", [".webp", ".bmp", ".jpg", ".png"])
def test_every_picture_shown_as_a_photo_is_one_telethon_sends_as_a_photo(tmp_path, ext):
    """Telethon takes only .jpg/.png for photos: a .webp or .bmp went out as a file (or broke the album)."""
    from PIL import Image
    from telethon import utils

    from rassylka.gateway.telethon_gw import photo_path

    src = tmp_path / f"a{ext}"
    Image.new("RGB", (40, 30), "red").save(src)
    out = photo_path(str(src), str(tmp_path / "out"))
    assert utils.is_image(out)
    with Image.open(out) as im:
        assert im.size == (40, 30)
