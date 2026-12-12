"""«Проверить чаты»: will the announcement go out in each chat, judging by the rights Telegram gives the account there.

Telegram tells the rights without sending anything, so the check is safe to run before a mailing. It cannot see
everything: anti-spam bots of a group, «new members may not post links for N days» and similar rules live outside
Telegram's rights and show up only when a post is refused."""
from __future__ import annotations

import re

from .gateway.base import ChatCheck
from .posting import Post, uses_caption

# what Telegram turns into a link: explicit URLs, t.me, markdown links and bare domains
LINK = re.compile(r"(?i)\b(?:https?://|www\.|t\.me/)|\]\([^)\s]+\)"
                  r"|\b[a-z0-9-]+\.(?:com|ru|net|org|me|io|cy|info|biz|online|site|shop|store|app|pro|ua|eu)\b")

ORDER = ("cant_post", "no_text", "no_photos", "no_videos", "no_docs", "no_links")


def needs(posts: list[Post]) -> set[str]:
    """What the variants that may be sent need from a chat: text, photos, videos, docs, links."""
    out: set[str] = set()
    for p in posts:
        kinds = {a.kind for a in p.attachments}
        out |= {"photos" if k == "photo" else "videos" if k == "video" else "docs" for k in kinds}
        if p.text.strip() and not uses_caption(p):
            out.add("text")  # a separate text message (a caption travels with the pictures)
        if LINK.search(p.text or ""):
            out.add("links")
    return out


def problems(check: ChatCheck, need: set[str]) -> list[str]:
    """Codes of what will stop the announcement in that chat, most serious first; empty when all is fine."""
    if not check.can_post:
        return ["cant_post"]
    out = [f"no_{k}" for k in ("text", "photos", "videos", "docs", "links") if k in need and not getattr(check, k)]
    return sorted(out, key=ORDER.index)
