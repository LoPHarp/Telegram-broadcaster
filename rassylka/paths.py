import os
import sys
from pathlib import Path

APP_DIR_NAME = "Rassylka"


def data_dir() -> Path:
    env = os.environ.get("RASSYLKA_DATA_DIR")
    if env:
        p = Path(env)
    elif sys.platform == "win32":
        p = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / APP_DIR_NAME
    elif sys.platform == "darwin":
        p = Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    else:
        p = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / APP_DIR_NAME.lower()
    p.mkdir(parents=True, exist_ok=True)
    return p


def resource_dir() -> Path:
    """Folder with bundled qml/assets (works from source and from a PyInstaller bundle)."""
    base = getattr(sys, "_MEIPASS", None)
    return Path(base) / "rassylka" if base else Path(__file__).resolve().parent
