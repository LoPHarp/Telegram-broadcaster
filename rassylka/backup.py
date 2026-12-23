"""One-file backup «*.rassylka» (a zip): chats, texts with variants, attachments, schedules, settings, templates.

The Telegram login (session) and the posting history are never put into the file.
"""
from __future__ import annotations

import json
import os
import shutil
import uuid
import zipfile
from datetime import datetime

from .db import Repo

FORMAT = 1
# machine-specific or runtime values that must not travel to another computer
SKIP_SETTINGS = {"seen_error_id", "next_send_allowed", "global_schedule_id", "summary_last", "notices_seen",
                 "session_locked", "autostart", "zoom", "account_alert", "account_alert_seen"}
# already compressed: stored as they are (deflating a video only costs time, the size stays the same)
STORED_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi", ".zip",
              ".rar", ".7z", ".pdf", ".docx", ".xlsx", ".pptx", ".mp3", ".ogg", ".heic"}
SCHEDULE_COLS = ("period_days", "cycle_start", "day_mode", "fixed_day_offset", "last_k_days", "weekdays",
                 "time_mode", "time_fixed", "time_from", "time_to", "dates", "per_day_time", "date_times", "nearest")


class BadBackup(Exception):
    pass


def _schedule(repo: Repo, sid):
    row = repo.schedule_row(sid) if sid else None
    return {k: row[k] for k in SCHEDULE_COLS} if row else None


def _save_schedule(repo: Repo, sid, data) -> int:
    cols = ", ".join(SCHEDULE_COLS)
    vals = [data.get(k) for k in SCHEDULE_COLS]
    if sid and repo.schedule_row(sid):
        repo.ex(f"UPDATE schedule SET {', '.join(f'{k}=?' for k in SCHEDULE_COLS)} WHERE id=?", *vals, sid)
        return sid
    return repo.ex(f"INSERT INTO schedule({cols}) VALUES({','.join('?' * len(SCHEDULE_COLS))})", *vals)


def export(repo: Repo, path: str) -> str:
    """Writes the backup; returns the path actually written."""
    if not path.endswith(".rassylka"):
        path += ".rassylka"
    files: dict[str, str] = {}  # stored name → source path

    def pack(owner_type, owner_id):
        out = []
        for a in repo.attachments(owner_type, owner_id, None):
            if not os.path.isfile(a.file_path):
                continue
            name = f"files/{len(files)}_{os.path.basename(a.name or a.file_path)}"
            files[name] = a.file_path
            out.append({"file": name, "kind": a.kind, "name": a.name or os.path.basename(a.file_path),
                        "variant": a.variant or 0, "pick": a.pick or 0})
        return out

    def sources(owner_type, owner_id):
        return {str(k): v for k, v in repo.media_sources(owner_type, owner_id).items()}

    def text_from(owner_type, owner_id):
        return {str(k): v for k, v in repo.text_sources(owner_type, owner_id).items()}

    g = repo.global_post()
    sid = repo.get("global_schedule_id")
    data = {
        "app": "rassylka", "format": FORMAT, "created": datetime.now().replace(microsecond=0).isoformat(),
        "settings": {r.key: r.value for r in repo.q("SELECT * FROM settings") if r.key not in SKIP_SETTINGS},
        "global": {"texts": [g.text] + repo.extra_variants("global", 0), "caption_mode": g.caption_mode,
                   "attachments": pack("global", 0), "media_from": sources("global", 0),
                   "text_from": text_from("global", 0)},
        "global_schedule": _schedule(repo, int(sid)) if sid else None,
        "channels": [],
    }
    for ch in repo.channels():
        data["channels"].append({
            "peer": ch.tg_peer_id, "title": ch.title, "kind": ch.kind, "members": ch.members, "username": ch.username,
            "enabled": ch.enabled, "delete_previous": ch.delete_previous, "sort_order": ch.sort_order,
            "texts": ([ch.text_override] + repo.extra_variants("channel", ch.id)) if ch.text_override is not None else None,
            "caption_mode_override": ch.caption_mode_override,
            "text_from": text_from("channel", ch.id) if ch.text_override is not None else None,
            "attachments": pack("channel", ch.id) if ch.has_own_attachments else None,
            "media_from": sources("channel", ch.id) if ch.has_own_attachments else None,
            "schedule": _schedule(repo, ch.schedule_id),
        })
    data["templates"] = [{"name": t.name, "text": t.text, "attachments": pack("template", t.id)}
                         for t in repo.templates()]
    tmp = path + ".part"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(data, ensure_ascii=False, indent=1))
        for name, src in files.items():
            stored = os.path.splitext(name)[1].lower() in STORED_EXT
            z.write(src, name, compress_type=zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED)
    os.replace(tmp, path)
    return path


def load(path: str) -> tuple[dict, zipfile.ZipFile]:
    try:
        z = zipfile.ZipFile(path)
        data = json.loads(z.read("manifest.json").decode("utf-8"))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as e:
        raise BadBackup(str(e)) from e
    if data.get("app") != "rassylka" or not isinstance(data.get("format"), int) or data["format"] > FORMAT:
        raise BadBackup("not a rassylka backup")
    return data, z


def restore(repo: Repo, files_dir: str, path: str):
    """Replaces chats, texts, attachments, schedules and settings with the file's content."""
    data, z = load(path)
    os.makedirs(files_dir, exist_ok=True)
    names = set(z.namelist())

    def unpack(owner_type, owner_id, atts, media_from=None):
        repo.clear_attachments(owner_type, owner_id)
        repo.set_media_sources(owner_type, owner_id, {int(k): int(v) for k, v in (media_from or {}).items()})
        for a in atts or []:
            if a.get("file") not in names:
                continue
            dst = os.path.join(files_dir, f"{uuid.uuid4().hex[:10]}_{os.path.basename(a.get('name') or 'file')}")
            with z.open(a["file"]) as src, open(dst, "wb") as out:
                shutil.copyfileobj(src, out)
            repo.add_attachment(owner_type, owner_id, dst, a.get("kind") or "document", a.get("name") or "",
                                os.path.getsize(dst), int(a.get("variant") or 0), int(a.get("pick") or 0))

    # everything or nothing: a copy that breaks half-way (a damaged file, a full disk) leaves the set-up as it was
    with z, repo.transaction():
        for k, v in (data.get("settings") or {}).items():
            if k not in SKIP_SETTINGS:
                repo.set(k, v)
        g = data.get("global") or {}
        texts = g.get("texts") or [""]
        repo.set_global_text(texts[0])
        repo.set_extra_variants("global", 0, texts[1:])
        repo.set_text_sources("global", 0, {int(k): int(v) for k, v in (g.get("text_from") or {}).items()})
        repo.set_global_caption_mode(bool(g.get("caption_mode", 1)))
        unpack("global", 0, g.get("attachments"), g.get("media_from"))
        if data.get("global_schedule"):
            sid = repo.get("global_schedule_id")
            repo.set("global_schedule_id", _save_schedule(repo, int(sid) if sid else None, data["global_schedule"]))

        keep = {c["peer"] for c in data.get("channels") or [] if "peer" in c}
        for ch in repo.channels():
            if ch.tg_peer_id not in keep:
                repo.remove_channel(ch.id)
        for c in data.get("channels") or []:
            if "peer" not in c:
                continue
            cid = repo.add_channel(c["peer"], c.get("title") or "?", c.get("kind") or "group", c.get("members") or 0,
                                   c.get("username"))
            ch = repo.channel(cid)
            texts = c.get("texts")
            sched = c.get("schedule")
            if sched:
                sched_id = _save_schedule(repo, ch.schedule_id, sched)
            elif "schedule" in c:  # the chat followed the common schedule in the copy
                sched_id = None
            else:
                sched_id = ch.schedule_id
            repo.update_channel(
                cid, title=c.get("title") or ch.title, enabled=int(bool(c.get("enabled", 1))),
                delete_previous=int(bool(c.get("delete_previous"))), sort_order=c.get("sort_order") or 0,
                text_override=texts[0] if texts else None, caption_mode_override=c.get("caption_mode_override"),
                has_own_attachments=int(c.get("attachments") is not None), schedule_id=sched_id,
                disabled_reason=None, disabled_at=None, fail_streak=0)
            if ch.schedule_id and sched_id is None and str(ch.schedule_id) != repo.get("global_schedule_id"):
                repo.ex("DELETE FROM schedule WHERE id=?", ch.schedule_id)
            repo.set_extra_variants("channel", cid, texts[1:] if texts else [])
            repo.set_text_sources("channel", cid, {int(k): int(v) for k, v in (c.get("text_from") or {}).items()})
            unpack("channel", cid, c.get("attachments"), c.get("media_from"))

        if "templates" in data:  # older copies have none: keep the templates already here
            for t in repo.templates():
                repo.remove_template(t.id)
            for t in data["templates"] or []:
                tid = repo.add_template(t.get("name") or "—", t.get("text") or "")
                unpack("template", tid, t.get("attachments"))

    # files no attachment points to any more
    used = {r.file_path for r in repo.q("SELECT file_path FROM attachment")}
    for f in os.listdir(files_dir):
        p = os.path.join(files_dir, f)
        if os.path.isfile(p) and p not in used:
            try:
                os.remove(p)
            except OSError:
                pass


AUTO_KEEP = 7  # daily copies kept in the «backups» folder


def auto_backup(repo: Repo, folder: str, day, keep: int = AUTO_KEEP) -> str | None:
    """Once a day, a copy into `folder` (rassylka-YYYY-MM-DD.rassylka); only the newest `keep` stay.
    Returns the new file or None when today's copy exists or there is nothing to save yet."""
    path = os.path.join(folder, f"rassylka-{day.isoformat()}.rassylka")
    if os.path.exists(path) or not repo.channels():
        return None
    os.makedirs(folder, exist_ok=True)
    export(repo, path)  # written to a .part file first: a half-written copy never looks like a good one
    copies = sorted(f for f in os.listdir(folder) if f.startswith("rassylka-") and f.endswith(".rassylka"))
    for f in copies[:-keep]:
        try:
            os.remove(os.path.join(folder, f))
        except OSError:
            pass
    return path
