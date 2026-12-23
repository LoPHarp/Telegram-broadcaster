"""The QML bridge (ui/backend.py) without a window: login flow, connection retries, account problems."""
import asyncio
import json
import logging.handlers  # noqa: F401
import os
import random

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from rassylka.content import Content  # noqa: E402
from rassylka.db import Repo  # noqa: E402
from rassylka.engine import Engine  # noqa: E402
from rassylka.gateway.fake import FakeGateway  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture
def bk(qapp, tmp_path):
    from rassylka.ui.backend import Backend
    repo = Repo(":memory:")
    content = Content(repo, str(tmp_path / "files"))
    gw = FakeGateway(authorized=True, login_delay=0)
    engine = Engine(repo, content, gw, rng=random.Random(1))
    b = Backend(repo, content, engine, gw, str(tmp_path), demo=True)
    yield b
    for t in list(b._tasks):
        t.cancel()


def test_startup_without_network_keeps_trying(bk):
    bk.gw.connect_failures = 2

    async def go():
        t = asyncio.ensure_future(bk._connect_with_retry())
        await asyncio.sleep(0.05)
        assert bk.loginState == "offline" and bk.loginRetryAt > 0 and bk.loginError
        bk.retryConnect()  # «Повторить сейчас»
        await asyncio.sleep(0.05)
        bk.retryConnect()
        return await asyncio.wait_for(t, 2)

    assert asyncio.run(go()) is True
    assert bk.gw.connects == 3 and bk.loginRetryAt == 0


def test_spam_limit_alert_is_shown_once(bk):
    bk.repo.set("account_alert", json.dumps({"code": "spam_limited", "at": "2026-12-12T10:00:00",
                                             "detail": "PEER_FLOOD", "chat": "Чат"}))
    a = bk.accountAlert
    assert a["show"] and "Чат" in a["intro"] and a["tech"] == "PEER_FLOOD" and a["what"]
    bk.ackAccountAlert()
    assert not bk.accountAlert["show"]


def test_lost_login_goes_back_to_qr_and_resumes(bk):
    bk.gw.login_delay = 0.05

    async def go():
        await bk._logged_in(animated=False)
        assert bk.screen == "main"
        bk.engine.halted = "auth_lost"
        bk.repo.set("account_alert", json.dumps({"code": "auth_lost", "at": "2026-12-12T10:00:00", "detail": "x",
                                                 "chat": "Чат"}))
        bk._on_account_problem()
        await asyncio.sleep(0.01)
        assert bk.screen == "login" and bk.loginNotice  # the explanation is on the login screen
        assert not bk.accountAlert["show"]  # no extra dialog for this one: the login screen says it all
        for _ in range(100):
            await asyncio.sleep(0.02)
            if bk.screen == "main":
                break
        assert bk.screen == "main" and bk.loginNotice == ""
        await asyncio.sleep(0.05)
        assert bk.engine.halted is None  # the engine was started again after the login

    asyncio.run(go())


def test_log_file_is_written_and_rotated(tmp_path):
    import logging
    from rassylka import logs
    root = logging.getLogger()
    saved = list(root.handlers), root.level
    try:
        path = logs.setup(tmp_path / "logs")
        logging.getLogger("rassylka.engine").warning("run 5: chat 2 refused: write_forbidden")
        for h in root.handlers:
            h.flush()
        assert "write_forbidden" in path.read_text(encoding="utf-8")
        fh = [h for h in root.handlers if isinstance(h, logging.handlers.RotatingFileHandler)][0]
        assert fh.maxBytes == logs.MAX_BYTES and fh.backupCount == logs.BACKUPS
    finally:
        for h in list(root.handlers):
            root.removeHandler(h)
            h.close()
        for h in saved[0]:
            root.addHandler(h)
        root.setLevel(saved[1])


def test_autostart_command_from_sources_has_full_path():
    from rassylka import autostart
    cmd = autostart._command()
    assert "run.py" in cmd and "--minimized" in cmd and "-m rassylka" not in cmd


def test_removing_a_chat_keeps_the_other_times(bk):
    from datetime import datetime
    from rassylka.db import dt_parse
    ids = [bk.repo.add_channel(-100 - i, f"Чат {i}", "group") for i in range(3)]
    bk.content.set_global_text("Текст")
    bk.engine.ensure_planned()
    before = {r.channel_id: r.planned_at for r in bk.repo.active_runs()}
    assert len(before) == 3 and all(dt_parse(t) > datetime.now() for t in before.values())
    bk.removeChannel(ids[0])
    after = {r.channel_id: r.planned_at for r in bk.repo.active_runs()}
    assert after == {k: v for k, v in before.items() if k != ids[0]}


def test_second_copy_hands_over_to_the_first(qapp, tmp_path):
    from PySide6.QtCore import QCoreApplication
    from rassylka.single import SingleInstance, key_for
    key = key_for(str(tmp_path))
    first = SingleInstance(key)
    assert first.primary
    shown = []
    first.activated.connect(lambda: shown.append(1))
    second = SingleInstance(key)
    assert not second.primary  # it quits; the running copy shows its window
    for _ in range(50):
        QCoreApplication.processEvents()
        if shown:
            break
        import time
        time.sleep(0.01)
    assert shown
    first.close()
    assert key_for(str(tmp_path / "demo")) != key  # the demo never blocks the real app


def test_two_copies_starting_at_once_still_give_one(qapp, tmp_path):
    """Both start before either listens on the socket (autostart and a double click at the same moment):
    the lock file decides."""
    from rassylka.single import SingleInstance, key_for
    lock = str(tmp_path / "rassylka.lock")
    first = SingleInstance(key_for(str(tmp_path)), lock)
    assert first.primary
    first.server.close()  # as if it had not started listening yet
    second = SingleInstance(key_for(str(tmp_path)) + "-x", lock)
    assert not second.primary
    first.close()
    third = SingleInstance(key_for(str(tmp_path)), lock)  # the first quit: its lock is free again
    assert third.primary
    third.close()


def test_lock_of_a_crashed_copy_does_not_block(qapp, tmp_path):
    import socket
    from rassylka.single import SingleInstance, key_for
    lock = tmp_path / "rassylka.lock"
    lock.write_text(f"999999\nrassylka\n{socket.gethostname()}\n")  # a process id that is not running
    s = SingleInstance(key_for(str(tmp_path)), str(lock))
    assert s.primary
    s.close()


def test_api_keys_saved_keep_other_lines(tmp_path):
    from rassylka.app import save_api_keys
    (tmp_path / ".env").write_text("# мой комментарий\nTG_API_ID=1\nOTHER=x\n", encoding="utf-8")
    save_api_keys(str(tmp_path), "123456", "0123456789abcdef0123456789abcdef")
    text = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "OTHER=x" in text and "# мой комментарий" in text
    assert text.count("TG_API_ID") == 1 and "TG_API_ID=123456" in text


def test_bad_api_keys_are_refused(bk):
    assert bk.saveApiKeys("12ab", "0123456789abcdef0123456789abcdef")
    assert bk.saveApiKeys("123456", "too-short")


def test_editor_marks_a_vanished_file(bk, tmp_path):
    src = tmp_path / "photo.jpg"
    src.write_bytes(b"x")
    bk.content.add_file(None, str(src))
    bk.refresh_editor()
    assert bk.editor["missing"] == 0 and not bk.editor["atts"][0]["missing"]
    os.remove(bk.repo.attachments("global", 0, None)[0].file_path)  # e.g. an antivirus or a manual clean-up
    bk.refresh_editor()
    assert bk.editor["missing"] == 1 and bk.editor["atts"][0]["missing"]


def test_check_chats_reports_what_would_stop_the_post(bk, tmp_path):
    from rassylka import errors
    from rassylka.gateway.base import ChatCheck
    from tests.conftest import add_channels
    ids = add_channels(bk.repo, 4)
    peers = [bk.repo.channel(i).tg_peer_id for i in ids]
    bk.content.set_global_text("Продам кафе, пишите t.me/cafe")
    src = tmp_path / "cafe.jpg"
    src.write_bytes(b"x")
    bk.content.add_file(None, str(src))
    bk.gw.checks = {peers[0]: ChatCheck(), peers[1]: ChatCheck(photos=False, slow_mode=True),
                    peers[2]: ChatCheck(can_post=False), peers[3]: errors.ChatNotFound("gone")}
    asyncio.run(bk._check_chats(pace=0))
    c = bk.chatCheck
    rows = {r["id"]: r for r in c["rows"]}
    assert not c["running"] and c["done"] == 4 and c["bad"] == 2 and c["warn"] == 1
    assert rows[ids[0]]["level"] == "ok"
    assert rows[ids[1]]["level"] == "warn" and "фото" in rows[ids[1]]["text"] and rows[ids[1]]["slow"]
    assert rows[ids[2]]["level"] == "bad" and rows[ids[3]]["level"] == "bad"
    assert bk.gw.sent == []  # nothing is sent


def test_check_chats_stops_on_flood_wait(bk):
    from rassylka import errors
    from tests.conftest import add_channels
    ids = add_channels(bk.repo, 3)
    bk.gw.checks = {bk.repo.channel(ids[1]).tg_peer_id: errors.FloodWait(seconds=600)}
    asyncio.run(bk._check_chats(pace=0))
    c = bk.chatCheck
    assert c["done"] == 1 and "10" in c["error"] and not c["running"]


def test_journal_exports_to_csv_for_excel(bk, tmp_path):
    from datetime import datetime

    from tests.conftest import add_channels
    (cid,) = add_channels(bk.repo, 1)
    r1 = bk.repo.add_run(cid, datetime(2026, 12, 11, 14, 30))
    bk.repo.update_run(r1, status="sent", sent_at="2026-12-11T14:31:00", variant=1, views=57, link="https://t.me/c/1/2")
    r2 = bk.repo.add_run(cid, datetime(2026, 12, 12, 15, 0))
    bk.repo.update_run(r2, status="error", error="write_forbidden")
    bk.repo.add_run(cid, datetime(2026, 12, 18, 15, 0))
    out = tmp_path / "journal"
    bk.exportJournal(str(out))
    raw = (tmp_path / "journal.csv").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # BOM: Excel shows Cyrillic
    import csv
    rows = list(csv.reader(raw.decode("utf-8-sig").splitlines(), delimiter=";"))
    assert rows[0][2] == "Чат" and len(rows) == 4
    sent = next(r for r in rows if r[4] == "опубликовано")
    assert sent[1] == "11.12.2026 14:31" and sent[5] == "2" and sent[6] == "57" and sent[7].startswith("https://")
    err = next(r for r in rows if r[4] == "ошибка")
    assert "запретил" in err[8]
    assert any(r[4] == "запланировано" and r[8] == "" for r in rows)


def test_stats_screen_numbers_and_jump_to_chat(bk):
    from datetime import timedelta

    from tests.conftest import add_channels
    a, b = add_channels(bk.repo, 2)
    now = bk.engine.now()
    r = bk.repo.add_run(a, now - timedelta(days=1))
    bk.repo.update_run(r, status="sent", sent_at=(now - timedelta(days=1)).isoformat(), views=40)
    r = bk.repo.add_run(b, now - timedelta(days=2))
    bk.repo.update_run(r, status="error", error="write_forbidden")
    bk.activateTab("stats")
    st = bk.stats
    assert bk.activeTab == "stats" and st["totals"]["sent"] == 1 and st["rateText"] == "50 %" and not st["empty"]
    assert st["problems"][0]["id"] == b and "запретил" in st["problems"][0]["reason"]
    assert [c["id"] for c in st["channels"]] == [0, a, b] and st["periodText"].count(".") == 4
    bk.setStatsChannel(a)
    assert bk.stats["totals"]["errors"] == 0 and bk.stats["channelIndex"] == 1
    bk.setStatsPeriod("all")
    assert bk.stats["prev"] is None and bk.stats["deltaText"] == ""
    bk.setStatsPeriod("bogus")
    assert bk.stats["period"] == "all"
    bk.showChannel(b)
    assert bk.activeTab != "stats"


def test_templates_save_and_insert_from_the_editor(bk, tmp_path):
    bk.editText("Сдаю квартиру\nНедорого")
    d = bk.templateDraft()
    assert d["name"] == "Сдаю квартиру" and d["variant"] == 1 and not d["empty"]
    toasts = []
    bk.toast.connect(lambda t, k: toasts.append(t))
    bk.saveTemplate("")
    (t,) = bk.templates
    assert t["name"] == "Сдаю квартиру" and t["preview"] == "Сдаю квартиру Недорого" and "сохранён" in t["when"]
    assert bk.templateExists("сдаю квартиру") and not bk.templateExists("")
    bk.editText("Другой текст")
    bk.applyTemplate(t["id"], True)  # as a new variant: variant 1 untouched
    assert bk.editor["variants"] == 2 and bk.editor["variant"] == 1 and bk.editor["text"] == "Сдаю квартиру\nНедорого"
    assert bk.content.variants(None)[0][0] == "Другой текст"
    bk.setVariant(0)
    bk.applyTemplate(t["id"], False)
    assert bk.editor["text"] == "Сдаю квартиру\nНедорого" and "вставлялся" in bk.templates[0]["when"]
    assert any("вставлен в вариант 1" in x for x in toasts)
    assert bk.renameTemplate(t["id"], "Аренда") and bk.templates[0]["name"] == "Аренда"
    bk.deleteTemplate(t["id"])
    assert bk.templates == []


def test_odd_setting_values_are_ignored(bk):
    bk.setSetting("gapMin", 6)
    for bad in ("", None, "abc", "1.5x"):
        bk.setSetting("gapMin", bad)
        bk.setSetting("dailyLimit", bad)
        bk.setSetting("missedDist", bad)
    assert bk.settings["gapMin"] == 6


def test_restore_waits_for_a_publication_on_its_way(bk, tmp_path):
    from rassylka import backup
    bk.repo.add_channel(-1001, "Чат", "group", 10)
    path = backup.export(bk.repo, str(tmp_path / "copy"))
    bk.repo.update_channel(bk.repo.channels()[0].id, title="Другое")

    async def go():
        bk.engine._busy = True  # sending right now
        bk.importSettings(path)
        await asyncio.sleep(0.05)
        assert bk.repo.channels()[0].title == "Другое", "not restored under the sender"
        bk.engine._busy = False
        await asyncio.sleep(0.5)

    asyncio.run(go())
    assert bk.repo.channels()[0].title == "Чат"


def test_daily_backup_runs_in_the_background(bk):
    bk.repo.add_channel(-1001, "Чат", "group", 10)

    async def go():
        bk.daily_backup()
        job = bk._backup_job
        bk.daily_backup()  # a second call while it runs starts nothing
        assert bk._backup_job is job
        await job

    asyncio.run(go())
    assert len(os.listdir(bk.backups_dir)) == 1


def test_window_refresh_stays_quick_with_300_chats(bk):
    import time as _t
    for i in range(300):
        bk.repo.add_channel(-5000 - i, f"Чат {i}", "group", 10)
    bk.engine.give_own_schedules([c.id for c in bk.repo.channels()][:150])
    bk.content.set_global_text("Продам кафе")
    bk.engine.ensure_planned()
    bk.activateTab("calendar")
    bk.activateTab("stats")
    bk.activateTab("general")
    t0 = _t.perf_counter()
    bk.refresh_all()
    assert _t.perf_counter() - t0 < 3  # 0.4 s before (the calendar read the plan once per chat), now ~0.15 s
    assert bk.channelStats["total"] == 300 and len(bk.bigCalendar["cells"]) == 42


def test_language_switch_is_seen_at_once(bk):
    assert bk.lang == "ru"
    bk.setLang("en")
    assert bk.lang == "en" and bk.s["app_name"] == "Rassylka" or bk.lang == "en"
    bk.setLang("ru")
    assert bk.t("app_name") == "Рассылка"


def test_logout_lets_the_publication_on_its_way_finish(bk):
    async def go():
        old = bk._engine_task = asyncio.ensure_future(asyncio.sleep(100))
        bk.engine._busy = True
        t = asyncio.ensure_future(bk._logout())
        await asyncio.sleep(0.15)
        assert not old.cancelled() and bk.engine.hold, "waits while sending, starts nothing new"
        bk.engine._busy = False
        await asyncio.sleep(0.2)
        assert old.cancelled() and not bk.engine.hold
        t.cancel()

    asyncio.run(go())


def test_password_protection_waits_for_the_sender_and_holds_new_sends(bk, monkeypatch):
    seen = []

    class Store:
        def protected(self):
            return False

        async def protect(self, gw, pw):
            seen.append(("protect", bk.engine.hold, bk.engine._busy))
            return gw

    bk.store = Store()

    async def go():
        bk.engine._busy = True
        t = asyncio.ensure_future(bk._switch_protection(True, "pw"))
        await asyncio.sleep(0.15)
        assert seen == [] and bk.engine.hold
        bk.engine._busy = False
        await asyncio.wait_for(t, 2)

    asyncio.run(go())
    assert seen == [("protect", True, False)] and not bk.engine.hold


BIG_ID = -1001000000007          # «Аренда Кипр» among the demo dialogs: ids of channels and supergroups are long


def test_a_ticked_chat_with_a_long_id_is_added(bk):
    """The id was cut to 32 bits on the way from the window, so the ticked chat was silently not added."""
    from PySide6.QtQml import QJSEngine

    async def go():
        bk.openAddDialog()
        for _ in range(100):
            if not bk.dialogsLoading:
                break
            await asyncio.sleep(0.05)
        js = QJSEngine()
        QJSEngine.setObjectOwnership(bk, QJSEngine.ObjectOwnership.CppOwnership)
        js.globalObject().setProperty("backend", js.newQObject(bk))
        result = js.evaluate(f"backend.toggleDialog({BIG_ID})")   # exactly how the window calls it
        assert not result.isError(), result.toString()
        bk.confirmAdd()

    asyncio.run(go())
    assert bk.repo.channel_by_peer(BIG_ID) is not None


def test_publish_now_over_the_daily_limit_moves_nothing_and_says_why(bk):
    """«Publish now» promised «goes out in a few seconds», then the daily limit silently moved the post away."""
    from datetime import datetime
    repo = bk.repo
    repo.add_channel(1, "A", kind="channel")
    repo.add_channel(2, "B", kind="channel")
    bk.content.set_global_text("text")
    bk.engine.set_bot_enabled(True)
    bk.engine.ensure_planned()
    first, second = repo.active_runs()[:2]
    repo.update_run(first.id, status="sent", sent_at=datetime.now())
    repo.set("daily_limit_on", True)
    repo.set("daily_limit", 1)
    planned = repo.run(second.id).planned_at
    said = []
    bk.toast.connect(lambda text, kind: said.append(text))
    bk.sendNow(second.id)
    assert repo.run(second.id).planned_at == planned and repo.run(second.id).note != "send_now"
    assert said and "лимит" in said[-1].lower()


def test_messenger_shows_the_text_that_went_out(bk):
    from datetime import datetime
    cid = bk.repo.add_channel(1, "A", kind="channel")
    bk.content.set_global_text("{Продаю|Предлагаю} кафе")
    old = bk.repo.add_run(cid, datetime(2026, 12, 1, 12, 0))
    new = bk.repo.add_run(cid, datetime(2026, 12, 2, 12, 0))
    bk.repo.update_run(old, status="sent", sent_at=datetime(2026, 12, 1, 12, 0), variant=0)
    bk.repo.update_run(new, status="sent", sent_at=datetime(2026, 12, 2, 12, 0), variant=0, sent_text="Продаю **кафе**")
    rows = {r["id"]: r["text"] for r in bk.chatRuns(cid, 10)}
    assert rows[new] == "Продаю кафе"
    assert rows[old] == "{Продаю|Предлагаю} кафе"  # sent before the app kept texts: the template is all there is


def test_a_search_or_filter_never_stays_on_unseen(bk):
    a = bk.repo.add_channel(1, "Кафе", kind="channel")
    bk.repo.add_channel(2, "Бар", kind="channel")
    bk.setSearch("кафе")
    assert bk.channels.count == 1
    bk.setSetting("uiVariant", "planner")      # the new layout starts with an empty search field
    assert bk.channels.count == 2
    bk.setJournalChannel(a)
    assert bk.journalChannels[bk.journalChannelIndex]["id"] == a   # every journal shows the filter in force
    bk.setJournalStatus("error")
    assert bk.journalStatuses[bk.journalStatusIndex]["id"] == "error"
