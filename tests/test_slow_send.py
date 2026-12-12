"""A slow send (a video uploading for minutes, Telethon retrying the connection): times after it count from
the moment Telegram answered, and the long upload is not taken for a sleeping computer."""
import asyncio
from datetime import datetime, timedelta

from rassylka import errors
from rassylka.db import dt_parse
from tests.review_helpers import SlowGateway, _due, setup


def test_flood_wait_counts_from_the_answer_not_from_the_start(engine, repo, content, clock, gw):
    setup(engine, repo, content, 1)

    async def go():
        slow = SlowGateway(gw, clock, upload=timedelta(minutes=3))  # a video uploads for 3 minutes
        engine.gw = slow
        first = _due(engine, repo, clock)
        gw.failures[repo.channel(first.channel_id).tg_peer_id] = [errors.FloodWait("x", seconds=60)]
        slow.go.set()
        await engine.tick()
        return first

    first = asyncio.run(go())
    allowed = dt_parse(repo.get("next_send_allowed"))
    assert allowed == clock.t.replace(microsecond=0) + timedelta(seconds=60)
    assert dt_parse(repo.run(first.id).planned_at) >= clock.t


def test_network_retry_counts_from_the_answer(engine, repo, content, clock, gw):
    setup(engine, repo, content, 1, time_from=datetime(2026, 1, 1, 9).time(), time_to=datetime(2026, 1, 1, 20).time())

    async def go():
        slow = SlowGateway(gw, clock, upload=timedelta(minutes=7))  # Telethon kept retrying for 7 minutes
        engine.gw = slow
        first = _due(engine, repo, clock)
        gw.failures[repo.channel(first.channel_id).tg_peer_id] = [errors.NetworkError("down")]
        slow.go.set()
        await engine.tick()
        return first

    first = asyncio.run(go())
    r = repo.run(first.id)
    assert r.status == "rescheduled" and r.note == "network_retry"
    assert dt_parse(r.planned_at) > clock.t, "the retry is in the future, not already overdue"


def test_long_upload_is_not_taken_for_a_sleeping_computer(engine, repo, content, clock, gw):
    repo.set("missed_policy", "skip")
    ids = setup(engine, repo, content, 2, time_mode="fixed", time_fixed=datetime(2026, 1, 1, 14).time())
    runs = sorted(repo.active_runs(), key=lambda r: r.planned_at)
    assert len(runs) == 2 and len(ids) == 2

    async def go():
        slow = SlowGateway(gw, clock, upload=timedelta(minutes=10))
        slow.go.set()
        engine.gw = slow
        clock.t = dt_parse(runs[1].planned_at) + timedelta(seconds=30)  # both due
        engine._last_tick = clock.t - timedelta(seconds=30)
        assert await engine.step() is not None  # the first one goes, uploading for 10 minutes
        await engine.step()  # the second is not «missed» because of that upload

    asyncio.run(go())
    statuses = sorted(repo.run(r.id).status for r in runs)
    assert statuses == ["planned", "sent"], "the second waits for the pause, it is not skipped as «missed»"


def test_sleep_is_still_noticed(engine, repo, content, clock, gw):
    repo.set("missed_policy", "skip")
    setup(engine, repo, content, 1)
    r = repo.active_runs()[0]

    async def go():
        clock.t = dt_parse(r.planned_at) - timedelta(minutes=1)
        await engine.step()
        clock.t = dt_parse(r.planned_at) + timedelta(hours=2)  # the laptop slept through the publication
        await engine.step()

    asyncio.run(go())
    assert repo.run(r.id).status == "skipped" and repo.run(r.id).note == "missed"


def test_a_wrong_clock_does_not_stop_posting_for_years(engine, repo, content, clock, gw):
    setup(engine, repo, content, 1)
    repo.set("next_send_allowed", "2031-01-01T10:00:00")  # set while the PC clock showed 2031
    _due(engine, repo, clock)
    assert asyncio.run(engine.tick()) is not None
    from rassylka import summary
    repo.set("summary_last", "2031-01-01T00:00:00")
    clock.t = datetime(2026, 12, 8, 0, 5)
    assert summary.due(repo, clock.t)
