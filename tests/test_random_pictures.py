"""«Отправлять: одну случайную»: the pictures of a variant are drawn anew for every post; copied content is marked."""
import json
import random
from datetime import timedelta

from rassylka import errors
from tests.test_backend import bk, qapp  # noqa: F401
from tests.test_engine import _due, run, setup


def _pics(content, make_file, n=4, cid=None):
    for i in range(n):
        content.add_file(cid, make_file(f"{i}.jpg"))


def test_one_random_picture_and_documents_always(content, make_file):
    _pics(content, make_file)
    content.add_file(None, make_file("price.pdf"))
    content.set_pick(None, 0, 1)
    seen = set()
    for seed in range(40):
        post, _ = content.post_for_send(None, random.Random(seed))
        names = [a.name for a in post.attachments]
        assert len(names) == 2 and "price.pdf" in names
        seen.add(names[0])
    assert seen == {"0.jpg", "1.jpg", "2.jpg", "3.jpg"}
    content.set_pick(None, 0, 0)
    assert len(content.post_for_send(None, random.Random(1))[0].attachments) == 5


def test_several_keep_their_order(content, make_file):
    _pics(content, make_file, 5)
    content.set_pick(None, 0, 3)
    for seed in range(20):
        names = [a.name for a in content.post_for_send(None, random.Random(seed))[0].attachments]
        assert len(names) == 3 and names == sorted(names)


def test_a_half_sent_post_keeps_its_picture(engine, repo, content, clock, gw, make_file):
    (cid,) = setup(engine, repo, content, 1)
    _pics(content, make_file)
    content.set_pick(None, 0, 1)
    repo.set_global_caption_mode(False)
    r = _due(engine, repo, clock)
    gw.failures[repo.channel(cid).tg_peer_id] = [None, errors.FloodWait(seconds=60)]
    run(engine.tick())
    first = json.loads(repo.run(r.id).partial)["files"]
    assert len(first) == 1
    clock.t += timedelta(minutes=11)
    run(engine.tick())
    assert repo.run(r.id).status == "sent" and [x.kind for x in gw.sent] == ["album", "text"]


def test_editor_offers_the_choice_and_marks_copies(bk, make_file):  # noqa: F811
    cid = bk.repo.add_channel(1, "A", "group", 5)
    bk.content.set_global_text("Общий")
    _pics(bk.content, make_file, 3)
    bk.openChannel(cid)
    bk.setMediaFrom(-1)
    bk.setTextFrom(-1)
    assert bk.editor["copiedMedia"] and bk.editor["copiedText"] and bk.editor["mediaCount"] == 3
    bk.setPick(1)
    assert bk.editor["pick"] == 1 and len(bk.editor["media"]) == 1 and bk.content.pick_of(bk.content.attachments_for(None, 0)[0]) == 0
    bk.clearCopied("media")
    bk.clearCopied("text")
    assert bk.editor["mediaCount"] == 0 and not bk.editor["copiedMedia"] and not bk.editor["copiedText"]
    assert len(bk.content.attachments_for(None, 0)[0]) == 3  # the general ones are where they were


def test_old_grey_accent_becomes_the_new_one_once(tmp_path):
    from rassylka.db import DEFAULTS, Repo
    p = str(tmp_path / "a.db")
    r = Repo(p)
    r.set("accent", "#5A6B7D")
    r.set("palette", "")
    r.con.close()
    r = Repo(p)
    assert r.get("accent") == DEFAULTS["accent"]
    r.set("accent", "#5A6B7D")  # chosen on purpose afterwards
    r.con.close()
    assert Repo(p).get("accent") == "#5A6B7D"
