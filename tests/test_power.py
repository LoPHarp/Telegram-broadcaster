"""The sleep blocker must not outlive the app: after a crash or a kill the computer can sleep again."""
import os
import subprocess
import sys

import pytest

from rassylka import power


@pytest.mark.skipif(sys.platform != "linux", reason="systemd only")
def test_the_blocker_waits_for_this_app_not_forever(monkeypatch):
    started = []
    monkeypatch.setattr(power.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(power.subprocess, "Popen", lambda cmd, **kw: started.append(cmd))
    power.KeepAwake().set(True)
    assert started[0][-4:] == ["tail", f"--pid={os.getpid()}", "-f", "/dev/null"]
