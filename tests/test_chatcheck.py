"""«Проверить чаты»: rights from Telegram's chat objects → what will stop the announcement."""
from telethon.tl.types import Channel, ChatAdminRights, ChatBannedRights, ChatPhotoEmpty

from rassylka.chatcheck import needs, problems
from rassylka.gateway.base import ChatCheck, MediaFile
from rassylka.gateway.telethon_gw import chat_check
from rassylka.posting import Post


def channel(**kw):
    base = dict(id=1, title="Чат", photo=ChatPhotoEmpty(), date=None, megagroup=True, access_hash=1)
    base.update(kw)
    return Channel(**base)


def test_ordinary_member_of_open_group_may_do_everything():
    c = chat_check(channel())
    assert c.can_post and c.text and c.photos and c.links and not c.slow_mode


def test_group_rules_for_members_are_read():
    c = chat_check(channel(default_banned_rights=ChatBannedRights(until_date=None, send_media=True, embed_links=True),
                           slowmode_enabled=True))
    assert c.can_post and c.text and not c.photos and not c.videos and not c.docs and not c.links and c.slow_mode


def test_granular_media_rights():
    c = chat_check(channel(default_banned_rights=ChatBannedRights(until_date=None, send_photos=True)))
    assert not c.photos and c.videos and c.docs


def test_own_restriction_counts_too():
    assert not chat_check(channel(banned_rights=ChatBannedRights(until_date=None, send_messages=True))).can_post


def test_admins_are_not_limited():
    c = chat_check(channel(default_banned_rights=ChatBannedRights(until_date=None, send_media=True),
                           admin_rights=ChatAdminRights(delete_messages=True), slowmode_enabled=True))
    assert c.photos and not c.slow_mode


def test_channel_without_post_rights_and_left_chat():
    assert not chat_check(channel(megagroup=False, broadcast=True)).can_post
    assert chat_check(channel(megagroup=False, broadcast=True, creator=True)).can_post
    assert not chat_check(channel(left=True)).can_post


def test_needs_of_the_announcement():
    photo = MediaFile("a.jpg", "photo")
    assert needs([Post("Продам кафе", [photo])]) == {"photos"}  # the text is a caption
    assert needs([Post("Продам кафе", [photo], caption_mode=False)]) == {"photos", "text"}
    assert needs([Post("Пишите: t.me/cafe")]) == {"text", "links"}
    assert needs([Post("[сайт](https://x.cy)")]) >= {"links"}
    assert needs([Post("Звоните, всё обсудим")]) == {"text"}
    assert "links" in needs([Post("Сайт cafe-limassol.com")])


def test_problems_most_serious_first():
    assert problems(ChatCheck(can_post=False), {"text"}) == ["cant_post"]
    assert problems(ChatCheck(photos=False, links=False), {"photos", "links"}) == ["no_photos", "no_links"]
    assert problems(ChatCheck(photos=False), {"text"}) == []  # no pictures in this announcement
