"""Статистика: what went out over a period, per day and per chat, and which chats fail. No Qt here.

A publication counts on the day it went out (sent_at), or on its planned day when it failed or was skipped.
Tests to «Избранное» are not in the journal, so they are not counted either."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from .db import Repo, dt_parse, dt_str

PERIODS = {"7": 7, "30": 30, "90": 90, "all": None}
WEEKLY_FROM = 92  # longer spans are drawn per week, so the columns stay readable


def _when(r) -> datetime:
    return dt_parse(r.sent_at or r.original_planned_at or r.planned_at)


def compute(repo: Repo, now: datetime, period: str = "30", channel_id: int | None = None) -> dict:
    days = PERIODS.get(period, 30)
    q = "SELECT * FROM run WHERE status IN ('sent','error','skipped')"
    args: list = []
    if channel_id:
        q += " AND channel_id=?"
        args.append(channel_id)
    runs = repo.q(q, *args)
    today = now.date()
    if days is None:  # all time: from the first finished publication
        first = min((_when(r).date() for r in runs), default=today)
        days = max(1, (today - first).days + 1)
    start = today - timedelta(days=days - 1)
    prev_start = start - timedelta(days=days)
    cur = [r for r in runs if start <= _when(r).date() <= today]
    prev = [r for r in runs if prev_start <= _when(r).date() < start]

    def totals(rs):
        sent = sum(1 for r in rs if r.status == "sent")
        err = sum(1 for r in rs if r.status == "error")
        views = sum(r.views or 0 for r in rs if r.status == "sent")
        return {"sent": sent, "errors": err, "skipped": sum(1 for r in rs if r.status == "skipped"),
                "views": views, "rate": round(100 * sent / (sent + err)) if sent + err else None}

    t, p = totals(cur), totals(prev)
    # columns: one per day, or per week (Monday first) for long spans
    weekly = days > WEEKLY_FROM
    buckets: dict[date, dict] = {}
    d = start - timedelta(days=start.weekday()) if weekly else start
    while d <= today:
        buckets[d] = {"date": d.isoformat(), "sent": 0, "errors": 0, "views": 0}
        d += timedelta(days=7 if weekly else 1)
    for r in cur:
        day = _when(r).date()
        key = day - timedelta(days=day.weekday()) if weekly else day
        b = buckets.get(key)
        if b is None:
            continue
        if r.status == "sent":
            b["sent"] += 1
            b["views"] += r.views or 0
        elif r.status == "error":
            b["errors"] += 1

    chans = {c.id: c for c in repo.channels()}
    per: dict[int, dict] = defaultdict(lambda: {"sent": 0, "errors": 0, "views": 0, "viewed": 0})
    last_err: dict[int, tuple] = {}
    for r in cur:
        if r.status not in ("sent", "error"):
            continue  # a chat with only skipped posts has nothing to draw
        c = per[r.channel_id]
        if r.status == "sent":
            c["sent"] += 1
            if r.views is not None:
                c["views"] += r.views
                c["viewed"] += 1
        elif r.status == "error":
            c["errors"] += 1
            w = _when(r)
            if r.channel_id not in last_err or w > last_err[r.channel_id][0]:
                last_err[r.channel_id] = (w, r.error, r.error_arg, r.note)
    rows = []
    for cid, c in per.items():
        ch = chans.get(cid)
        if ch is None:
            continue
        n = c["sent"] + c["errors"]
        rows.append({"id": cid, "title": ch.title, "kind": ch.kind, "enabled": bool(ch.enabled), "sent": c["sent"],
                     "errors": c["errors"], "rate": round(100 * c["sent"] / n) if n else None,
                     "views": c["views"], "avgViews": round(c["views"] / c["viewed"]) if c["viewed"] else None})
    by_chat = sorted(rows, key=lambda x: (-x["sent"], -x["errors"], x["title"]))
    problems = sorted((dict(x, lastError=last_err[x["id"]][1], lastErrorArg=last_err[x["id"]][2],
                            lastNote=last_err[x["id"]][3], lastAt=dt_str(last_err[x["id"]][0]))
                       for x in rows if x["errors"]), key=lambda x: (-x["errors"], x["rate"] or 0))
    # when posts went out: hour of day, for the «best time» hint
    hours = [0] * 24
    week = [[0] * 24 for _ in range(7)]  # Monday first
    for r in cur:
        if r.status == "sent" and r.sent_at:
            t_sent = dt_parse(r.sent_at)
            hours[t_sent.hour] += 1
            week[t_sent.weekday()][t_sent.hour] += 1
    return {"period": period, "days": days, "start": start.isoformat(), "end": today.isoformat(), "weekly": weekly,
            "totals": t, "prev": p if PERIODS.get(period) else None, "byDay": list(buckets.values()),
            "byChat": by_chat, "problems": problems, "hours": hours, "week": week,
            "weekMax": max(map(max, week)), "viewsAxis": list(nice_axis(max(b["views"] for b in buckets.values()))),
            "axis": list(nice_axis(max((b["sent"] + b["errors"] for b in buckets.values()), default=0))),
            "maxChat": max((x["sent"] + x["errors"] for x in rows), default=0)}


def nice_axis(v: int, ticks: int = 4) -> tuple[int, int]:
    """(top, step) of a value axis: whole steps of 1, 2 or 5 × 10ⁿ, at most `ticks` of them, top just covering v."""
    v = max(1, v)
    step = 1
    while True:
        for m in (1, 2, 5):
            if m * step * ticks >= v:
                st = m * step
                return max(st * 2, -(-v // st) * st) if v > ticks else ticks, st if v > ticks else 1
        step *= 10
