"""Start with the system: HKCU Run key on Windows, XDG autostart .desktop on Linux."""
import os
import sys
from pathlib import Path

NAME = "Rassylka"


def _command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    # from the sources: «-m rassylka» works only from the project folder, and Windows starts autorun programs
    # in another one — so the full path of run.py; pythonw.exe so that no console window pops up
    exe = sys.executable
    if sys.platform == "win32" and exe.lower().endswith("python.exe"):
        w = exe[:-len("python.exe")] + "pythonw.exe"
        if os.path.exists(w):
            exe = w
    run = Path(__file__).resolve().parents[1] / "run.py"
    return f'"{exe}" "{run}" --minimized'


def _desktop_file() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "autostart" / "rassylka.desktop"


def set_enabled(on: bool) -> bool:
    try:
        if sys.platform == "win32":
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                                 winreg.KEY_SET_VALUE)
            if on:
                winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, _command())
            else:
                try:
                    winreg.DeleteValue(key, NAME)
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
        else:
            f = _desktop_file()
            if on:
                f.parent.mkdir(parents=True, exist_ok=True)
                workdir = "" if getattr(sys, "frozen", False) else f"Path={Path(__file__).resolve().parents[1]}\n"
                f.write_text("[Desktop Entry]\nType=Application\nName=Rassylka\n"
                             f"Exec={_command()}\n{workdir}X-GNOME-Autostart-enabled=true\n", encoding="utf-8")
            elif f.exists():
                f.unlink()
        return True
    except Exception:
        return False
