"""Daily summary sent to «Избранное»: what went out, what failed and why, in plain words."""
from __future__ import annotations

from datetime import datetime, time, timedelta

from .db import Repo, dt_parse, dt_str, t_parse
from .strings import tr

DEFAULT_TIME = time(0, 0)


def send_time(repo: Repo, day) -> datetime:
    """The time chosen in the settings (midnight by default: the summary then covers the whole past day)."""
    try:
        t = t_parse(repo.get("summary_time") or "00:00")
    except ValueError:
        t = DEFAULT_TIME
    return datetime.combine(day, t)


def due(repo: Repo, now: datetime) -> bool:
    if not repo.get_bool("summary_daily"):
        return False
    at = send_time(repo, now.date())
    try:
        last = dt_parse(repo.get("summary_last") or None)
    except ValueError:
        last = None
    if last is not None and last > now + timedelta(days=1):
        last = None  # noted while the computer's clock was wrong (ahead): otherwise no summary until that date
    return now >= at and (last is None or last < at)


def build(repo: Repo, since: datetime, now: datetime) -> str | None:
    """None when nothing happened since `since`."""
    lang = repo.get("language") or "ru"

    def t(key, *a):
        return tr(lang, key, *a)

    chans = {c.id: c for c in repo.channels()}
    done = repo.q("SELECT * FROM run WHERE status IN ('sent','error') AND COALESCE(sent_at, planned_at) > ?"
                  " AND COALESCE(sent_at, planned_at) <= ? ORDER BY COALESCE(sent_at, planned_at)",
                  dt_str(since), dt_str(now))
    sent = [r for r in done if r.status == "sent"]
    failed = [r for r in done if r.status == "error"]
    disabled = [c for c in chans.values() if c.disabled_reason and c.disabled_at and c.disabled_at > dt_str(since)]
    if not sent and not failed and not disabled:
        return None
    # sent at midnight it is about the day that just ended
    lines = [t("sum_title", (now - timedelta(hours=12)).strftime("%d.%m")), ""]
    lines.append(t("sum_sent", len(sent)))
    for r in sent:
        ch = chans.get(r.channel_id)
        if ch:
            lines.append(f"  • {dt_parse(r.sent_at):%H:%M} {ch.title}")
    if failed:
        lines += ["", t("sum_failed", len(failed))]
        for r in failed:
            ch = chans.get(r.channel_id)
            if ch:
                lines.append(f"  • {ch.title}: {t('why_' + r.error + '_short') if r.error in WHY else t('why_other_short')}")
    if disabled:
        lines += ["", t("sum_disabled")]
        for c in disabled:
            lines.append(f"  • {c.title}: {t('why_' + c.disabled_reason + '_short')}")
        lines.append(t("sum_disabled_hint"))
    nxt = repo.one("SELECT * FROM run WHERE status IN ('planned','rescheduled') ORDER BY planned_at LIMIT 1")
    if nxt and nxt.channel_id in chans:
        lines += ["", t("sum_next", f"{dt_parse(nxt.planned_at):%d.%m %H:%M}", chans[nxt.channel_id].title)]
    return "\n".join(lines)


# error codes that have a plain-language explanation (why_<code>, why_<code>_short, what_<code>)
WHY = ("write_forbidden", "banned", "chat_not_found", "too_long", "network", "flood_wait", "slow_mode",
       "file_missing", "media_invalid", "spam_limited", "auth_lost", "account_banned", "interrupted",
       "unfinished")
# errors that come from the chat itself and repeat until someone fixes it — these switch a chat off
BLOCKING = ("write_forbidden", "banned", "chat_not_found")
AUTO_DISABLE_AFTER = 2


def window_start(now: datetime) -> datetime:
    return now - timedelta(days=1)


MESSAGE_LIMIT = 4000  # Telegram takes up to 4096 characters in one message; a little room is left


def split(text: str, limit: int = MESSAGE_LIMIT) -> list[str]:
    """The summary in messages Telegram accepts: with hundreds of chats one day's list is longer than one message.
    Cut between lines (a line longer than the limit is cut as it is)."""
    from .textfmt import utf16_len  # Telegram counts UTF-16 units: an emoji in a chat name is two
    out, cur = [], ""
    for line in text.split("\n"):
        while utf16_len(line) > limit:
            if cur:
                out.append(cur)
                cur = ""
            out.append(line[:limit])
            line = line[limit:]
        cand = f"{cur}\n{line}" if cur else line
        if utf16_len(cand) > limit:
            out.append(cur)
            cur = line
        else:
            cur = cand
    if cur.strip():
        out.append(cur)
    return [m.strip("\n") for m in out if m.strip()]
