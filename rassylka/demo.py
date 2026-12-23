"""Demo data for --demo: chats, texts, pictures, history with every status."""
from __future__ import annotations

import os
import random
from datetime import datetime, timedelta

from . import errors
from .content import Content
from .db import Repo
from .gateway.fake import DEMO_DIALOGS, FakeGateway

GLOBAL_TEXT = ("🔥 **Продам готовый бизнес на Кипре** — уютное кафе в Лимассоле! Полностью оборудовано, есть клиенты, "
               "укомплектованный штат. Выгодное предложение для инвесторов. Срочно. Все подробности в ЛС…")
JOB_TEXT = ("🔥 Требуются сотрудники на постоянную работу в Лимассоле! Ищем активных и целеустремленных людей в "
            "дружную команду. Опыт работы желателен… Гибкий график, достойная оплата труда. "
            "Пишите нам прямо сейчас в [Telegram](https://t.me/)!")
GLOBAL_TEXT_2 = ("🔥 **{Продаю|Продам} действующее кафе в Лимассоле** — {оборудование|всё оборудование}, постоянные "
                 "гости и обученный персонал. {Хороший|Отличный} вариант для инвестиций. Подробности — в личных сообщениях.")
SERVICE_TEXT = "Ремонт техники в Ларнаке — быстро и с гарантией. __Выезд на дом бесплатно.__"


def _picture(path: str, seed: int):
    from PIL import Image, ImageDraw, ImageFilter
    rnd = random.Random(seed)
    w, h = 960, 720
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    sky_top = (70 + rnd.randint(0, 40), 140 + rnd.randint(0, 40), 210)
    sky_bot = (230, 200 + rnd.randint(0, 30), 170)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(sky_top, sky_bot)))
    d.ellipse([w * 0.7, h * 0.12, w * 0.7 + 110, h * 0.12 + 110], fill=(255, 236, 190))
    d.rectangle([0, h * 0.62, w, h], fill=(40 + rnd.randint(0, 30), 120 + rnd.randint(0, 40), 160))
    for i in range(5):
        x = rnd.randint(0, w - 260)
        bh = rnd.randint(150, 300)
        d.rectangle([x, h * 0.62 - bh, x + rnd.randint(120, 260), h * 0.62], fill=(240, 236, 228))
        for wx in range(x + 15, x + 110, 34):
            d.rectangle([wx, h * 0.62 - bh + 30, wx + 18, h * 0.62 - bh + 70], fill=(60, 90, 120))
    for i in range(4):
        x = rnd.randint(0, w)
        d.line([(x, h * 0.62), (x + 10, h * 0.3)], fill=(90, 70, 50), width=10)
        d.ellipse([x - 60, h * 0.22, x + 80, h * 0.36], fill=(60, 130 + rnd.randint(0, 40), 70))
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    img.save(path, "JPEG", quality=85)


def seed(repo: Repo, content: Content, demo_dir: str, gw: FakeGateway):
    src = os.path.join(demo_dir, "src")
    os.makedirs(src, exist_ok=True)
    pics = []
    for i, name in enumerate(("cafe_terrace.jpg", "cafe_hall.jpg", "cafe_garden.jpg")):
        p = os.path.join(src, name)
        _picture(p, i + 3)
        pics.append(p)
    pdf = os.path.join(src, "Прайс-лист.pdf")
    with open(pdf, "wb") as f:
        f.write(b"%PDF-1.4\n% demo\n" + b"0" * 180_000)

    ids = {}
    for peer, title, kind, members, can, _ in DEMO_DIALOGS[:6]:
        ids[title] = repo.add_channel(peer, title, kind, members)
    content.set_global_text(GLOBAL_TEXT)
    content.add_variant(None)
    content.set_variant(None, 1, GLOBAL_TEXT_2)
    for p in pics:
        content.add_file(None, p)

    # detailed-mode data (kept in simple mode, used in detailed)
    job = ids["Работа Лимассол"]
    content.edit_channel_text(job, JOB_TEXT)
    content.set_channel_caption_mode(job, False)
    content.remove_file(job, repo.attachments("global", 0)[2].id)
    content.edit_channel_text(ids["Услуги Ларнака"], SERVICE_TEXT)
    content.add_file(ids["Услуги Ларнака"], pdf)
    repo.update_channel(ids["Работа Лимассол"], delete_previous=1)
    for t in ("Услуги Ларнака", "Русские на Кипре"):
        repo.update_channel(ids[t], enabled=0)

    # a few saved templates (Правка → Шаблоны объявлений)
    content.save_template("Кафе: летняя терраса", None, 0)
    content.save_template("Вакансия: официант", job, 0)
    content.save_template("Услуги: прайс-лист", ids["Услуги Ларнака"], 0)

    now = datetime.now().replace(second=0, microsecond=0)
    last_fri = (now - timedelta(days=(now.weekday() - 4) % 7 or 7)).replace(hour=14, minute=0)
    last_sat = last_fri + timedelta(days=1)

    def sent(title, t, late=False, note=None, views=None, variant=0):
        rid = repo.add_run(ids[title], t, "sent", original=(t - timedelta(hours=5)) if late else None)
        repo.update_run(rid, sent_at=t, tg_message_ids=[100 + rid], note=note, views=views, variant=variant,
                        link=f"https://t.me/c/{str(abs(DEMO_DIALOGS[0][0]))[3:]}/{100 + rid}")
        repo.update_channel(ids[title], last_variant=variant)

    # ~10 weeks of earlier history, so «Статистика» and the journal look lived-in (same rng → same demo every time)
    rnd = random.Random(12)
    plan = {"Объявления Кипр": (0, 14, (800, 1300)), "Работа Лимассол": (0, 15, None), "Мой канал": (1, 14, (20, 70)),
            "Русские на Кипре": (1, 15, None), "Услуги Ларнака": (-2, 17, None), "Барахолка Пафос": (1, 15, None)}
    for week in range(2, 12):
        for title, (shift, hour, views) in plan.items():
            if rnd.random() < 0.12 or (title == "Услуги Ларнака" and week < 4):
                continue  # a missed week here and there; «Услуги» stopped earlier
            t = (last_fri - timedelta(days=7 * week - shift)).replace(hour=hour + rnd.randint(-4, 3), minute=rnd.randint(0, 59))
            if title == "Барахолка Пафос" and week == 6:
                rid = repo.add_run(ids[title], t, "error")
                repo.update_run(rid, error="slow_mode", error_arg=600)
                continue
            if title == "Работа Лимассол" and week == 8:
                rid = repo.add_run(ids[title], t, "error")
                repo.update_run(rid, error="network")
                continue
            sent(title, t, late=rnd.random() < 0.08, views=rnd.randint(*views) if views else None, variant=week % 2)

    sent("Объявления Кипр", last_fri + timedelta(minutes=42), views=1184, variant=1)
    sent("Работа Лимассол", last_fri + timedelta(minutes=47))
    sent("Мой канал", last_sat + timedelta(minutes=53), late=True, views=41)
    sent("Русские на Кипре", last_sat + timedelta(minutes=58), variant=1)
    # «Барахолка Пафос» refused twice in a row → switched off automatically, the notice explains why
    detail = "You can't write in this chat (caused by SendMessageRequest)"
    for t in (last_sat - timedelta(days=7, minutes=-64), last_sat + timedelta(hours=1, minutes=4)):
        rid = repo.add_run(ids["Барахолка Пафос"], t, "error")
        repo.update_run(rid, error="write_forbidden", error_detail=detail)
    repo.update_channel(ids["Барахолка Пафос"], last_status="error", last_error="write_forbidden", enabled=0,
                        fail_streak=2, disabled_reason="write_forbidden",
                        disabled_at=(now - timedelta(minutes=30)).isoformat())
    rid = repo.add_run(ids["Услуги Ларнака"], last_fri - timedelta(days=2, hours=-3), "skipped")
    repo.update_run(rid, note="missed")

    # what went out each time, with the substitutions picked
    picks = random.Random(7)
    for r in repo.runs(statuses=("sent",)):
        repo.update_run(r.id, sent_text=content.post_for_send(r.channel_id, picks, r.variant)[0].text)

    # a publication in ~2 minutes so the live journal update can be watched
    repo.add_run(ids["Мой канал"], now + timedelta(minutes=2))
    gw.permanent[DEMO_DIALOGS[2][0]] = errors.WriteForbidden()
    gw.send_delay = 0.8
    return ids
