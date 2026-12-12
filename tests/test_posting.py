"""п.7.3 — splitting attachments, caption modes, limits."""
import asyncio

import pytest

from rassylka import errors
from rassylka.gateway.base import MediaFile
from rassylka.gateway.fake import FakeGateway
from rassylka.posting import AlbumStep, Post, TextStep, build_plan, check, send_post
from rassylka.textfmt import to_html, visible_len


def files(kind, n):
    ext = {"photo": "jpg", "video": "mp4", "document": "pdf"}[kind]
    return [MediaFile(f"/x/{kind}{i}.{ext}", kind, f"{kind}{i}.{ext}") for i in range(n)]


def test_text_only():
    assert [type(s) for s in build_plan(Post("hi"))] == [TextStep]


def test_mixed_media_one_album_with_caption():
    plan = build_plan(Post("t", files("photo", 3) + files("video", 2), True))
    assert len(plan) == 1 and plan[0].caption == "t" and len(plan[0].files) == 5


def test_more_than_ten_split_into_albums():
    plan = build_plan(Post("t", files("photo", 13), True))
    assert [len(s.files) for s in plan] == [10, 3]
    assert plan[0].caption == "t" and plan[1].caption is None


def test_media_then_documents_two_messages():
    plan = build_plan(Post("t", files("document", 2) + files("photo", 2), True))
    assert [s.files[0].kind for s in plan] == ["photo", "document"]
    assert plan[0].caption == "t" and plan[1].caption is None


def test_only_documents_caption_on_documents():
    plan = build_plan(Post("t", files("document", 2), True))
    assert len(plan) == 1 and plan[0].caption == "t"


def test_caption_off_text_reply_after_all_attachments():
    plan = build_plan(Post("t", files("photo", 2) + files("document", 1), False))
    assert isinstance(plan[-1], TextStep) and plan[-1].reply_to_first
    assert all(isinstance(s, AlbumStep) and s.caption is None for s in plan[:-1])


def test_send_reply_to_first_message_of_album():
    gw = FakeGateway()
    ids = asyncio.run(send_post(gw, 1, Post("hello", files("photo", 2) + files("document", 1), False), False))
    assert len(ids) == 4
    assert gw.sent[-1].kind == "text" and gw.sent[-1].reply_to == gw.sent[0].ids[0]


def test_limits():
    long = "я" * 1500
    assert check(Post(long, files("photo", 1), True), premium=False) == (1500, 1024, False)
    assert check(Post(long, files("photo", 1), True), premium=True) == (1500, 4096, True)
    assert check(Post(long, files("photo", 1), False), premium=False) == (1500, 4096, True)
    assert check(Post(long, [], True), premium=False)[1] == 4096
    assert check(Post("x" * 4097), premium=True)[2] is False


def test_too_long_is_not_sent():
    gw = FakeGateway()
    with pytest.raises(errors.TooLong):
        asyncio.run(send_post(gw, 1, Post("я" * 1100, files("photo", 1), True), False))
    assert gw.sent == []


def test_markup_not_counted_and_emoji_utf16():
    assert visible_len("**жирный** __к__ [ссылка](https://t.me/x)") == len("жирный к ссылка")
    assert visible_len("🔥") == 2
    assert "<b>a</b>" in to_html("**a**") and "<i>b</i>" in to_html("__b__")
    assert 'href="https://t.me"' in to_html("[x](https://t.me)")
    assert "&lt;script&gt;" in to_html("<script>")


@pytest.mark.parametrize("text", [
    "**Продам** __кафе__ [сайт](https://t.me/x?a=1&b=2)",
    "Цена `договорная` ~~была 100~~, 5 < 7 & ok",  # Telethon's markdown would have made code and strike here
    "строка 1\n\nстрока 2 **жирно __и курсив__**",
    "a_b_c 2*3*4 ```не код```",
])
def test_sent_text_is_exactly_the_preview(text):
    """What Telegram gets (Telethon's HTML parser on our HTML) = the preview's visible text and formatting."""
    from telethon.extensions import html as tl_html
    from telethon.tl.types import MessageEntityBold, MessageEntityItalic, MessageEntityTextUrl
    from rassylka.textfmt import to_plain, to_tg_html
    plain, entities = tl_html.parse(to_tg_html(text))
    assert plain == to_plain(text).strip()
    kinds = {type(e) for e in entities}
    assert kinds <= {MessageEntityBold, MessageEntityItalic, MessageEntityTextUrl}
    assert (MessageEntityBold in kinds) == ("**" in text)
    assert (MessageEntityTextUrl in kinds) == ("](" in text)
