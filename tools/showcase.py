"""A busy invented account for the pictures and the video: fourteen chats, a full month, history with views.

Used by tools/film.py and tools/readme_shots.py; --demo itself stays small. Nothing here talks to Telegram.
To look around in it:  python tools/showcase.py [ru|en]
"""
import random
from datetime import datetime, timedelta
from datetime import time as dtime

CHATS = {
    "ru": [("Недвижимость Лимассол", "group", 8420), ("Бизнес на Кипре", "channel", 12800),
           ("Аренда Пафос", "group", 5310), ("Инвестиции и стартапы", "channel", 9400), ("Кафе и рестораны", "group", 3120),
           ("Ларнака Объявления", "group", 6900), ("Никосия Маркет", "group", 4480), ("Предприниматели КИПР", "channel", 7650)],
    "en": [("Limassol Property", "group", 8420), ("Business in Cyprus", "channel", 12800),
           ("Paphos Rentals", "group", 5310), ("Startups & Investors", "channel", 9400), ("Cafés & Restaurants", "group", 3120),
           ("Larnaca Classifieds", "group", 6900), ("Nicosia Market", "group", 4480), ("Cyprus Founders", "channel", 7650)],
}
RENAME = {"Объявления Кипр": "Cyprus Ads", "Работа Лимассол": "Jobs Limassol", "Мой канал": "My channel",
          "Русские на Кипре": "Expats in Cyprus", "Услуги Ларнака": "Larnaca Services", "Барахолка Пафос": "Paphos Flea Market"}
TEXT = {
    "ru": ("🔥 **{Продаю|Продам|Передам} готовое кафе в Лимассоле**\n\n{Терраса у моря|Терраса на 40 мест}, постоянные гости и "
           "обученный персонал. {Хороший|Отличный} вариант для инвестиций.\n\nПодробности в личных сообщениях.",
           "☕️ **Кафе с террасой ищет нового хозяина**\n\n{Лимассол, первая линия|Лимассол, у набережной}. Работает каждый день, "
           "всё оборудование остаётся.\n\n{Пишите|Напишите мне}, пришлю цифры и фото.",
           "🌴 **Требуются бариста и официанты в Лимассоле**\n\n{Гибкий график|Удобный график}, дружная команда, обучение за наш счёт.",
           "🔧 Ремонт кофемашин в Ларнаке, {быстро|в день обращения} и с гарантией."),
    "en": ("🔥 **{Selling|For sale:|Handing over} a ready café in Limassol**\n\n{A seaside terrace|A terrace for 40 guests}, regular "
           "customers and a trained team. {A good|An excellent} choice for investors.\n\nDetails in direct messages.",
           "☕️ **A café with a terrace is looking for a new owner**\n\n{Limassol, first line|Limassol, by the promenade}. Open every day, "
           "all the equipment stays.\n\n{Write to me|Send me a message} for the figures and photos.",
           "🌴 **Baristas and waiters wanted in Limassol**\n\n{Flexible|Convenient} hours, a friendly team, paid training.",
           "🔧 Coffee machine repairs in Larnaca, {fast|same day} and with a guarantee."),
}


def fill(app, lang: str = "ru") -> dict[str, int]:
    """Adds the chats, the history of twelve weeks and the plan of a month to the running --demo. {title: chat id}"""
    b, repo, rnd = app.backend, app.repo, random.Random(5)
    now = datetime.now().replace(second=0, microsecond=0)
    ids = {c.title: c.id for c in repo.channels()}
    app.content.set_global_text(TEXT[lang][0])
    app.content.set_variant(None, 1, TEXT[lang][1])
    app.content.edit_channel_text(ids["Работа Лимассол"], TEXT[lang][2])
    app.content.edit_channel_text(ids["Услуги Ларнака"], TEXT[lang][3])
    if lang == "en":
        for c in repo.channels():
            repo.ex("UPDATE channel SET title=? WHERE id=?", RENAME.get(c.title, c.title), c.id)
    for i, (title, kind, members) in enumerate(CHATS[lang]):
        repo.add_channel(-1009000000100 - i * 8, title, kind, members)
    for c in repo.channels():
        repo.update_channel(c.id, enabled=1, disabled_reason=None, disabled_at=None, last_status=None, last_error=None, fail_streak=0)
    chans = repo.channels()
    for day in range(1, 85):
        d = now - timedelta(days=day)
        for c in rnd.sample(chans, rnd.choice((2, 3, 3, 4, 5) if d.weekday() < 5 else (0, 1, 2))):
            t = d.replace(hour=rnd.choice((10, 11, 12, 13, 14, 14, 14, 15, 16, 17, 18, 18, 19)), minute=rnd.randint(0, 59))
            bad = rnd.random() < 0.025
            rid = repo.add_run(c.id, t, "error" if bad else "sent")
            if bad:
                repo.update_run(rid, error="network")
            else:
                views = int(c.members * rnd.uniform(0.11, 0.14) * (1.4 - day / 110)) if c.kind == "channel" else None
                variant = rnd.randint(0, 1)
                text = app.content.post_for_send(c.id, rnd, variant)[0].text      # with the substitutions picked
                repo.update_run(rid, sent_at=t, variant=variant, views=views, tg_message_ids=[1000 + rid], sent_text=text)
    sid, sch = app.engine.global_schedule()
    sch = sch.copy()
    sch.weekdays, sch.time_from, sch.time_to = [0, 1, 2, 3, 4, 5, 6], dtime(10, 0), dtime(18, 0)
    app.engine.set_schedule(None, sch)
    plan(app)
    app.gw.permanent.clear()
    repo.mark_errors_seen()
    b.refresh_all()
    return {c.title: c.id for c in repo.channels()}


def plan(app, heap: bool = False):
    """The posts ahead: five weeks, evenly; `heap`: every chat once, all of them within two days."""
    repo, now = app.repo, datetime.now().replace(second=0, microsecond=0)
    for r in repo.active_runs():
        repo.ex("DELETE FROM run WHERE id=?", r.id)
    for k, c in enumerate(repo.channels()):
        for week in range(1 if heap else 5):
            day = 1 + k % 2 if heap else 1 + (k * 2) % 7 + week * 7
            repo.add_run(c.id, (now + timedelta(days=day)).replace(hour=9 + (k * 3 + week) % 11, minute=(k * 13 + week * 7) % 60))
    app.backend.refresh_all()


def main():
    import asyncio
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from rassylka.app import App
    lang = sys.argv[1] if len(sys.argv) > 1 else "ru"
    app = App(["--demo", "--demo-instant"])

    async def later():
        while app.backend.screen != "main":
            await asyncio.sleep(0.1)
        app.backend.setLang(lang)
        app.backend.setSetting("uiVariant", "classic")
        fill(app, lang)

    with app.loop:
        app.loop.create_task(app.backend.start())
        app.loop.create_task(later())
        app.loop.run_forever()
        app.shutdown()


if __name__ == "__main__":
    main()
