"""A change made while a publication is on its way (schedule, pause, switching a chat off, the dice):
the post that went out keeps its record and the chat gets no second post in the same cycle."""
import asyncio
from datetime import timedelta

import pytest

from rassylka.db import dt_parse
from rassylka.schedule import Schedule
from tests.review_helpers import MON, SlowGateway, _due, _send_with, setup


@pytest.mark.parametrize("what", ["replan", "schedule", "gap", "switch_off", "reroll", "blackout"])
def test_change_while_sending_keeps_the_post_and_plans_no_twin(engine, repo, content, clock, gw, what):
    ids = setup(engine, repo, content, 3)
    changes = {
        "replan": lambda: engine.replan(),
        "schedule": lambda: engine.set_schedule(None, Schedule(cycle_start=MON, weekdays=[3, 4])),
        "gap": lambda: (repo.set("gap_min", 5), engine.replan()),
        "switch_off": lambda: engine.set_channel_enabled(first_cid[0], False),
        "reroll": lambda: engine.reroll(None),
        "blackout": lambda: engine.set_blackout([{"from": "2026-12-20", "to": "2026-12-21"}]),
    }
    first_cid = [min(repo.active_runs(), key=lambda r: r.planned_at).channel_id]
    first = asyncio.run(_send_with(engine, repo, clock, gw, changes[what]))
    done = repo.run(first.id)
    assert done is not None and done.status == "sent", "the record of the post that went out is kept"
    assert len(gw.sent) == 1
    mine = repo.active_runs(first.channel_id)
    if what == "switch_off":
        assert mine == []
    else:
        # exactly one next publication, and not in the same weekly cycle as the one just sent
        assert len(mine) == 1
        assert dt_parse(mine[0].planned_at).date() > dt_parse(done.sent_at).date() + timedelta(days=2)
    assert sorted(r.channel_id for r in repo.active_runs()) == sorted(
        c for c in ids if not (what == "switch_off" and c == first.channel_id))


def test_publish_now_and_missed_leave_a_post_on_its_way_alone(engine, repo, content, clock, gw):
    setup(engine, repo, content, 2)

    async def go():
        slow = SlowGateway(gw, clock)
        engine.gw = slow
        first = _due(engine, repo, clock)
        task = asyncio.ensure_future(engine.tick())
        await slow.started.wait()
        assert engine.send_now(first.id) is False
        clock.t += timedelta(hours=1)
        engine.handle_missed()  # e.g. posting switched off and on while the post uploads
        assert repo.run(first.id).status == "planned"
        slow.go.set()
        await task
        return first

    first = asyncio.run(go())
    assert repo.run(first.id).status == "sent"


def test_tick_drops_a_publication_of_a_chat_switched_off(engine, repo, content, clock, gw):
    ids = setup(engine, repo, content, 2)
    first = _due(engine, repo, clock)
    repo.update_channel(first.channel_id, enabled=0)  # e.g. a change that raced with the planner
    sent = asyncio.run(engine.tick())
    assert repo.run(first.id) is None and not any(s.peer_id == repo.channel(first.channel_id).tg_peer_id
                                                  for s in gw.sent)
    assert sent is None or sent != first.id
    assert len(ids) == 2
