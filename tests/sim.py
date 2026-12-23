"""A simulated life of the app on the fake Telegram: hundreds of chats, days of schedule on a fake clock,
connection drops, FloodWait, slow mode, chats that forbid posting, the app killed in the middle of a send,
the computer asleep, the user changing things while a post uploads. Used by tests/test_stress.py and
tools/stress.py (bigger runs with a report).

The clock jumps from one event to the next (a due publication, the end of a pause), and the engine is told a tick
happened 30 seconds ago, as if it had been ticking all the time; a real sleep is simulated on purpose.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import time as _time
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from rassylka import errors
from rassylka.content import Content
from rassylka.db import Repo, dt_parse, ids_parse
from rassylka.engine import TICK_SECONDS, Engine
from rassylka.gateway.fake import FakeGateway
from rassylka.schedule import Schedule


class Clock:
    def __init__(self, t: datetime):
        self.t = t

    def __call__(self):
        return self.t


@dataclass
class Params:
    chats: int = 60
    days: int = 10
    seed: int = 1
    start: datetime = datetime(2026, 12, 7, 6, 0)  # a Monday morning
    own_share: float = 0.5          # chats with their own schedule (the rest follow the common one)
    gap: tuple = (4, 10)
    outage: float = 0.03            # chance that a send starts a connection outage
    outage_min: tuple = (2, 90)     # its length, minutes
    flood: float = 0.03             # FloodWait on a send
    flood_s: tuple = (5, 900)
    slow_share: float = 0.05        # chats with slow mode (refuse a send now and then)
    forbidden_share: float = 0.03   # chats where writing is closed (switched off after 2 refusals)
    upload_s: tuple = (1, 240)      # a send takes this long (videos upload for minutes)
    crash: float = 0.01             # the app is killed in the middle of a send
    downtime_min: tuple = (1, 240)  # and started again after this long
    sleep: float = 0.002            # chance per step that the computer sleeps
    sleep_h: tuple = (1, 14)
    ui: float = 0.05                # the user changes something while a post uploads
    two_steps_share: float = 0.4    # chats whose post is an album plus a separate text (can fail half-way)
    daily_limit: int = 0
    missed_policy: str = "nearest"
    blackout: bool = True


@dataclass
class SendRec:
    t: datetime
    peer: object
    ids: list
    crashed: bool = False  # Telegram got it, then the app died before it could note it


@dataclass
class Report:
    sends: int = 0
    steps: int = 0
    restarts: int = 0
    sleeps: int = 0
    outages: int = 0
    floods: int = 0
    slow: int = 0
    ui_actions: Counter = field(default_factory=Counter)
    statuses: Counter = field(default_factory=Counter)
    errors_by_code: Counter = field(default_factory=Counter)
    violations: list = field(default_factory=list)
    log_errors: list = field(default_factory=list)
    plan_seconds: float = 0.0
    wall_seconds: float = 0.0
    max_step_ms: float = 0.0
    auto_disabled: int = 0

    def text(self) -> str:
        lines = [f"steps {self.steps}, messages sent {self.sends}, restarts {self.restarts}, sleeps {self.sleeps}, "
                 f"outages {self.outages}, FloodWait {self.floods}, slow mode {self.slow}",
                 f"UI changes during sends: {dict(self.ui_actions)}",
                 f"publications: {dict(self.statuses)}; errors: {dict(self.errors_by_code)}; "
                 f"switched off automatically: {self.auto_disabled}",
                 f"first planning {self.plan_seconds:.2f} s, slowest step {self.max_step_ms:.0f} ms, "
                 f"wall time {self.wall_seconds:.1f} s",
                 f"log errors: {len(self.log_errors)}; invariant violations: {len(self.violations)}"]
        lines += [f"  ! {v}" for v in self.violations[:30]]
        lines += [f"  log: {e}" for e in self.log_errors[:10]]
        return "\n".join(lines)


class Crash(BaseException):
    """The process is killed: nothing after this point runs (not even «finally» that would clean up)."""


class ChaosGateway(FakeGateway):
    def __init__(self, sim: "Simulation"):
        super().__init__(authorized=True, login_delay=0)
        self.sim = sim
        self.log: list[SendRec] = []
        self.outage_until: datetime | None = None

    async def _send(self, peer, n_ids, kind, payload):
        sim, p, rng = self.sim, self.sim.p, self.sim.rng
        await asyncio.sleep(0)
        if peer == "me":  # summary / test message: no chaos
            ids = [next(self._ids) for _ in range(n_ids)]
            self.log.append(SendRec(sim.clock.t, peer, ids))
            return ids
        if self.outage_until and sim.clock.t < self.outage_until:
            sim.clock.t += timedelta(seconds=rng.randint(5, 30))  # Telethon tries to connect for a while
            raise errors.NetworkError("offline")
        if rng.random() < p.outage:
            sim.report.outages += 1
            self.outage_until = sim.clock.t + timedelta(minutes=rng.randint(*p.outage_min))
            raise errors.NetworkError("connection dropped")
        if rng.random() < p.flood:
            sim.report.floods += 1
            raise errors.FloodWait("FLOOD_WAIT", seconds=rng.randint(*p.flood_s))
        if peer in sim.slow_peers and rng.random() < 0.3:
            sim.report.slow += 1
            raise errors.SlowMode("SLOWMODE_WAIT", seconds=rng.randint(30, 600))
        if peer in sim.forbidden_peers:
            raise errors.WriteForbidden("CHAT_WRITE_FORBIDDEN")
        crash = rng.random() < p.crash
        if crash and rng.random() < 0.5:
            raise Crash()  # killed before the request reached Telegram
        sim.clock.t += timedelta(seconds=rng.randint(*p.upload_s))
        if rng.random() < p.ui:
            sim.ui_action()  # the user clicks something while the post uploads
            await asyncio.sleep(0)
        ids = [next(self._ids) for _ in range(n_ids)]
        self.log.append(SendRec(sim.clock.t, peer, ids, crashed=crash))
        sim.report.sends += 1
        if crash:
            raise Crash()  # killed after Telegram took it, before the app noted it
        return ids

    async def send_album(self, peer_id, files, caption):
        return await self._send(peer_id, len(files), "album", caption)

    async def send_text(self, peer_id, text, reply_to=None):
        return (await self._send(peer_id, 1, "text", text))[0]


class _LogCatcher(logging.Handler):
    def __init__(self, out: list):
        super().__init__(logging.ERROR)
        self.out = out

    def emit(self, record):
        self.out.append(f"{record.name}: {record.getMessage()}")


class Simulation:
    def __init__(self, p: Params, folder: str):
        self.p = p
        self.rng = random.Random(p.seed)
        self.folder = folder
        self.clock = Clock(p.start)
        self.report = Report()
        self.db_path = os.path.join(folder, "rassylka.db")
        self.gw = ChaosGateway(self)
        self._open()
        self.files = self._make_files()
        self._seed()

    # ---- the app (opened again after every «crash»)
    def _open(self):
        self.repo = Repo(self.db_path)
        self.content = Content(self.repo, os.path.join(self.folder, "files"))
        self.engine = Engine(self.repo, self.content, self.gw, now=self.clock, rng=random.Random(self.rng.random()))

    def _make_files(self):
        out = []
        for i in range(3):
            path = os.path.join(self.folder, f"src_{i}.jpg")
            with open(path, "wb") as f:
                f.write(b"\xff\xd8" + os.urandom(64))
            out.append(path)
        return out

    def _seed(self):
        p, rng, repo, content, engine = self.p, self.rng, self.repo, self.content, self.engine
        repo.set("gap_min", p.gap[0])
        repo.set("gap_max", p.gap[1])
        repo.set("missed_policy", p.missed_policy)
        if p.daily_limit:
            repo.set("daily_limit_on", True)
            repo.set("daily_limit", p.daily_limit)
        content.set_global_text("Продаю **кафе** у моря. {Звоните|Пишите} в личку!")
        content.add_variant(None, 0)
        content.set_variant(None, 1, "Кафе у моря продаётся. Подробности в личке.")
        content.add_file(None, self.files[0])
        content.add_file(None, self.files[1])
        mon = p.start.date() - timedelta(days=p.start.weekday())
        engine.set_schedule(None, Schedule(cycle_start=mon, weekdays=[1, 3, 5], period_days=7,
                                           time_from=time(10), time_to=time(19)))
        if p.blackout:
            d = p.start.date() + timedelta(days=rng.randint(3, max(3, p.days - 2)))
            engine.set_blackout([{"from": d.isoformat(), "to": d.isoformat()}])
        peers = []
        for i in range(p.chats):
            peer = -1003000000000 - i
            cid = repo.add_channel(peer, f"Чат {i} {'🏠' if i % 7 == 0 else ''}".strip(),
                                   "channel" if i % 5 == 0 else "group", rng.randint(50, 50000))
            peers.append(peer)
            if rng.random() < p.own_share:
                kind = rng.choice(["weekdays", "last_k", "fixed", "daily", "dates"])
                if kind == "weekdays":
                    s = Schedule(cycle_start=mon, weekdays=rng.sample(range(7), rng.randint(1, 3)),
                                 time_from=time(rng.randint(8, 14)), time_to=time(rng.randint(15, 21)))
                elif kind == "last_k":
                    s = Schedule(cycle_start=mon, period_days=rng.choice([3, 5, 7, 10]), day_mode="random_last_k",
                                 last_k_days=rng.randint(1, 3), time_from=time(9), time_to=time(20))
                elif kind == "fixed":
                    s = Schedule(cycle_start=mon, period_days=rng.choice([2, 4, 7]), day_mode="fixed",
                                 fixed_day_offset=0, time_mode="fixed",
                                 time_fixed=time(rng.randint(8, 20), rng.choice([0, 15, 30, 45])))
                elif kind == "daily":
                    s = Schedule(cycle_start=mon, period_days=1, day_mode="random_last_k", last_k_days=1,
                                 time_from=time(12), time_to=time(13))
                else:
                    days = {p.start.date() + timedelta(days=k) for k in rng.sample(range(p.days), min(4, p.days))}
                    s = Schedule(cycle_start=min(days), day_mode="dates", dates=frozenset(days),
                                 time_from=time(10), time_to=time(18))
                engine.give_own_schedules([cid])
                engine.repo.save_schedule(repo.channel(cid).schedule_id, s)
            if rng.random() < p.two_steps_share:
                repo.update_channel(cid, caption_mode_override=0)  # album, then the text as a reply
            if rng.random() < 0.2:
                repo.update_channel(cid, delete_previous=1)
        self.slow_peers = set(rng.sample(peers, int(len(peers) * p.slow_share)))
        self.forbidden_peers = set(rng.sample(peers, int(len(peers) * p.forbidden_share)))
        t0 = _time.perf_counter()
        engine.ensure_planned()
        self.report.plan_seconds = _time.perf_counter() - t0

    # ---- what the user does while a post uploads
    def ui_action(self):
        rng, e, repo = self.rng, self.engine, self.repo
        chans = repo.channels()
        if not chans:
            return
        ch = rng.choice(chans)
        what = rng.choice(["replan", "gap", "toggle_chat", "reroll", "send_now", "schedule", "variant_order",
                           "own_schedule", "add_post", "add_post", "change_post"])
        self.report.ui_actions[what] += 1
        if what == "replan":
            e.replan()
        elif what == "gap":
            lo = rng.randint(1, 8)
            repo.set("gap_min", lo)
            repo.set("gap_max", lo + rng.randint(0, 8))
            e.replan()
        elif what == "toggle_chat":
            e.set_channel_enabled(ch.id, not ch.enabled)
        elif what == "reroll":
            e.reroll(ch.id if rng.random() < 0.5 else None)
        elif what == "send_now":
            runs = repo.active_runs(ch.id)
            if runs:
                e.send_now(runs[0].id)
        elif what == "schedule":
            _, s = e.global_schedule()
            s = s.copy()
            s.weekdays = rng.sample(range(7), rng.randint(1, 4))
            s.day_mode = "weekdays"
            e.set_schedule(None, s)
        elif what == "variant_order":
            repo.set("variant_order", rng.choice(["round", "random"]))
        elif what == "add_post":
            texts = [None, None, "Разовый пост {раз|два}"]
            text = rng.choice(texts)
            rid, _ = e.add_post(ch.id, self.clock.t + timedelta(minutes=rng.randint(1, 60 * 72)),
                                rng.choice([None, 0, 1]) if text is None else None, text)
            if rid and text and rng.random() < 0.5:
                self.content.set_run_files(rid, [self.files[2]])
        elif what == "change_post":
            extra = [r for r in repo.active_runs() if r.extra]
            if extra:
                e.edit_post(rng.choice(extra).id, self.clock.t + timedelta(minutes=rng.randint(1, 60 * 24)), None, "Другой текст")
        elif what == "own_schedule":
            e.set_own_schedule(ch.id, not e.has_own_schedule(ch))

    # ---- the loop
    def _restart(self):
        """The app was killed: open everything again from the file, as a new process would."""
        self.report.restarts += 1
        self.repo.con.close()
        self.clock.t += timedelta(minutes=self.rng.randint(*self.p.downtime_min))
        self._open()
        e = self.engine
        e.handle_interrupted()
        if e.enabled:
            e.handle_missed()
        e.ensure_planned()
        e._last_tick = None

    def _next_event(self) -> datetime:
        runs = self.repo.active_runs()
        nxt = self.clock.t + timedelta(hours=6)
        if runs:
            nxt = min(nxt, min(dt_parse(r.planned_at) for r in runs))
        allowed = dt_parse(self.repo.get("next_send_allowed") or None)
        if allowed and allowed > nxt:
            nxt = allowed
        if self.gw.outage_until and self.clock.t < self.gw.outage_until < nxt:
            pass
        return max(nxt, self.clock.t + timedelta(seconds=TICK_SECONDS))

    async def run(self) -> Report:
        catcher = _LogCatcher(self.report.log_errors)
        root = logging.getLogger("rassylka")
        root.addHandler(catcher)
        t_wall = _time.perf_counter()
        end = self.p.start + timedelta(days=self.p.days)
        try:
            while self.clock.t < end:
                if self.rng.random() < self.p.sleep:
                    self.report.sleeps += 1
                    self.clock.t += timedelta(hours=self.rng.uniform(*self.p.sleep_h))
                else:
                    self.engine._last_tick = self.clock.t - timedelta(seconds=TICK_SECONDS)
                t0 = _time.perf_counter()
                try:
                    sent = await self.engine.step()
                except Crash:
                    self._restart()
                    continue
                self.report.max_step_ms = max(self.report.max_step_ms, (_time.perf_counter() - t0) * 1000)
                self.report.steps += 1
                self._check_live()
                if not sent:
                    if not self.engine.enabled and self.rng.random() < 0.5:
                        self.engine.set_bot_enabled(True)  # e.g. switched back on after a spam stop
                    self.clock.t = self._next_event()
        finally:
            root.removeHandler(catcher)
        self.report.wall_seconds = _time.perf_counter() - t_wall
        self._check_final()
        return self.report

    # ---- what must always hold
    def _check_live(self):
        twins = self.repo.q("SELECT channel_id, COUNT(*) AS n FROM run WHERE status IN ('planned','rescheduled')"
                            " AND COALESCE(extra,0)=0"
                            " GROUP BY channel_id HAVING COUNT(*) > 1")
        for t in twins:
            self.report.violations.append(f"{self.clock.t}: chat {t.channel_id} has {t.n} planned publications")

    def _check_final(self):
        rep, repo = self.report, self.repo
        runs = repo.q("SELECT * FROM run")
        rep.statuses = Counter(r.status for r in runs)
        rep.errors_by_code = Counter(r.error for r in runs if r.status == "error")
        rep.auto_disabled = sum(1 for c in repo.channels() if c.disabled_reason)
        noted = Counter()
        for r in runs:
            ids = ids_parse(r.tg_message_ids)
            if not ids and r.status in ("planned", "rescheduled") and r.partial:  # half sent, the rest still to go
                ids = [i for step in (json.loads(r.partial).get("steps") or []) for i in step]
            for i in ids:
                noted[i] += 1
        for rec in self.gw.log:
            if rec.peer == "me":
                continue
            for i in rec.ids:
                if noted[i] == 0 and not rec.crashed:
                    rep.violations.append(f"message {i} in {rec.peer} at {rec.t} went out but no publication "
                                          "records it (a lost record or a duplicate)")
                if noted[i] > 1:
                    rep.violations.append(f"message {i} is recorded by {noted[i]} publications")
        # every message went out once: no step of a post repeated after a failure half-way
        by_peer = {}
        for rec in self.gw.log:
            by_peer.setdefault(rec.peer, []).append(rec)
        chans = {c.tg_peer_id: c for c in repo.channels()}
        # one chat: two complete posts at least 6 hours apart (one cycle, one post)
        for peer, ch in chans.items():
            sent = sorted(dt_parse(r.sent_at) for r in runs if r.channel_id == ch.id and r.status == "sent"
                          and r.note != "send_now" and not r.extra)
            for a, b in zip(sent, sent[1:]):
                if b - a < timedelta(hours=6):
                    rep.violations.append(f"chat {ch.title}: two posts {a} and {b}")
        # the pause between chats: a post starts at least gap_min after the previous one ended
        starts = sorted((dt_parse(r.sent_at), r) for r in runs if r.status == "sent")
        lo = 1  # the user may change the pause during the run: the smallest allowed value
        for (ta, a), (tb, b) in zip(starts, starts[1:]):
            if a.channel_id != b.channel_id and tb - ta < timedelta(minutes=lo) - timedelta(seconds=1):
                rep.violations.append(f"posts in two chats {(tb - ta).total_seconds():.0f} s apart at {tb}")
        # blocked days: nothing the app planned itself goes out on them
        blocked = self.engine.blackout_dates()
        for r in runs:
            if r.status == "sent" and dt_parse(r.sent_at).date() in blocked and r.note not in ("send_now",) \
                    and not r.original_planned_at \
                    and not (r.extra and dt_parse(r.planned_at).date() in blocked) \
                    and dt_parse(r.sent_at) - dt_parse(r.sent_at).replace(hour=0, minute=0, second=0) > timedelta(minutes=15):
                # (the first minutes of the day are a post whose upload started before midnight)
                rep.violations.append(f"publication {r.id} went out on a blocked day {r.sent_at}")
        # every chat that can post has its next publication planned
        for c in repo.channels():
            if c.enabled and not repo.regular_runs(c.id) and self.engine.enabled:
                s = self.engine.schedule_for(c)
                if s.day_mode != "dates" or any(d >= self.clock.t.date() for d in s.dates):
                    rep.violations.append(f"chat {c.title} is on but has nothing planned")


def simulate(p: Params, folder: str) -> Report:
    return asyncio.run(Simulation(p, folder).run())


def _today() -> date:
    return date.today()
