"""Keep the computer from sleeping on idle while posting is on (п.3.4). Display may still turn off."""
import logging
import os
import shutil
import subprocess
import sys

log = logging.getLogger(__name__)

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


class KeepAwake:
    def __init__(self):
        self.active = False
        self._proc = None

    def set(self, on: bool):
        if on == self.active:
            return
        try:
            if sys.platform == "win32":
                import ctypes
                flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0)
                ctypes.windll.kernel32.SetThreadExecutionState(flags)
            elif on:
                exe = shutil.which("systemd-inhibit")
                if exe:
                    self._proc = subprocess.Popen(
                        [exe, "--what=idle:sleep", "--who=Rassylka", "--why=Scheduled Telegram posts",
                         "--mode=block", "tail", f"--pid={os.getpid()}", "-f", "/dev/null"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                else:
                    log.warning("systemd-inhibit not found; cannot keep the system awake")
            else:
                if self._proc:
                    self._proc.terminate()
                    self._proc = None
            self.active = on
        except Exception:
            log.exception("keep-awake failed")

    def release(self):
        self.set(False)
