"""Backups: a failed restore changes nothing, «common schedule» comes back, media stored as is."""
import os
import zipfile

import pytest

from rassylka import backup
from tests.conftest import add_channels


def test_restore_puts_a_chat_back_on_the_common_schedule(engine, repo, content, tmp_path):
    (cid,) = add_channels(repo, 1)
    path = backup.export(repo, str(tmp_path / "copy"))  # the chat follows the common schedule here
    engine.give_own_schedules([cid])
    assert engine.has_own_schedule(repo.channel(cid))
    backup.restore(repo, content.files_dir, path)
    assert not engine.has_own_schedule(repo.channel(cid))


def test_failed_restore_changes_nothing(engine, repo, content, tmp_path, make_file, monkeypatch):
    (a, b) = add_channels(repo, 2)
    content.set_global_text("Было")
    content.add_file(None, make_file("фото.jpg"))
    path = backup.export(repo, str(tmp_path / "copy"))
    content.set_global_text("Стало")
    repo.update_channel(b, title="Другой")

    def broken(*_a, **_k):
        raise OSError("disk full")
    monkeypatch.setattr(backup.shutil, "copyfileobj", broken)
    with pytest.raises(OSError):
        backup.restore(repo, content.files_dir, path)
    assert repo.global_post().text == "Стало" and repo.channel(b).title == "Другой"
    assert len(repo.channels()) == 2


def test_backup_stores_pictures_and_videos_without_recompressing(repo, content, tmp_path, make_file):
    content.add_file(None, make_file("фото.jpg", 5000))
    content.add_file(None, make_file("текст.txt", 5000))
    path = backup.export(repo, str(tmp_path / "copy"))
    with zipfile.ZipFile(path) as z:
        kinds = {os.path.splitext(i.filename)[1]: i.compress_type for i in z.infolist()}
    assert kinds[".jpg"] == zipfile.ZIP_STORED
    assert kinds[".txt"] == zipfile.ZIP_DEFLATED and kinds[".json"] == zipfile.ZIP_DEFLATED
