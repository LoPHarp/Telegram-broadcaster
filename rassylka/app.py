from __future__ import annotations

import argparse
import asyncio
import io
import logging
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
# Linux: «open file» windows come from the desktop itself (KDE / GNOME) through the xdg portal,
# not Qt's own window. Windows uses its own dialog anyway. Without a portal Qt falls back to its dialog.
if sys.platform.startswith("linux") and not os.environ.get("QT_QPA_PLATFORMTHEME"):
    os.environ["QT_QPA_PLATFORMTHEME"] = "xdgdesktopportal"

from PySide6.QtCore import QEvent, QObject, Property, Qt, QUrl, Signal  # noqa: E402
from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon, QImage  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickImageProvider, QQuickWindow, QSGRendererInterface  # noqa: E402
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon  # noqa: E402

from .content import Content  # noqa: E402
from .db import Repo  # noqa: E402
from .engine import Engine  # noqa: E402
from .paths import data_dir, resource_dir  # noqa: E402
from .strings import tr  # noqa: E402
from .ui.backend import Backend  # noqa: E402

log = logging.getLogger("rassylka")


class QrProvider(QQuickImageProvider):
    def __init__(self, backend: Backend):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.backend = backend

    def requestImage(self, id_, size, requested):
        import qrcode
        url = self.backend.qr_url() or "about:blank"
        qr = qrcode.QRCode(border=1, box_size=12, error_correction=qrcode.constants.ERROR_CORRECT_M)
        qr.add_data(url)
        qr.make(fit=True)
        buf = io.BytesIO()
        qr.make_image(fill_color="black", back_color="white").save(buf, "PNG")
        img = QImage.fromData(buf.getvalue(), "PNG")
        if size is not None:
            try:
                size.setWidth(img.width())
                size.setHeight(img.height())
            except AttributeError:
                pass
        return img


class Env(QObject):
    """Static facts about the environment for QML."""
    changed = Signal()

    def __init__(self, tray: bool, auto_simple: bool, parent=None):
        super().__init__(parent)
        self._tray = tray
        self._auto_simple = auto_simple
        self._software = False

    def set_software(self, on: bool):
        if on != self._software:
            self._software = on
            self.changed.emit()

    @Property(bool, notify=changed)
    def software(self):
        """Qt Quick runs on the software renderer: no shader effects at all."""
        return self._software

    @Property(bool, notify=changed)
    def trayAvailable(self):
        return self._tray

    @Property(bool, notify=changed)
    def autoSimpleAnimations(self):
        return self._auto_simple or self._software

    @Property(str, constant=True)
    def fontFamily(self):
        fams = set(QFontDatabase.families())
        for f in ("Inter", "Manrope", "Segoe UI", "Noto Sans", "Ubuntu", "DejaVu Sans"):
            if f in fams:
                return f
        return QGuiApplication.font().family()

    @Property(str, constant=True)
    def monoFamily(self):
        fams = set(QFontDatabase.families())
        for f in ("JetBrains Mono", "Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono"):
            if f in fams:
                return f
        return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()


def _reduce_motion() -> bool:
    try:
        if sys.platform == "win32":
            import ctypes
            val = ctypes.c_bool(True)
            ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(val), 0)  # SPI_GETCLIENTAREAANIMATION
            return not val.value
        import subprocess
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"],
                             capture_output=True, text=True, timeout=2)
        return out.stdout.strip() == "false"
    except Exception:
        return False


def parse_args(argv):
    p = argparse.ArgumentParser(prog="rassylka")
    p.add_argument("--demo", action="store_true", help="run on fake Telegram data")
    p.add_argument("--minimized", action="store_true", help="start hidden in the tray")
    p.add_argument("--demo-password", action="store_true", help="demo: ask for a cloud password (demo)")
    p.add_argument("--demo-instant", action="store_true", help="demo: skip the QR screen")
    return p.parse_args(argv)


def _load_env():
    """Every .env found is read; a key set in an earlier one wins (the first one used to hide all others, so
    keys saved from the login screen into the data folder were ignored when an empty .env lay next to the exe)."""
    try:
        from dotenv import load_dotenv
        for cand in (Path.cwd() / ".env", Path(sys.executable).parent / ".env", data_dir() / ".env",
                     Path(__file__).resolve().parents[1] / ".env"):
            if cand.exists():
                load_dotenv(cand, override=False)
    except ImportError:
        pass


def save_api_keys(folder: str, api_id: str, api_hash: str) -> str:
    """Writes TG_API_ID / TG_API_HASH into <folder>/.env, keeping its other lines. Returns the file path."""
    path = Path(folder) / ".env"
    lines = []
    if path.exists():
        lines = [ln for ln in path.read_text(encoding="utf-8").splitlines()
                 if not ln.strip().startswith(("TG_API_ID", "TG_API_HASH"))]
    lines += [f"TG_API_ID={api_id}", f"TG_API_HASH={api_hash}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)


def make_icon() -> QIcon:
    p = resource_dir() / "assets" / "icon.png"
    return QIcon(str(p)) if p.exists() else QIcon()



class _ZoomWheel(QObject):
    """Ctrl + mouse wheel changes the interface scale (touchpads send small steps: they are summed up)."""

    def __init__(self, backend):
        super().__init__()
        self.backend, self.acc = backend, 0

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Wheel and ev.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.acc += ev.angleDelta().y()
            if abs(self.acc) >= 120:
                self.backend.zoomStep(1 if self.acc > 0 else -1)
                self.acc = 0
            return True
        return False

class App:
    def __init__(self, argv=None):
        self.args = parse_args(argv if argv is not None else sys.argv[1:])
        from . import logs
        # the demo folder is wiped on every start, so its log lives next to it
        self.log_path = logs.setup(data_dir() / ("demo-logs" if self.args.demo else "logs"))
        log.info("start %s, Python %s, %s", "demo" if self.args.demo else "", sys.version.split()[0], sys.platform)
        from PySide6.QtCore import qInstallMessageHandler
        qInstallMessageHandler(logs.qt_handler)
        QApplication.setApplicationName("Rassylka")
        QApplication.setOrganizationName("Rassylka")
        from . import __version__
        QApplication.setApplicationVersion(__version__)
        # Linux: the taskbar tells programs apart by this name (and takes the picture from <name>.desktop); without it
        # every program started as «python run.py» falls under one button
        QGuiApplication.setDesktopFileName("rassylka-demo" if self.args.demo else "rassylka")
        self.qapp = QApplication.instance() or QApplication(sys.argv[:1])
        self.qapp.setQuitOnLastWindowClosed(False)
        from .single import SingleInstance, key_for
        work_dir = data_dir() / "demo" if self.args.demo else data_dir()
        data_dir().mkdir(parents=True, exist_ok=True)
        # the lock lies next to the work folder (the demo wipes its folder on every start)
        lock = data_dir() / ("demo.lock" if self.args.demo else "rassylka.lock")
        self.single = SingleInstance(key_for(str(work_dir.resolve())), str(lock))
        if not self.single.primary:
            # the app is already running (in the tray): it shows its window, this copy quits
            log.info("already running: asked the running copy to show its window")
            logging.shutdown()
            sys.exit(0)
        self.qapp.setWindowIcon(make_icon())
        fonts = resource_dir() / "assets" / "fonts"
        if fonts.is_dir():
            for f in fonts.glob("*.[ot]tf"):
                QFontDatabase.addApplicationFont(str(f))
        import qasync
        self.loop = qasync.QEventLoop(self.qapp)
        asyncio.set_event_loop(self.loop)
        self.loop.set_exception_handler(logs.asyncio_handler)
        self._build()

    def _build(self):
        a = self.args
        base = data_dir()
        if a.demo:
            d = base / "demo"
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True)
        else:
            d = base
        self.dir = str(d)
        self.repo = Repo(str(d / "rassylka.db"))
        self.content = Content(self.repo, str(d / "files"))
        api_ok = True
        from .session_store import SessionStore
        if a.demo:
            from .gateway.fake import FakeGateway
            self.gw = FakeGateway(require_password=a.demo_password, authorized=a.demo_instant, login_delay=3.0)
            from . import demo
            demo.seed(self.repo, self.content, self.dir, self.gw)
            store = SessionStore(self.dir, lambda _s: self.gw)
        else:
            _load_env()
            api_id, api_hash = os.environ.get("TG_API_ID"), os.environ.get("TG_API_HASH")
            if api_id and api_hash and api_id.isdigit():
                self.gw, store = self.telegram(int(api_id), api_hash)
            else:
                from .gateway.fake import FakeGateway
                self.gw = FakeGateway(login_delay=None)
                store = None
                api_ok = False
        self.engine = Engine(self.repo, self.content, self.gw)
        self.backend = Backend(self.repo, self.content, self.engine, self.gw, self.dir, demo=a.demo, api_ok=api_ok,
                               store=store)
        self.backend.log_path = str(self.log_path)
        self.backend.make_telegram = self.telegram  # keys typed on the login screen (no .env yet)

        self.qml = QQmlApplicationEngine()
        self.qml.addImageProvider("qr", QrProvider(self.backend))
        tray_ok = QSystemTrayIcon.isSystemTrayAvailable() and QGuiApplication.platformName() not in ("offscreen", "minimal")
        software = (QQuickWindow.graphicsApi() == QSGRendererInterface.GraphicsApi.Software
                    or os.environ.get("QT_QUICK_BACKEND") == "software")
        self.env = Env(tray_ok, software or _reduce_motion())
        ctx = self.qml.rootContext()
        ctx.setContextProperty("backend", self.backend)
        ctx.setContextProperty("appEnv", self.env)
        self.qml.addImportPath(str(resource_dir() / "ui" / "qml"))
        self.qml.load(QUrl.fromLocalFile(str(resource_dir() / "ui" / "qml" / "Main.qml")))
        if not self.qml.rootObjects():
            raise SystemExit("QML failed to load")
        self.window: QQuickWindow = self.qml.rootObjects()[0]
        self.window.sceneGraphInitialized.connect(self._detect_renderer)
        self._zoom_wheel = _ZoomWheel(self.backend)
        self.window.installEventFilter(self._zoom_wheel)
        if self.window.isSceneGraphInitialized():
            self._detect_renderer()
        self.tray = None
        if tray_ok:
            self._make_tray()
        if a.minimized and tray_ok:
            self.window.hide()
        self.single.activated.connect(self.show_window)
        self.qapp.aboutToQuit.connect(self._on_quit)

    def telegram(self, api_id: int, api_hash: str):
        """(gateway, session store) for the real Telegram. A password-protected login is opened only after the
        password is entered (see Backend.start), so the gateway is None then."""
        from .gateway.telethon_gw import TelethonGateway
        from .session_store import SessionStore
        plain = str(Path(self.dir) / "telegram")

        def make(session_string=None):
            return TelethonGateway(plain, api_id, api_hash, session_string)
        store = SessionStore(self.dir, make, (plain + ".session", plain + ".session-journal"),
                             lambda s: TelethonGateway.write_plain_session(plain, s))
        return (None if store.protected() else make()), store

    def _detect_renderer(self):
        ri = self.window.rendererInterface()
        sw = ri is not None and ri.graphicsApi() == QSGRendererInterface.GraphicsApi.Software
        self.env.set_software(sw)

    def _make_tray(self):
        self.tray = QSystemTrayIcon(make_icon(), self.qapp)
        menu = QMenu()
        self._act_open = menu.addAction("")
        self._act_toggle = menu.addAction("")
        menu.addSeparator()
        self._act_quit = menu.addAction("")
        self._act_open.triggered.connect(self.show_window)
        self._act_toggle.triggered.connect(self.backend.toggleBot)
        self._act_quit.triggered.connect(self.backend.quit)
        self.tray.setContextMenu(menu)
        self._tray_menu = menu
        self.tray.activated.connect(lambda r: self.show_window() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.backend.langChanged.connect(self._retranslate_tray)
        self.backend.stateChanged.connect(self._retranslate_tray)
        self.backend.trayMessage.connect(lambda m: self.tray.showMessage(tr(self.backend.lang, "app_name"), m))
        self._retranslate_tray()
        self.tray.show()

    def _retranslate_tray(self):
        L = self.backend.lang
        self._act_open.setText(tr(L, "tray_open"))
        self._act_toggle.setText(tr(L, "bot_off" if self.backend.botEnabled else "bot_on"))
        self._act_quit.setText(tr(L, "tray_quit"))
        self.tray.setToolTip(f"{tr(L, 'app_name')} — {self.backend.statusText}")

    def show_window(self):
        self.window.show()
        self.window.raise_()
        self.window.requestActivate()

    def _on_quit(self):
        self.backend.keep_awake.release()

    def shutdown(self):
        self.backend.keep_awake.release()
        self.single.close()
        for t in list(self.backend._tasks):
            t.cancel()
        if self.tray:
            self.tray.hide()
        self.repo.con.close()
        logging.shutdown()
        sys.stdout.flush()
        sys.stderr.flush()
        # Everything is saved by now (SQLite autocommit, Telegram session closed). Skipping Qt's own teardown
        # avoids a burst of binding errors while the QML engine dies after its context objects.
        os._exit(0)

    async def _wait_send_done(self, limit: float):
        """A publication being sent right now is let finish: cut off, it could leave half a post in the chat,
        and the app would not know whether it went out."""
        t0 = asyncio.get_event_loop().time()
        while self.engine._busy and asyncio.get_event_loop().time() - t0 < limit:
            await asyncio.sleep(0.1)

    def run(self):
        with self.loop:
            self.loop.create_task(self.backend.start())
            self.loop.run_forever()
            try:
                if self.engine._busy:
                    self.window.hide()
                    self.loop.run_until_complete(self._wait_send_done(20))
            except Exception:
                log.exception("waiting for the publication to finish")
            try:
                if self.backend.gw:
                    self.loop.run_until_complete(asyncio.wait_for(self.backend.gw.close(), 5))
            except Exception:
                pass
            self.shutdown()


def main(argv=None):
    App(argv).run()
