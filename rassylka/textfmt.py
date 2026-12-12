"""Minimal Telegram-markdown (**bold**, __italic__, [text](url)) — counting, preview HTML and what is sent.

Telegram gets the text already converted by to_tg_html() (Telethon parse_mode='html'), not Telethon's own
markdown: that one also understands `code`, ```blocks```, ~~strike~~ and more, so a text with a backtick or «~~»
looked different in Telegram than in the preview. Now exactly these three kinds of markup are formatting, the rest
is sent as typed.
"""
from __future__ import annotations

import html
import re

_TOKEN = re.compile(r"\*\*(.+?)\*\*|__(.+?)__|\[([^\]]+)\]\(([^)\s]+)\)", re.S)


def to_plain(text: str) -> str:
    def repl(m):
        if m.group(1) is not None:
            return to_plain(m.group(1))
        if m.group(2) is not None:
            return to_plain(m.group(2))
        return m.group(3)
    return _TOKEN.sub(repl, text or "")


def utf16_len(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2


def visible_len(text: str) -> int:
    """Length as Telegram counts it: UTF-16 units of the text without markup."""
    return utf16_len(to_plain(text).strip())


def to_html(text: str, link_color: str = "#3FA9F5") -> str:
    out = []
    pos = 0
    src = text or ""
    for m in _TOKEN.finditer(src):
        out.append(html.escape(src[pos:m.start()]))
        if m.group(1) is not None:
            out.append(f"<b>{to_html(m.group(1), link_color)}</b>")
        elif m.group(2) is not None:
            out.append(f"<i>{to_html(m.group(2), link_color)}</i>")
        else:
            url = html.escape(m.group(4), quote=True)
            out.append(f'<a href="{url}" style="color:{link_color};text-decoration:none">'
                       f"{html.escape(m.group(3))}</a>")
        pos = m.end()
    out.append(html.escape(src[pos:]))
    return "".join(out).replace("\n", "<br>")


def to_tg_html(text: str) -> str:
    """The text as Telegram HTML (Telethon parse_mode='html'): the same three kinds of markup as the preview."""
    out = []
    pos = 0
    src = text or ""
    for m in _TOKEN.finditer(src):
        out.append(html.escape(src[pos:m.start()], quote=False))
        if m.group(1) is not None:
            out.append(f"<b>{to_tg_html(m.group(1))}</b>")
        elif m.group(2) is not None:
            out.append(f"<i>{to_tg_html(m.group(2))}</i>")
        else:
            out.append(f'<a href="{html.escape(m.group(4), quote=True)}">{html.escape(m.group(3), quote=False)}</a>')
        pos = m.end()
    out.append(html.escape(src[pos:], quote=False))
    return "".join(out)
