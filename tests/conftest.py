import random
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rassylka.content import Content  # noqa: E402
from rassylka.db import Repo  # noqa: E402
from rassylka.engine import Engine  # noqa: E402
from rassylka.gateway.fake import FakeGateway  # noqa: E402


class Clock:
    def __init__(self, t: datetime):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture
def repo():
    return Repo(":memory:")


@pytest.fixture
def content(repo, tmp_path):
    return Content(repo, str(tmp_path / "files"))


@pytest.fixture
def clock():
    # Monday 2026-12-07 09:00
    return Clock(datetime(2026, 12, 7, 9, 0))


@pytest.fixture
def gw():
    return FakeGateway(authorized=True, login_delay=0)


@pytest.fixture
def engine(repo, content, gw, clock):
    return Engine(repo, content, gw, now=clock, rng=random.Random(1234))


def add_channels(repo, n):
    return [repo.add_channel(-100100 - i, f"Чат {i}", "group", 100) for i in range(n)]


@pytest.fixture
def make_file(tmp_path):
    def mk(name, size=10):
        p = tmp_path / "src" / name
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(b"x" * size)
        return str(p)
    return mk
