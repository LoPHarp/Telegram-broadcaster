"""п.5 — general text rule."""
from tests.conftest import add_channels


def test_inherits_global_text_until_edited(repo, content):
    a, b = add_channels(repo, 2)
    repo.set("mode", "detailed")
    content.set_global_text("v1")
    assert content.effective_post(a).text == "v1"
    content.edit_channel_text(b, "своё")
    content.set_global_text("v2")
    assert content.effective_post(a).text == "v2"
    assert content.effective_post(b).text == "своё"


def test_flag_set_by_fact_of_editing_not_by_comparison(repo, content):
    (a,) = add_channels(repo, 1)
    repo.set("mode", "detailed")
    content.set_global_text("same")
    content.edit_channel_text(a, "same")  # identical string, but edited
    content.set_global_text("changed")
    assert content.effective_post(a).text == "same"
    assert content.channel_text(a) == ("same", True)


def test_simple_mode_ignores_overrides_but_keeps_them(repo, content):
    (a,) = add_channels(repo, 1)
    repo.set("mode", "detailed")
    content.set_global_text("g")
    content.edit_channel_text(a, "own")
    repo.set("mode", "simple")
    assert content.effective_post(a).text == "g"
    assert repo.channel(a).text_override == "own"
    repo.set("mode", "detailed")
    assert content.effective_post(a).text == "own"


def test_attachments_inherit_independently_from_text(repo, content, make_file):
    a, b = add_channels(repo, 2)
    repo.set("mode", "detailed")
    content.add_file(None, make_file("1.jpg"))
    content.edit_channel_text(a, "own text")
    # a: own text, but still inherits attachments
    content.add_file(None, make_file("2.jpg"))
    assert [f.name for f in content.effective_post(a).attachments] == ["1.jpg", "2.jpg"]
    # b: edits attachments → copy of general set, then own
    gid = repo.attachments("global", 0)[0].id
    content.remove_file(b, gid)
    assert [f.name for f in content.effective_post(b).attachments] == ["2.jpg"]
    assert content.effective_post(b).text == ""  # text still inherited
    content.add_file(None, make_file("3.jpg"))
    assert [f.name for f in content.effective_post(b).attachments] == ["2.jpg"]
    assert len(content.effective_post(a).attachments) == 3


def test_apply_global_to_channel(repo, content, make_file):
    (a,) = add_channels(repo, 1)
    repo.set("mode", "detailed")
    content.set_global_text("g")
    content.edit_channel_text(a, "own")
    content.add_file(a, make_file("x.pdf"))
    content.apply_global_to_channel(a)
    ch = repo.channel(a)
    assert ch.text_override is None and ch.has_own_attachments == 0
    assert content.effective_post(a).text == "g"
    assert content.effective_post(a).attachments == []


def test_apply_to_all_only_text(repo, content, make_file):
    a, b, c = add_channels(repo, 3)
    repo.set("mode", "detailed")
    content.edit_channel_text(a, "A")
    content.edit_channel_text(b, "B")
    content.add_file(c, make_file("c.jpg"))
    assert {ch.id for ch in content.channels_with_own()} == {a, b, c}
    content.apply_global_to_all(text=True, attachments=False)
    assert repo.channel(a).text_override is None
    assert repo.channel(c).has_own_attachments == 1
    content.apply_global_to_all(text=False, attachments=True)
    assert content.channels_with_own() == []


def test_reorder_attachments(repo, content, make_file):
    for n in ("1.jpg", "2.jpg", "3.jpg"):
        content.add_file(None, make_file(n))
    content.move_file(None, 2, 0)
    assert [a.name for a in repo.attachments("global", 0)] == ["3.jpg", "1.jpg", "2.jpg"]


def test_files_are_copied_into_data_dir(repo, content, make_file, tmp_path):
    src = make_file("doc.pdf")
    content.add_file(None, src)
    a = repo.attachments("global", 0)[0]
    assert a.file_path != src and a.file_path.startswith(str(tmp_path / "files"))
    assert a.kind == "document"
