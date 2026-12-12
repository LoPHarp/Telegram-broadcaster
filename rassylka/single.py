"""Only one copy of the app per data folder.

Two copies (autostart plus a double click on the icon, or two clicks in a row) would both post every publication —
a duplicate in every chat — and fight over the Telegram session file. The second copy asks the first one to show
its window and quits.
"""
from __future__ import annotations

import getpass
import hashlib
import logging

from PySide6.QtCore import QObject, Signal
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

    def __init__(self, key: str, parent=None):
        super().__init__(parent)
        self.key = key
        self.server = None
        sock = QLocalSocket()
        sock.connectToServer(key)
        if sock.waitForConnected(500):
            sock.write(b"show\n")
            sock.flush()
            sock.waitForBytesWritten(500)
            sock.disconnectFromServer()
            self.primary = False
            return
        self.primary = True
        QLocalServer.removeServer(key)  # a socket file left over by a crash (Linux/macOS)
        self.server = QLocalServer(self)
        if not self.server.listen(key):
            log.warning("single-instance guard not available: %s", self.server.errorString())
            return
        self.server.newConnection.connect(self._on_connection)

    def _on_connection(self):
        while self.server.hasPendingConnections():
            conn = self.server.nextPendingConnection()
            conn.readyRead.connect(lambda c=conn: self._on_message(c))
            conn.disconnected.connect(conn.deleteLater)

    def _on_message(self, conn):
        if b"show" in bytes(conn.readAll()):
            log.info("another copy was started: showing the window")
            self.activated.emit()

    def close(self):
        if self.server:
            self.server.close()
