import stat
import sys

import pytest

from rassylka.paths import data_dir


@pytest.mark.skipif(sys.platform == "win32", reason="folder rights of %APPDATA% are the system's")
def test_only_the_user_can_open_the_data_folder(tmp_path, monkeypatch):
    d = tmp_path / "data"
    d.mkdir(mode=0o775)
    monkeypatch.setenv("RASSYLKA_DATA_DIR", str(d))
    assert stat.S_IMODE(data_dir().stat().st_mode) == 0o700
