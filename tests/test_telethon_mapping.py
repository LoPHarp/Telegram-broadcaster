"""п.9 — Telethon exceptions are mapped onto app errors (no network involved)."""
import asyncio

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
    (te.UserBannedInChannelError(request=None), errors.Banned, 0),
    (te.ChannelPrivateError(request=None), errors.ChatNotFound, 0),
    (ValueError("Could not find the input entity"), errors.ChatNotFound, 0),
    (ConnectionError("offline"), errors.NetworkError, 0),
])
def test_mapping(exc, expected, seconds):
    with pytest.raises(expected) as ei:
        asyncio.run(Dummy(exc).go())
    assert ei.value.seconds == seconds


def test_gateway_constructs_without_network(tmp_path):
    gw = TelethonGateway(str(tmp_path / "s"), 1, "x" * 32)
    assert gw.message_link(-1001234567890, 5) == "https://t.me/c/1234567890/5"
    assert gw.message_link(-100123, 5, "mychan") == "https://t.me/mychan/5"
