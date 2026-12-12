"""Long simulated runs of the scheduler on the fake Telegram, with a report (see tests/sim.py for what happens
and what is checked).

    python tools/stress.py                         # 300 chats × 14 days, seeds 1..3
    python tools/stress.py --chats 500 --days 30 --seeds 1 2 3 --crash 0.03 --ui 0.1
    python tools/stress.py --markdown docs/stress.md   # also write the report as a Markdown table

Exit code 1 when any invariant was broken or an error was logged.
"""
import argparse
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.sim import Params, simulate  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--chats", type=int, default=300)
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    for name, default in (("outage", 0.03), ("flood", 0.03), ("crash", 0.01), ("ui", 0.05), ("sleep", 0.002),
                          ("own_share", 0.5)):
        ap.add_argument(f"--{name.replace('_', '-')}", type=float, default=default)
    ap.add_argument("--daily-limit", type=int, default=0)
    ap.add_argument("--missed-policy", default="nearest", choices=["nearest", "asap", "skip"])
    ap.add_argument("--markdown", help="append the results as a Markdown table to this file")
    a = ap.parse_args(argv)
    rows, bad = [], False
    for seed in a.seeds:
        p = Params(chats=a.chats, days=a.days, seed=seed, outage=a.outage, flood=a.flood, crash=a.crash, ui=a.ui,
                   sleep=a.sleep, own_share=a.own_share, daily_limit=a.daily_limit, missed_policy=a.missed_policy)
        with tempfile.TemporaryDirectory(prefix="rassylka-stress-") as d:
            rep = simulate(p, d)
        print(f"=== seed {seed}: {a.chats} chats × {a.days} days")
        print(rep.text())
        bad |= bool(rep.violations or rep.log_errors)
        rows.append((seed, rep))
    if a.markdown:
        with open(a.markdown, "a", encoding="utf-8") as f:
            days = "день" if a.days % 10 == 1 and a.days % 100 != 11 else (
                "дня" if 2 <= a.days % 10 <= 4 and not 12 <= a.days % 100 <= 14 else "дней")
            f.write(f"\n### {a.chats} чатов × {a.days} {days} (политика пропущенных: {a.missed_policy}"
                    f"{f', дневной лимит {a.daily_limit}' if a.daily_limit else ''}; обрывы связи {a.outage:.0%}, "
                    f"FloodWait {a.flood:.0%}, падения {a.crash:.0%}, действия во время отправки {a.ui:.0%} "
                    f"отправок)\n\n")
            f.write("| прогон | сообщений в Telegram | публикаций ушло | ошибок | пропущено | перезапусков | снов |"
                    " обрывов | FloodWait | самый долгий шаг | нарушений |\n"
                    "|---|---|---|---|---|---|---|---|---|---|---|\n")
            for seed, r in rows:
                f.write(f"| {seed} | {r.sends} | {r.statuses.get('sent', 0)} | {r.statuses.get('error', 0)} | "
                        f"{r.statuses.get('skipped', 0)} | {r.restarts} | {r.sleeps} | {r.outages} | {r.floods} | "
                        f"{r.max_step_ms:.0f} мс | {len(r.violations) + len(r.log_errors)} |\n")
    return 1 if bad else 0


if __name__ == "__main__":
    os.environ.setdefault("PYTHONHASHSEED", "0")
    sys.exit(main())
