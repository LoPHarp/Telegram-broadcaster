"""The app's own log file: the .exe has no console, so without it nothing would be left to understand a failure.

<data folder>/logs/rassylka.log, at most 1 MB, plus 5 older files (rassylka.log.1 … .5). Telegram login data and
message texts are never written here — only what the app did and the errors.
"""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
MAX_BYTES = 1_000_000
BACKUPS = 5

log = logging.getLogger("rassylka")


def setup(log_dir: Path, level=logging.INFO) -> Path:
    """Writes the log into log_dir (and to the console when there is one). Returns the log file path."""
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / "rassylka.log"
    root = logging.getLogger()
    root.setLevel(level)
    for h in list(root.handlers):  # basicConfig or an earlier setup
        root.removeHandler(h)
    fmt = logging.Formatter(FORMAT)
    try:
        fh = RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8", delay=True)
        fh.setFormatter(fmt)
        root.addHandler(fh)
    except OSError:
        pass  # a read-only folder must not stop the app
    if sys.stderr is not None:  # a windowed .exe has no console at all
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        root.addHandler(sh)
    # Telethon is very talkative at INFO (every reconnect); its warnings and errors are enough
    logging.getLogger("telethon").setLevel(logging.WARNING)
    sys.excepthook = _excepthook
    return path


def _excepthook(kind, value, tb):
    if issubclass(kind, KeyboardInterrupt):
        sys.__excepthook__(kind, value, tb)
        return
    log.critical("uncaught exception", exc_info=(kind, value, tb))


def asyncio_handler(loop, context):
    """Errors of asyncio tasks nobody awaited — they would vanish silently otherwise."""
    exc = context.get("exception")
    msg = context.get("message") or "asyncio error"
    if exc is not None:
        log.error("%s", msg, exc_info=(type(exc), exc, exc.__traceback__))
    else:
        log.error("%s: %s", msg, {k: v for k, v in context.items() if k != "message"})


def qt_handler(mode, context, message):
    """Qt and QML warnings (binding errors and the like) into the same log."""
    from PySide6.QtCore import QtMsgType
    lvl = {QtMsgType.QtDebugMsg: logging.DEBUG, QtMsgType.QtInfoMsg: logging.INFO,
           QtMsgType.QtWarningMsg: logging.WARNING, QtMsgType.QtCriticalMsg: logging.ERROR,
           QtMsgType.QtFatalMsg: logging.CRITICAL}.get(mode, logging.WARNING)
    where = f" ({context.file}:{context.line})" if getattr(context, "file", None) else ""
    logging.getLogger("qt").log(lvl, "%s%s", message, where)
