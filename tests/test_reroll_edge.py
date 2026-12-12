"""The dice when the schedule has no window left (only past days picked in the calendar): nothing breaks, the old
plan stays as it is."""
from datetime import date, datetime, time

import pytest

from rassylka.db import dt_parse
from rassylka.schedule import Schedule
from tests.conftest import add_channels


@pytest.mark.parametrize("own", [False, True])
def test_reroll_with_no_future_window_keeps_the_plan(engine, repo, content, clock, own):
    ids = add_channels(repo, 2)
    content.set_global_text("Продам кафе")
    day = date(2026, 12, 10)
    s = Schedule(cycle_start=date(2026, 12, 7), day_mode="dates", dates=frozenset({day}),
                 time_mode="random_range", time_from=time(14, 0), time_to=time(16, 0))
    clock.t = datetime(2026, 12, 10, 9, 0)
    engine.set_schedule(ids[0] if own else None, s)
    engine.ensure_planned()
    before = {r.id: r.planned_at for r in repo.active_runs()}
    assert before and all(dt_parse(p).date() == day for p in before.values())
    clock.t = datetime(2026, 12, 10, 16, 30)  # the only picked day is over, the posts are not sent yet
    engine.reroll(ids[0] if own else None)
    engine.reroll(ids[0] if own else None, "time")
    engine.reroll(ids[0] if own else None, "day")
    assert {r.id: r.planned_at for r in repo.active_runs()} == before
