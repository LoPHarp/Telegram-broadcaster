"""Only one copy of the app per data folder.

Two copies (autostart plus a double click on the icon, or two clicks in a row) would both post every publication —
a duplicate in every chat — and fight over the Telegram session file. The second copy asks the first one to show
its window and quits.

Two guards: a lock file in the data folder (holds even when both copies start at the same moment, before either
listens; a crashed copy's lock is recognised as stale by its process id) and a local socket to wake the first copy.
"""
from __future__ import annotations

import getpass
import hashlib
import logging

import time

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

log = logging.getLogger(__name__)


def key_for(data_dir: str) -> str:
    try:
        user = getpass.getuser()
    except Exception:
        user = ""
    return "rassylka-" + hashlib.sha1(f"{user}|{data_dir}".encode("utf-8")).hexdigest()[:16]


class SingleInstance(QObject):
    activated = Signal()  # another copy was started: show the window

    def __init__(self, key: str, lock_path: str | None = None, parent=None):
        super().__init__(parent)
        self.key = key
        self.server = None
        self.lock = None
        if self._knock(500):
            self.primary = False
            return
        if lock_path:
            self.lock = QLockFile(lock_path)
            self.lock.setStaleLockTime(0)  # stale only when its process is gone, however long the app has run
            if not self.lock.tryLock(0):
                # another copy is starting right now and does not listen yet: wake it a moment later
                log.info("another copy holds %s", lock_path)
                deadline = time.monotonic() + 3
                while time.monotonic() < deadline and not self._knock(200):
                    time.sleep(0.1)
                self.lock = None
                self.primary = False
                return
        self.primary = True
        QLocalServer.removeServer(key)  # a socket file left over by a crash (Linux/macOS)
        self.server = QLocalServer(self)
        if not self.server.listen(key):
            log.warning("single-instance guard not available: %s", self.server.errorString())
            return
        self.server.newConnection.connect(self._on_connection)

    def _knock(self, wait_ms: int) -> bool:
        """Asks a running copy to show its window. True when one answered."""
        sock = QLocalSocket()
        sock.connectToServer(self.key)
        if not sock.waitForConnected(wait_ms):
            return False
        sock.write(b"show\n")
        sock.flush()
        sock.waitForBytesWritten(500)
        sock.disconnectFromServer()
        return True

    def _on_connection(self):
        """The knock itself is the request. Its text is not waited for: on Windows it is lost when the second copy
        quits before it is read."""
        while self.server.hasPendingConnections():
            conn = self.server.nextPendingConnection()
            conn.disconnected.connect(conn.deleteLater)
            log.info("another copy was started: showing the window")
            self.activated.emit()

    def close(self):
        if self.server:
            self.server.close()
        if self.lock:
            self.lock.unlock()
