"""A busy invented account for the pictures and the video: fourteen chats, a full month, history with views.

Used by tools/film.py; --demo itself stays small. Nothing here talks to Telegram.
"""
import random
from datetime import datetime, timedelta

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
    "ru": "🔥 **{Продаю|Продам|Передам} готовое кафе в Лимассоле**\n\n{Терраса у моря|Терраса на 40 мест}, постоянные гости и "
          "обученный персонал. {Хороший|Отличный} вариант для инвестиций.\n\nПодробности в личных сообщениях.",
    "en": "🔥 **{Selling|For sale:|Handing over} a ready café in Limassol**\n\n{A seaside terrace|A terrace for 40 guests}, regular "
          "customers and a trained team. {A good|An excellent} choice for investors.\n\nDetails in direct messages.",
}


def fill(app, lang: str = "ru") -> dict[str, int]:
    """Adds the chats, the history of twelve weeks and the plan of a month to the running --demo. {title: chat id}"""
    b, repo, rnd = app.backend, app.repo, random.Random(5)
    now = datetime.now().replace(second=0, microsecond=0)
    app.content.set_global_text(TEXT[lang])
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
                repo.update_run(rid, sent_at=t, variant=rnd.randint(0, 1), views=views, tg_message_ids=[1000 + rid])
    for r in repo.active_runs():
        repo.ex("DELETE FROM run WHERE id=?", r.id)
    for k, c in enumerate(chans):
        for week in range(5):
            t = now + timedelta(days=1 + (k * 2) % 7 + week * 7)
            repo.add_run(c.id, t.replace(hour=9 + (k * 3 + week) % 11, minute=(k * 13 + week * 7) % 60))
    b.refresh_all()
    return {c.title: c.id for c in repo.channels()}
