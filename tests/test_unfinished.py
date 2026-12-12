"""A post half in the chat (the album went, the text hit FloodWait or a dropped connection): a change of plans
finishes it instead of sending it all again; when it cannot be finished, it stays in the journal as «ушло не
целиком» with a link to the part that went out. Found by the long simulation (tests/sim.py)."""
import asyncio
from datetime import datetime, timedelta

from rassylka import errors
from rassylka.db import ids_parse
from rassylka.schedule import Schedule
from tests.review_helpers import MON, _due, setup


def _half_sent(engine, repo, content, clock, gw, make_file, n=1):
    ids = setup(engine, repo, content, n)
    content.add_file(None, make_file("a.jpg"))
    content.add_file(None, make_file("b.jpg"))
    repo.set_global_caption_mode(False)  # album, then the text as a reply
    r = _due(engine, repo, clock)
    gw.failures[repo.channel(r.channel_id).tg_peer_id] = [None, errors.NetworkError("dropped")]
    asyncio.run(engine.tick())
    r1 = repo.run(r.id)
    assert r1.status == "rescheduled" and r1.partial and [x.kind for x in gw.sent] == ["album"]
    return ids, r1


def test_replan_finishes_the_half_sent_post(engine, repo, content, clock, gw, make_file):
    ids, r = _half_sent(engine, repo, content, clock, gw, make_file)
    engine.set_schedule(None, Schedule(cycle_start=MON, weekdays=[2]))  # the user changes the schedule
    engine.reroll(None)
    assert repo.run(r.id) is not None and len(repo.active_runs(r.channel_id)) == 1
    clock.t += timedelta(minutes=10)
    repo.set("next_send_allowed", "")
    asyncio.run(engine.tick())
    assert [x.kind for x in gw.sent] == ["album", "text"], "only the rest went, the album was not repeated"
    done = repo.run(r.id)
    assert done.status == "sent" and len(ids_parse(done.tg_message_ids)) == 3


def test_switching_the_chat_off_keeps_the_sent_part_in_the_journal(engine, repo, content, clock, gw, make_file):
    ids, r = _half_sent(engine, repo, content, clock, gw, make_file)
    engine.set_channel_enabled(r.channel_id, False)
    done = repo.run(r.id)
    assert done.status == "error" and done.error == "unfinished" and done.note == "partial"
    assert ids_parse(done.tg_message_ids) == gw.sent[0].ids and done.link
    assert repo.active_runs(r.channel_id) == []


def test_skipped_as_missed_keeps_the_sent_part(engine, repo, content, clock, gw, make_file):
    ids, r = _half_sent(engine, repo, content, clock, gw, make_file)
    repo.set("missed_policy", "skip")
    clock.t += timedelta(hours=5)  # the computer slept through the retry
    engine.handle_missed()
    done = repo.run(r.id)
    assert done.status == "error" and done.error == "unfinished" and ids_parse(done.tg_message_ids) == gw.sent[0].ids


def test_auto_switch_off_closes_the_unfinished_post(engine, repo, content, clock, gw, make_file):
    ids, r = _half_sent(engine, repo, content, clock, gw, make_file)
    engine.auto_disable(r.channel_id, "write_forbidden")
    assert repo.run(r.id).error == "unfinished"


def test_unfinished_has_words_everywhere(engine):
    from rassylka import summary
    from rassylka.strings import LANGS
    assert "unfinished" in summary.WHY
    for lang in LANGS.values():
        assert lang["err_unfinished"] and lang["why_unfinished_short"]


def test_a_part_that_went_out_counts_for_the_pause(engine, repo, content, clock, gw, make_file):
    ids = setup(engine, repo, content, 2)
    content.add_file(None, make_file("a.jpg"))
    repo.set_global_caption_mode(False)
    r = _due(engine, repo, clock)
    repo.set("next_send_allowed", "")
    gw.failures[repo.channel(r.channel_id).tg_peer_id] = [None, errors.SlowMode("x", seconds=30)]
    asyncio.run(engine.tick())  # the album went, the text waits for slow mode
    allowed = repo.get("next_send_allowed")
    assert allowed, "the next chat waits the usual pause after the album"
    from rassylka.db import dt_parse
    assert dt_parse(allowed) - clock.t >= timedelta(minutes=4)
    assert len(ids) == 2


def test_the_rest_of_a_half_sent_post_goes_before_the_next_chat(engine, repo, content, clock, gw, make_file):
    ids, r = _half_sent(engine, repo, content, clock, gw, make_file, n=3)
    clock.t = max(datetime.fromisoformat(x.planned_at) for x in repo.active_runs()) + timedelta(hours=1)
    repo.set("next_send_allowed", "")
    asyncio.run(engine.tick())  # everything is due: the half-sent one is finished first
    assert [x.kind for x in gw.sent] == ["album", "text"] and repo.run(r.id).status == "sent"
