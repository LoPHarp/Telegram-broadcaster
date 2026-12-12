"""Helpers for tests of changes made while a post is on its way (a gateway that waits for the test)."""
import asyncio
from datetime import datetime, timedelta

from rassylka.db import dt_parse
from rassylka.schedule import Schedule
from tests.conftest import add_channels

MON = datetime(2026, 12, 7).date()


def setup(engine, repo, content, n=3, **sk):
    ids = add_channels(repo, n)
    content.set_global_text("Продам кафе")
    engine.set_schedule(None, Schedule(cycle_start=MON, **sk))
    return ids


class SlowGateway:
    """Wraps the fake gateway: every send waits for the test to let it go (and may move the clock meanwhile)."""

    def __init__(self, gw, clock, upload=timedelta(0)):
        self.gw, self.clock, self.upload = gw, clock, upload
        self.started = asyncio.Event()
        self.go = asyncio.Event()

    def __getattr__(self, name):
        return getattr(self.gw, name)

    async def _wait(self):
        self.started.set()
        await self.go.wait()
        self.clock.t += self.upload

    async def send_text(self, peer, text, reply_to=None):
        await self._wait()
        return await self.gw.send_text(peer, text, reply_to)

    async def send_album(self, peer, files, caption):
        await self._wait()
        return await self.gw.send_album(peer, files, caption)


def _due(engine, repo, clock):
    first = min(repo.active_runs(), key=lambda r: r.planned_at)
    clock.t = dt_parse(first.planned_at) + timedelta(seconds=30)
    return first


async def _send_with(engine, repo, clock, gw, change):
    """Starts sending the first due publication, makes `change` while it is on its way, then lets it finish."""
    slow = SlowGateway(gw, clock)
    engine.gw = slow
    first = _due(engine, repo, clock)
    task = asyncio.ensure_future(engine.tick())
    await slow.started.wait()
    change()
    slow.go.set()
    await task
    return first
