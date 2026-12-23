from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime, time

SCHEMA = """
CREATE TABLE IF NOT EXISTS account(
    id INTEGER PRIMARY KEY, tg_user_id INTEGER, name TEXT, is_premium INTEGER DEFAULT 0, session_path TEXT);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS global_post(
    id INTEGER PRIMARY KEY CHECK (id = 1), text TEXT NOT NULL DEFAULT '', caption_mode INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT);
CREATE TABLE IF NOT EXISTS attachment(
    id INTEGER PRIMARY KEY, owner_type TEXT NOT NULL, owner_id INTEGER NOT NULL, file_path TEXT NOT NULL,
    kind TEXT NOT NULL, sort_order INTEGER NOT NULL DEFAULT 0, name TEXT, size INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS schedule(
    id INTEGER PRIMARY KEY, period_days INTEGER NOT NULL DEFAULT 7, cycle_start TEXT NOT NULL,
    day_mode TEXT NOT NULL DEFAULT 'weekdays', fixed_day_offset INTEGER DEFAULT 0, last_k_days INTEGER DEFAULT 2,
    weekdays TEXT DEFAULT '[4,5]', time_mode TEXT NOT NULL DEFAULT 'random_range', time_fixed TEXT DEFAULT '10:00',
    time_from TEXT DEFAULT '14:00', time_to TEXT DEFAULT '16:00');
CREATE TABLE IF NOT EXISTS channel(
    id INTEGER PRIMARY KEY, tg_peer_id INTEGER NOT NULL UNIQUE, title TEXT NOT NULL, kind TEXT NOT NULL,
    members INTEGER DEFAULT 0, username TEXT, avatar_path TEXT, avatar_updated_at TEXT,
    enabled INTEGER NOT NULL DEFAULT 1, text_override TEXT, caption_mode_override INTEGER,
    has_own_attachments INTEGER NOT NULL DEFAULT 0, delete_previous INTEGER NOT NULL DEFAULT 0,
    schedule_id INTEGER REFERENCES schedule(id), last_status TEXT, last_error TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS run(
    id INTEGER PRIMARY KEY, channel_id INTEGER NOT NULL REFERENCES channel(id) ON DELETE CASCADE,
    planned_at TEXT NOT NULL, sent_at TEXT, status TEXT NOT NULL, tg_message_ids TEXT, error TEXT,
    error_arg INTEGER, note TEXT, original_planned_at TEXT, link TEXT);
CREATE INDEX IF NOT EXISTS run_status ON run(status, planned_at);
CREATE INDEX IF NOT EXISTS run_channel ON run(channel_id, planned_at);
CREATE TABLE IF NOT EXISTS text_variant(
    id INTEGER PRIMARY KEY, owner_type TEXT NOT NULL, owner_id INTEGER NOT NULL, idx INTEGER NOT NULL,
    text TEXT NOT NULL DEFAULT '');
-- pictures of a text variant: own ones (no row) or «as in variant src»
CREATE TABLE IF NOT EXISTS variant_media(
    owner_type TEXT NOT NULL, owner_id INTEGER NOT NULL, idx INTEGER NOT NULL, src INTEGER NOT NULL,
    PRIMARY KEY(owner_type, owner_id, idx));
-- saved announcements (text + files: attachment rows with owner_type 'template') to put into any variant later
CREATE TABLE IF NOT EXISTS template(
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, text TEXT NOT NULL DEFAULT '', created_at TEXT, used_at TEXT,
    uses INTEGER NOT NULL DEFAULT 0);
-- text of a variant taken from another one: src >= 0 — variant of the same owner, src < 0 — general variant -src-1
CREATE TABLE IF NOT EXISTS variant_text(
    owner_type TEXT NOT NULL, owner_id INTEGER NOT NULL, idx INTEGER NOT NULL, src INTEGER NOT NULL,
    PRIMARY KEY(owner_type, owner_id, idx));
"""

# columns added after the first release: (table, column, declaration)
MIGRATIONS = (
    ("channel", "last_variant", "INTEGER"),          # index of the text variant sent last time
    ("channel", "fail_streak", "INTEGER NOT NULL DEFAULT 0"),  # errors in a row that block posting
    ("channel", "disabled_reason", "TEXT"),          # error code when the app switched the chat off itself
    ("channel", "disabled_at", "TEXT"),
    ("run", "variant", "INTEGER"),
    ("run", "error_detail", "TEXT"),                 # Telegram's own error text (to search on the web)
    ("run", "views", "INTEGER"),
    ("run", "views_at", "TEXT"),
    ("attachment", "variant", "INTEGER NOT NULL DEFAULT 0"),  # which text variant the file belongs to
    # random pictures: 0 — the file always goes; n > 0 — n random ones of the variant's photos and videos go each time
    ("attachment", "pick", "INTEGER NOT NULL DEFAULT 0"),
    ("schedule", "dates", "TEXT"),                   # day_mode «dates»: JSON list of picked days
    ("schedule", "per_day_time", "INTEGER NOT NULL DEFAULT 0"),  # «dates»: every picked day has its own time
    ("schedule", "date_times", "TEXT"),              # JSON {"2026-12-12": "14:30"} for per_day_time
    ("schedule", "nearest", "INTEGER NOT NULL DEFAULT 0"),  # the earliest fitting day instead of a random one
    # a post of several messages that failed in the middle: JSON {"steps": [[ids]…], "text": …, "variant": …}
    ("run", "partial", "TEXT"),
    ("run", "sent_text", "TEXT"),   # the text exactly as it went out (substitutions resolved)
    ("run", "by_hand", "INTEGER"),  # «publish now» was pressed: kept through retries, whose notes replace the note
    # a one-off post added by hand: goes once at its own time, next to what the schedule plans
    ("run", "extra", "INTEGER"),
    ("run", "want_variant", "INTEGER"),  # its text variant (NULL: the next one in turn)
    ("run", "own_text", "TEXT"),         # or a text of its own; its files are attachments with owner_type 'run'
    ("run", "attempt_at", "TEXT"),  # set while the post is being sent: left over = the app died in the middle
)

DEFAULTS = {
    "bot_enabled": "1",
    "mode": "detailed",
    "same_for_all": "1",  # old model (one flag for all chats); kept only to migrate, see migrate_schedule_model
    "sched_per_chat": "",  # "1" once chats choose own/common schedule one by one
    "gap_min": "4",
    "gap_max": "10",
    "language": "ru",
    "active_from": "07:00",
    "active_to": "21:00",
    "active_on": "1",  # times the app picks itself (missed posts, retries) stay inside active hours
    "missed_policy": "nearest",  # asap | skip | nearest
    "missed_min_distance_h": "2",
    "autostart": "0",
    "animations": "full",  # full | simple | off
    "theme": "dark",  # dark | light | system
    "font_size": "normal",  # small | normal | large | xl (text only; the window zoom is separate)
    "density": "normal",  # normal | compact
    "ui_variant": "pult",  # pult | planner | messenger | classic: the layout of the main window
    "zoom": "1.0",  # interface scale (Ctrl+wheel, Ctrl+= / Ctrl+- / Ctrl+0)
    "keep_awake": "1",
    "accent": "#2F6BEB",
    "seen_error_id": "0",
    "next_send_allowed": "",
    "global_schedule_id": "",
    "variant_order": "round",  # round | random
    "auto_disable": "1",
    "daily_limit_on": "0",  # optional cap on publications per day; off unless the user turns it on
    "daily_limit": "30",
    "summary_daily": "1",
    "summary_last": "",
    "summary_time": "00:00",  # the summary covers the 24 hours before this time
    "blackout": "[]",  # [{"from": "2026-12-31", "to": "2027-01-02"}]
    "notices_seen": "0",  # max channel auto-disable notice acknowledged (unix time)
    "session_locked": "0",
    "account_alert": "",  # JSON {code, at, detail, chat}: the last time Telegram refused the account itself
    "account_alert_seen": "",  # «at» of the alert the user has already read
}

ACTIVE = ("planned", "rescheduled")
DONE = ("sent", "error", "skipped")


def dt_str(d: datetime | None) -> str | None:
    return d.replace(microsecond=0).isoformat() if d else None


def dt_parse(s: str | None) -> datetime | None:
    return datetime.fromisoformat(s) if s else None


def t_str(t: time) -> str:
    return f"{t.hour:02d}:{t.minute:02d}"


def t_parse(s: str) -> time:
    h, m = s.split(":")[:2]
    return time(int(h), int(m))


class Row(dict):
    __getattr__ = dict.get


def _row_factory():
    """Rows as dicts; the column names are read once per query, not once per row (most of a redraw with hundreds
    of chats was spent there)."""
    last: list = [None, ()]

    def make(cursor, values):
        d = cursor.description
        if d is not last[0]:
            last[0], last[1] = d, tuple(c[0] for c in d)
        return Row(zip(last[1], values))
    return make


class Repo:
    def __init__(self, path: str = ":memory:"):
        self.path = path
        self.con = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.con.row_factory = _row_factory()
        self.con.execute("PRAGMA foreign_keys=ON")
        if path != ":memory:":
            self.con.execute("PRAGMA journal_mode=WAL")
            # WAL + NORMAL: a power cut may lose the last change or two, but never breaks the file; FULL waited for
            # the disk on every single change (slow with hundreds of chats on an old HDD)
            self.con.execute("PRAGMA synchronous=NORMAL")
        self.con.execute("PRAGMA busy_timeout=5000")  # an antivirus or a backup tool holding the file for a moment
        self.lock = threading.RLock()
        self.con.executescript(SCHEMA)
        self._migrate()
        self.con.execute("INSERT OR IGNORE INTO global_post(id, text, caption_mode) VALUES (1, '', 1)")
        self.migrate_schedule_model()
        if self.get("palette") != "2":  # the plain grey accent was the first default, hardly anybody chose it
            if self.get("accent").upper() == "#5A6B7D":
                self.set("accent", DEFAULTS["accent"])
            self.set("palette", "2")

    def migrate_schedule_model(self):
        """Old data had one «same for all» flag; now each chat has its own schedule or follows the common one.
        With the flag on, every chat followed the common schedule — so their leftover own copies are dropped."""
        if self.get("sched_per_chat") == "1":
            return
        cols = {r["name"] for r in self.con.execute("PRAGMA table_info(channel)").fetchall()}
        if self.get_bool("same_for_all") and "schedule_id" in cols:
            self.ex("UPDATE channel SET schedule_id=NULL")
        self.set("sched_per_chat", "1")

    def _migrate(self):
        for table, col, decl in MIGRATIONS:
            cols = {r["name"] for r in self.con.execute(f"PRAGMA table_info({table})").fetchall()}
            if col not in cols:
                self.con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")

    @contextmanager
    def transaction(self):
        """Several changes that must land together (or not at all, when something fails half-way).
        Nested use joins the outer transaction."""
        with self.lock:
            if self.con.in_transaction:
                yield
                return
            self.con.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                self.con.execute("ROLLBACK")
                raise
            self.con.execute("COMMIT")

    def q(self, sql, *args):
        with self.lock:
            return self.con.execute(sql, args).fetchall()

    def one(self, sql, *args):
        r = self.q(sql, *args)
        return r[0] if r else None

    def ex(self, sql, *args) -> int:
        with self.lock:
            return self.con.execute(sql, args).lastrowid

    # settings
    def get(self, key: str) -> str:
        r = self.one("SELECT value FROM settings WHERE key=?", key)
        return r.value if r else DEFAULTS.get(key, "")

    def set(self, key: str, value) -> None:
        if isinstance(value, bool):
            value = "1" if value else "0"
        self.ex("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                key, str(value))

    def get_bool(self, key):
        return self.get(key) == "1"

    def get_int(self, key):
        try:
            return int(self.get(key))
        except ValueError:
            return int(DEFAULTS[key])

    # account
    def save_account(self, tg_user_id, name, premium, session_path):
        with self.transaction():
            self.ex("DELETE FROM account")
            self.ex("INSERT INTO account(id,tg_user_id,name,is_premium,session_path) VALUES(1,?,?,?,?)",
                    tg_user_id, name, int(premium), session_path)

    def account(self):
        return self.one("SELECT * FROM account WHERE id=1")

    # global post
    def global_post(self):
        return self.one("SELECT * FROM global_post WHERE id=1")

    def set_global_text(self, text: str):
        self.ex("UPDATE global_post SET text=?, updated_at=? WHERE id=1", text, dt_str(datetime.now()))

    def set_global_caption_mode(self, on: bool):
        self.ex("UPDATE global_post SET caption_mode=? WHERE id=1", int(on))

    # attachments
    def attachments(self, owner_type: str, owner_id: int, variant: int | None = 0):
        """Files of one text variant (variant=None → of all variants)."""
        if variant is None:
            return self.q("SELECT * FROM attachment WHERE owner_type=? AND owner_id=? ORDER BY variant, sort_order, id",
                          owner_type, owner_id)
        return self.q("SELECT * FROM attachment WHERE owner_type=? AND owner_id=? AND variant=? ORDER BY sort_order, id",
                      owner_type, owner_id, variant)

    def add_attachment(self, owner_type, owner_id, file_path, kind, name="", size=0, variant=0, pick=0) -> int:
        n = self.one("SELECT COALESCE(MAX(sort_order),-1)+1 AS n FROM attachment WHERE owner_type=? AND owner_id=?"
                     " AND variant=?", owner_type, owner_id, variant).n
        return self.ex("INSERT INTO attachment(owner_type,owner_id,file_path,kind,sort_order,name,size,variant,pick)"
                       " VALUES(?,?,?,?,?,?,?,?,?)", owner_type, owner_id, file_path, kind, n, name, size, variant,
                       pick or 0)

    def set_pick(self, owner_type, owner_id, variant: int, n: int):
        """How many random photos / videos of this variant go each time (0 — all of them)."""
        self.ex("UPDATE attachment SET pick=? WHERE owner_type=? AND owner_id=? AND variant=?"
                " AND kind IN ('photo','video')", max(0, n), owner_type, owner_id, variant)

    def remove_attachment(self, att_id):
        self.ex("DELETE FROM attachment WHERE id=?", att_id)

    def clear_attachments(self, owner_type, owner_id, variant: int | None = None):
        if variant is None:
            with self.transaction():
                self.ex("DELETE FROM attachment WHERE owner_type=? AND owner_id=?", owner_type, owner_id)
                self.ex("DELETE FROM variant_media WHERE owner_type=? AND owner_id=?", owner_type, owner_id)
        else:
            self.ex("DELETE FROM attachment WHERE owner_type=? AND owner_id=? AND variant=?", owner_type, owner_id, variant)

    def reorder_attachments(self, ids: list[int]):
        with self.transaction():
            for i, a in enumerate(ids):
                self.ex("UPDATE attachment SET sort_order=? WHERE id=?", i, a)

    def copy_attachments(self, src_type, src_id, dst_type, dst_id, variant: int | None = None, to_variant=None):
        """Copies the files (all variants, or one variant into to_variant) and, for all variants, their sources."""
        for a in self.attachments(src_type, src_id, variant):
            self.add_attachment(dst_type, dst_id, a.file_path, a.kind, a.name, a.size,
                                a.variant if to_variant is None else to_variant, a.pick)
        if variant is None:
            self.set_media_sources(dst_type, dst_id, self.media_sources(src_type, src_id))

    def _sources(self, table, owner_type, owner_id) -> dict[int, int]:
        return {r.idx: r.src for r in self.q(f"SELECT idx, src FROM {table} WHERE owner_type=? AND owner_id=?",
                                             owner_type, owner_id)}

    def _set_sources(self, table, owner_type, owner_id, src: dict[int, int]):
        with self.transaction():
            self.con.execute(f"DELETE FROM {table} WHERE owner_type=? AND owner_id=?", (owner_type, owner_id))
            for i, k in src.items():
                if k is not None and k != i:
                    self.con.execute(f"INSERT INTO {table}(owner_type,owner_id,idx,src) VALUES(?,?,?,?)",
                                     (owner_type, owner_id, int(i), int(k)))

    def media_sources(self, owner_type, owner_id) -> dict[int, int]:
        """{variant: variant whose pictures it uses}; variants not listed have their own pictures.
        A negative value (chats only) is a general variant: -1 → general variant 0."""
        return self._sources("variant_media", owner_type, owner_id)

    def set_media_sources(self, owner_type, owner_id, src: dict[int, int]):
        self._set_sources("variant_media", owner_type, owner_id, src)

    def text_sources(self, owner_type, owner_id) -> dict[int, int]:
        """{variant: variant whose text it uses}, same coding as media_sources."""
        return self._sources("variant_text", owner_type, owner_id)

    def set_text_sources(self, owner_type, owner_id, src: dict[int, int]):
        self._set_sources("variant_text", owner_type, owner_id, src)

    # templates
    def templates(self):
        return sorted(self.q("SELECT * FROM template ORDER BY id"), key=lambda t: t.name.casefold())

    def template(self, tid):
        return self.one("SELECT * FROM template WHERE id=?", tid)

    def template_by_name(self, name):
        key = name.strip().casefold()  # SQLite's lower() knows only Latin letters
        return next((t for t in self.templates() if t.name.casefold() == key), None)

    def add_template(self, name, text) -> int:
        return self.ex("INSERT INTO template(name, text, created_at) VALUES(?,?,?)", name, text,
                       dt_str(datetime.now().replace(microsecond=0)))

    def update_template(self, tid, **fields):
        cols = ", ".join(f"{k}=?" for k in fields)
        self.ex(f"UPDATE template SET {cols} WHERE id=?", *fields.values(), tid)

    def remove_template(self, tid):
        with self.transaction():
            self.ex("DELETE FROM attachment WHERE owner_type='template' AND owner_id=?", tid)
            self.ex("DELETE FROM template WHERE id=?", tid)

    def file_in_use(self, file_path) -> bool:
        return self.one("SELECT 1 AS x FROM attachment WHERE file_path=?", file_path) is not None

    # extra text variants (variant 0 lives in global_post.text / channel.text_override)
    def extra_variants(self, owner_type, owner_id) -> list[str]:
        return [r.text for r in self.q("SELECT text FROM text_variant WHERE owner_type=? AND owner_id=? ORDER BY idx",
                                       owner_type, owner_id)]

    def set_extra_variants(self, owner_type, owner_id, texts: list[str]):
        with self.transaction():
            self.con.execute("DELETE FROM text_variant WHERE owner_type=? AND owner_id=?", (owner_type, owner_id))
            for i, t in enumerate(texts, start=1):
                self.con.execute("INSERT INTO text_variant(owner_type,owner_id,idx,text) VALUES(?,?,?,?)",
                                 (owner_type, owner_id, i, t))

    # channels
    def channels(self):
        return self.q("SELECT * FROM channel ORDER BY sort_order, id")

    def channel_position(self, cid) -> int:
        """The chat's place in the list (0 = first), without reading the whole list."""
        r = self.one("SELECT COUNT(*) AS n FROM channel a, channel b WHERE b.id=? AND (a.sort_order<b.sort_order"
                     " OR (a.sort_order=b.sort_order AND a.id<b.id))", cid)
        return r.n

    def channel(self, cid):
        return self.one("SELECT * FROM channel WHERE id=?", cid)

    def channel_by_peer(self, peer_id):
        return self.one("SELECT * FROM channel WHERE tg_peer_id=?", peer_id)

    def add_channel(self, peer_id, title, kind, members=0, username=None) -> int:
        ex = self.channel_by_peer(peer_id)
        if ex:
            return ex.id
        n = self.one("SELECT COALESCE(MAX(sort_order),-1)+1 AS n FROM channel").n
        return self.ex("INSERT INTO channel(tg_peer_id,title,kind,members,username,sort_order) VALUES(?,?,?,?,?,?)",
                       peer_id, title, kind, members, username, n)

    def update_channel(self, cid, **fields):
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        self.ex(f"UPDATE channel SET {cols} WHERE id=?", *fields.values(), cid)

    def remove_channel(self, cid):
        ch = self.channel(cid)
        with self.transaction():
            self.clear_attachments("channel", cid)
            self.set_extra_variants("channel", cid, [])
            self.set_text_sources("channel", cid, {})
            self.ex("DELETE FROM attachment WHERE owner_type='run' AND owner_id IN"
                    " (SELECT id FROM run WHERE channel_id=?)", cid)
            self.ex("DELETE FROM run WHERE channel_id=?", cid)
            self.ex("DELETE FROM channel WHERE id=?", cid)
            # its own schedule went with it (the common one is never a chat's schedule_id)
            if ch and ch.schedule_id and str(ch.schedule_id) != self.get("global_schedule_id"):
                self.ex("DELETE FROM schedule WHERE id=?", ch.schedule_id)

    # schedules
    def schedule_row(self, sid):
        return self.one("SELECT * FROM schedule WHERE id=?", sid)

    def save_schedule(self, sid, s) -> int:
        vals = (s.period_days, s.cycle_start.isoformat(), s.day_mode, s.fixed_day_offset, s.last_k_days,
                json.dumps(sorted(s.weekdays)), s.time_mode, t_str(s.time_fixed), t_str(s.time_from), t_str(s.time_to),
                json.dumps(sorted(d.isoformat() for d in s.dates)), int(bool(s.per_day_time)),
                json.dumps({d.isoformat(): t_str(t) for d, t in sorted(s.date_times.items())}), int(bool(s.nearest)))
        if sid and self.schedule_row(sid):
            self.ex("UPDATE schedule SET period_days=?, cycle_start=?, day_mode=?, fixed_day_offset=?, last_k_days=?,"
                    " weekdays=?, time_mode=?, time_fixed=?, time_from=?, time_to=?, dates=?, per_day_time=?,"
                    " date_times=?, nearest=? WHERE id=?", *vals, sid)
            return sid
        return self.ex("INSERT INTO schedule(period_days,cycle_start,day_mode,fixed_day_offset,last_k_days,weekdays,"
                       "time_mode,time_fixed,time_from,time_to,dates,per_day_time,date_times,nearest)"
                       " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", *vals)

    # runs
    def add_run(self, channel_id, planned_at: datetime, status="planned", original=None) -> int:
        return self.ex("INSERT INTO run(channel_id,planned_at,status,original_planned_at) VALUES(?,?,?,?)",
                       channel_id, dt_str(planned_at), status, dt_str(original))

    def update_run(self, rid, **fields):
        for k, v in list(fields.items()):
            if isinstance(v, datetime):
                fields[k] = dt_str(v)
            elif isinstance(v, list):
                fields[k] = json.dumps(v)
        cols = ", ".join(f"{k}=?" for k in fields)
        self.ex(f"UPDATE run SET {cols} WHERE id=?", *fields.values(), rid)

    def run(self, rid):
        return self.one("SELECT * FROM run WHERE id=?", rid)

    def runs(self, channel_id=None, statuses=None, order="planned_at"):
        sql, args = "SELECT * FROM run WHERE 1=1", []
        if channel_id is not None:
            sql += " AND channel_id=?"
            args.append(channel_id)
        if statuses:
            sql += f" AND status IN ({','.join('?' * len(statuses))})"
            args += list(statuses)
        return self.q(sql + f" ORDER BY {order}", *args)

    def active_runs(self, channel_id=None):
        return self.runs(channel_id, ACTIVE)

    def regular_runs(self, channel_id=None):
        """What the schedule has planned, without the one-off posts added by hand."""
        return [r for r in self.active_runs(channel_id) if not r.extra]

    def last_sent(self, channel_id):
        return self.one("SELECT * FROM run WHERE channel_id=? AND status='sent' AND tg_message_ids IS NOT NULL"
                        " ORDER BY sent_at DESC LIMIT 1", channel_id)

    def last_done(self, channel_id):
        """The last finished publication of the schedule (a one-off post does not count for any cycle)."""
        return self.one("SELECT * FROM run WHERE channel_id=? AND status IN ('sent','error','skipped')"
                        " AND COALESCE(extra,0)=0"
                        " ORDER BY COALESCE(original_planned_at, planned_at) DESC LIMIT 1", channel_id)

    def delete_active_runs(self, channel_id):
        """Planned publications of the chat go (to be planned anew). Two kinds stay: one being sent right now, and
        one already half in the chat (the album went, the text did not): deleting those would lose the record of
        what is in the chat, and the chat would get the whole post again. Engine.close_unfinished settles them.
        One-off posts stay too: the user set them, not the schedule."""
        self.ex("DELETE FROM run WHERE channel_id=? AND status IN ('planned','rescheduled') AND attempt_at IS NULL"
                " AND partial IS NULL AND COALESCE(extra,0)=0", channel_id)

    def unseen_errors(self) -> int:
        return self.one("SELECT COUNT(*) AS n FROM run WHERE status='error' AND id>?",
                        self.get_int("seen_error_id")).n

    def mark_errors_seen(self):
        r = self.one("SELECT COALESCE(MAX(id),0) AS m FROM run WHERE status='error'")
        self.set("seen_error_id", r.m)


def ids_parse(s):
    return json.loads(s) if s else []


def schedule_from_row(r):
    from .schedule import Schedule
    return Schedule(period_days=r.period_days, cycle_start=date.fromisoformat(r.cycle_start), day_mode=r.day_mode,
                    fixed_day_offset=r.fixed_day_offset or 0, last_k_days=r.last_k_days or 1,
                    weekdays=json.loads(r.weekdays or "[]"), time_mode=r.time_mode,
                    time_fixed=t_parse(r.time_fixed), time_from=t_parse(r.time_from), time_to=t_parse(r.time_to),
                    dates=frozenset(date.fromisoformat(x) for x in json.loads(r.dates or "[]")),
                    per_day_time=bool(r.per_day_time),
                    date_times={date.fromisoformat(k): t_parse(v) for k, v in json.loads(r.date_times or "{}").items()},
                    nearest=bool(r.nearest))
