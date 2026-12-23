"""Статистика: totals, per day / per chat, problems, the previous period, the axis."""
from datetime import datetime, timedelta

from rassylka.stats import compute, nice_axis
from tests.conftest import add_channels

NOW = datetime(2026, 12, 12, 18, 0)


def _run(repo, cid, when, status, views=None, error=None):
    rid = repo.add_run(cid, when)
    repo.update_run(rid, status=status, sent_at=when.isoformat() if status == "sent" else None, views=views,
                    error=error)
    return rid


def test_totals_days_chats_and_problems(repo):
    a, b = add_channels(repo, 2)
    _run(repo, a, NOW - timedelta(days=1, hours=2), "sent", views=100)
    _run(repo, a, NOW - timedelta(days=1, hours=1), "sent", views=50)
    _run(repo, b, NOW - timedelta(days=1), "error", error="write_forbidden")
    _run(repo, b, NOW - timedelta(days=3), "sent")
    _run(repo, b, NOW - timedelta(days=40), "sent")  # outside 30 days → previous period? no: 30..60 days back
    _run(repo, a, NOW + timedelta(days=2), "planned")  # not finished: not counted
    s = compute(repo, NOW, "30")
    t = s["totals"]
    assert (t["sent"], t["errors"], t["views"], t["rate"]) == (3, 1, 150, 75)
    assert len(s["byDay"]) == 30 and not s["weekly"]
    y = next(d for d in s["byDay"] if d["date"] == "2026-12-11")
    assert (y["sent"], y["errors"], y["views"]) == (2, 1, 150)
    assert [c["id"] for c in s["byChat"]] == [a, b]
    ca = s["byChat"][0]
    assert ca["rate"] == 100 and ca["avgViews"] == 75
    assert [p["id"] for p in s["problems"]] == [b] and s["problems"][0]["lastError"] == "write_forbidden"
    assert s["prev"]["sent"] == 1  # the one 40 days ago
    assert s["hours"][16] == 1 and s["hours"][17] == 1
    # the same posts by weekday and hour: Friday the 11th twice, Wednesday the 9th once
    assert s["week"][4][16] == 1 and s["week"][4][17] == 1 and s["week"][2][18] == 1 and s["weekMax"] == 1
    assert sum(map(sum, s["week"])) == 3 and s["viewsAxis"][0] >= 150


def test_one_chat_and_empty(repo):
    a, b = add_channels(repo, 2)
    _run(repo, a, NOW - timedelta(days=1), "sent")
    s = compute(repo, NOW, "7", channel_id=b)
    assert s["totals"]["sent"] == 0 and s["totals"]["rate"] is None and s["byChat"] == [] and len(s["byDay"]) == 7


def test_all_time_goes_weekly_when_long(repo):
    (a,) = add_channels(repo, 1)
    _run(repo, a, NOW - timedelta(days=200), "sent")
    _run(repo, a, NOW - timedelta(days=1), "sent")
    s = compute(repo, NOW, "all")
    assert s["weekly"] and s["totals"]["sent"] == 2 and s["prev"] is None
    assert sum(d["sent"] for d in s["byDay"]) == 2
    assert all(datetime.fromisoformat(d["date"]).weekday() == 0 for d in s["byDay"])


def test_axis_is_round():
    assert nice_axis(0) == (4, 1) and nice_axis(3) == (4, 1) and nice_axis(7) == (8, 2)
    assert nice_axis(30) == (30, 10) and nice_axis(41) == (60, 20) and nice_axis(9) == (10, 5)
    for v in range(0, 500):
        top, st = nice_axis(v)
        assert top >= v and top % st == 0 and top // st <= 4


def test_skipped_only_chat_is_not_a_row(repo):
    a, b = add_channels(repo, 2)
    _run(repo, a, NOW - timedelta(days=1), "sent")
    _run(repo, b, NOW - timedelta(days=2), "skipped")
    s = compute(repo, NOW, "30")
    assert [c["id"] for c in s["byChat"]] == [a] and s["totals"]["skipped"] == 1
