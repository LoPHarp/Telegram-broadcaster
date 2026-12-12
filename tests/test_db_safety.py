"""The database: changes that land together or not at all, file settings, removing a chat cleanly."""
import os

import pytest

from rassylka.db import Repo
from tests.conftest import add_channels


def test_transaction_rolls_back_everything_on_failure(repo):
    (cid,) = add_channels(repo, 1)
    with pytest.raises(RuntimeError):
        with repo.transaction():
            repo.update_channel(cid, title="Новое")
            with repo.transaction():  # nested: joins the outer one
                repo.set("gap_min", 9)
            raise RuntimeError("disk full")
    assert repo.channel(cid).title == "Чат 0" and repo.get("gap_min") == "4"
    with repo.transaction():
        repo.update_channel(cid, title="Новое")
    assert repo.channel(cid).title == "Новое"


def test_file_database_settings(tmp_path):
    r = Repo(str(tmp_path / "x.db"))
    assert r.one("PRAGMA journal_mode").journal_mode == "wal"
    assert r.one("PRAGMA synchronous").synchronous == 1  # NORMAL
    assert r.one("PRAGMA busy_timeout").timeout == 5000


def test_removing_a_chat_removes_its_schedule_and_files(engine, repo, content, make_file):
    (a, b) = add_channels(repo, 2)
    engine.give_own_schedules([a, b])
    sid = repo.channel(a).schedule_id
    shared = make_file("общий.jpg")
    content.add_file(None, shared)
    own = content.add_file(a, make_file("свой.jpg"))
    own_path = repo.one("SELECT file_path FROM attachment WHERE id=?", own).file_path
    general_path = repo.attachments("global", 0)[0].file_path
    content.remove_channel(a)
    assert repo.channel(a) is None and repo.schedule_row(sid) is None
    assert not os.path.exists(own_path), "a file only this chat used is deleted"
    assert os.path.exists(general_path), "the general picture stays"
    assert repo.schedule_row(repo.channel(b).schedule_id) is not None
    gid = int(engine.global_schedule()[0])
    assert repo.schedule_row(gid) is not None
