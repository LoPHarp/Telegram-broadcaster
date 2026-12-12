"""How an announcement is turned into Telegram messages (п.7.1, 7.3)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from .errors import TooLong
from .gateway.base import MediaFile, TelegramGateway
from .textfmt import visible_len

ALBUM_MAX = 10
CAPTION_LIMIT = 1024
CAPTION_LIMIT_PREMIUM = 4096
TEXT_LIMIT = 4096

PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi", ".gif"}


def classify(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext in PHOTO_EXT:
        return "photo"
    if ext in VIDEO_EXT:
        return "video"
    return "document"


@dataclass
class Post:
    text: str
    attachments: list[MediaFile] = field(default_factory=list)
    caption_mode: bool = True


def uses_caption(post: Post) -> bool:
    return bool(post.attachments) and post.caption_mode


def text_limit(post: Post, premium: bool) -> int:
    if uses_caption(post):
        return CAPTION_LIMIT_PREMIUM if premium else CAPTION_LIMIT
    return TEXT_LIMIT


def check(post: Post, premium: bool) -> tuple[int, int, bool]:
    """(length, limit, ok)."""
    n = visible_len(post.text)
    lim = text_limit(post, premium)
    ok = n <= lim and (n > 0 or bool(post.attachments))
    return n, lim, ok


@dataclass
class AlbumStep:
    files: list[MediaFile]
    caption: str | None = None


@dataclass
class TextStep:
    text: str
    reply_to_first: bool = False


def _chunks(items, n):
    return [items[i:i + n] for i in range(0, len(items), n)]


def build_plan(post: Post) -> list:
    media = [a for a in post.attachments if a.kind in ("photo", "video")]
    docs = [a for a in post.attachments if a.kind == "document"]
    text = (post.text or "").strip()
    steps: list = [AlbumStep(c) for c in _chunks(media, ALBUM_MAX)]
    steps += [AlbumStep(c) for c in _chunks(docs, ALBUM_MAX)]
    if not steps:
        return [TextStep(text)] if text else []
    if not text:
        return steps
    if post.caption_mode:
        steps[0].caption = text  # first media album, or first docs album if there is no media
    else:
        steps.append(TextStep(text, reply_to_first=True))
    return steps


async def send_post(gw: TelegramGateway, peer, post: Post, premium: bool, done: list | None = None,
                    on_step=None) -> list[int]:
    """Sends the post step by step (albums, then the text). Returns all message ids.

    done: ids of the steps already sent by an earlier attempt that failed in the middle — those steps are not
    sent again (no duplicates after FloodWait / slow mode / a dropped connection).
    on_step(done) is called after every sent step, so the caller can store the progress.
    A failure carries the progress so far in `error.done`."""
    n, lim, ok = check(post, premium)
    if not ok:
        raise TooLong(f"{n}/{lim}")
    done = [list(x) for x in (done or [])]
    first_id = next((x[0] for x in done if x), None)
    for i, step in enumerate(build_plan(post)):
        if i < len(done):
            continue
        try:
            if isinstance(step, AlbumStep):
                got = list(await gw.send_album(peer, step.files, step.caption))
            else:
                got = [await gw.send_text(peer, step.text, first_id if step.reply_to_first else None)]
        except Exception as e:
            try:
                e.done = done
            except AttributeError:  # exceptions without a __dict__
                pass
            raise
        if first_id is None and got:
            first_id = got[0]
        done.append(got)
        if on_step:
            on_step(done)
    return [i for x in done for i in x]
