"""The daily summary with hundreds of chats: split into messages Telegram accepts; no internet — later."""
import asyncio
from datetime import datetime, timedelta

from rassylka import errors, summary
from tests.conftest import add_channels


def test_summary_is_split_into_messages_telegram_accepts(engine, repo, content, clock, gw):
    ids = [repo.add_channel(-200000 - i, f"Очень длинное название чата про объявления 🏠 №{i}", "group", 10)
           for i in range(300)]
    day = datetime(2026, 12, 7, 10)
    for i, cid in enumerate(ids):
        rid = repo.add_run(cid, day + timedelta(minutes=i))
        repo.update_run(rid, status="sent", sent_at=day + timedelta(minutes=i, seconds=5))
    clock.t = datetime(2026, 12, 8, 0, 1)
    assert asyncio.run(engine.maybe_send_summary()) is True
    msgs = [s.text for s in gw.sent if s.peer_id == "me"]
    assert len(msgs) > 1
    from rassylka.textfmt import utf16_len
    assert all(utf16_len(m) <= 4096 for m in msgs)
    joined = "\n".join(msgs)
    assert all(f"№{i}" in joined for i in range(300))


def test_summary_split_keeps_short_text_whole():
    assert summary.split("a\n\nb") == ["a\n\nb"]
    parts = summary.split("x" * 9000)
    assert [len(p) for p in parts] == [4000, 4000, 1000]


def test_summary_without_internet_is_tried_again_later(engine, repo, content, clock, gw):
    (cid,) = add_channels(repo, 1)
    rid = repo.add_run(cid, datetime(2026, 12, 7, 10))
    repo.update_run(rid, status="sent", sent_at=datetime(2026, 12, 7, 10, 1))
    clock.t = datetime(2026, 12, 8, 0, 1)
    gw.failures["me"] = [errors.NetworkError("offline")]
    assert asyncio.run(engine.maybe_send_summary()) is False
    assert asyncio.run(engine.maybe_send_summary()) is False  # not hammering every 30 seconds
    clock.t += timedelta(minutes=6)
    assert asyncio.run(engine.maybe_send_summary()) is True
    assert sum(1 for s in gw.sent if s.peer_id == "me") == 1
